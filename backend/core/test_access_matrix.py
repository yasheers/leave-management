"""Access rules A1–A6 for every API endpoint, as one table (issue #8).

Each cell of the table (one endpoint called by one user) runs inside its own savepoint that is
rolled back afterwards, so an approval in one cell cannot change what the next cell sees.
"""

import json
from datetime import date, timedelta

from django.db import transaction
from django.test import TestCase
from django.urls import URLPattern
from django.utils import timezone
from rest_framework.test import APIClient

from . import urls as core_urls
from .models import LeaveRequest, User
from .services import create_leave_request
from .test_requests import MONDAY, WEDNESDAY

USERS = ["anonymous", "alice", "ben", "chloe", "maya", "omar"]

# Who each user may know about. Any other person's name or email in a response is a leak.
MAY_SEE = {
    "anonymous": set(),
    "alice": {"alice", "maya"},  # herself and her manager
    "ben": {"ben", "maya"},
    "chloe": {"chloe", "omar"},
    "maya": {"maya", "alice", "ben"},  # herself and her direct reports (A3)
    "omar": {"omar", "chloe"},
}


def expect(anonymous, alice, ben, chloe, maya, omar):
    """Expected status code for each user, in the order of USERS."""
    return dict(zip(USERS, [anonymous, alice, ben, chloe, maya, omar]))


def everyone(code):
    return expect(code, code, code, code, code, code)


def signed_in(code):
    return expect(403, code, code, code, code, code)  # A1: signed out → 403


class AccessMatrixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def user(first, last, **extra):
            return User.objects.create_user(
                f"{first.lower()}@example.test",
                "Test-pass-2026!",
                first_name=first,
                last_name=last,
                **extra,
            )

        # Same reporting lines as the demo data: Maya → Alice, Ben; Omar → Chloe.
        cls.maya = user("Maya", "Mbeki", role=User.Role.MANAGER)
        cls.omar = user("Omar", "Okafor", role=User.Role.MANAGER)
        cls.alice = user("Alice", "Andrews", manager=cls.maya)
        cls.ben = user("Ben", "Bauer", manager=cls.maya)
        cls.chloe = user("Chloe", "Chen", manager=cls.omar)

        def pending_request(employee):
            return create_leave_request(
                employee, leave_type="ANNUAL", start_date=MONDAY, end_date=WEDNESDAY
            )

        cls.alice_request = pending_request(cls.alice)  # Maya's team
        cls.chloe_request = pending_request(cls.chloe)  # Omar's team

    # --- helpers ---

    def call(self, user, method, path, body=None):
        client = APIClient()
        if user != "anonymous":
            client.force_login(getattr(self, user))
        return client.generic(
            method, path, json.dumps(body or {}), content_type="application/json"
        )

    def identities(self, name):
        person = getattr(self, name)
        return [person.email, f"{person.first_name} {person.last_name}"]

    def assert_no_leak(self, user, response):
        """No response may contain anyone the user is not allowed to know about."""
        text = response.content.decode()
        for other in set(USERS[1:]) - MAY_SEE[user]:
            for identity in self.identities(other):
                self.assertNotIn(identity, text, f"{user} can see {other}")

    def cases(self):
        """(route name, method, path, body, expected codes). One row per endpoint and action."""
        # The week after the existing requests, so it doesn't overlap them (R5).
        new_request = {
            "leave_type": "ANNUAL",
            "start_date": (MONDAY + timedelta(days=7)).isoformat(),
            "end_date": (WEDNESDAY + timedelta(days=7)).isoformat(),
        }
        alice_url = f"/api/leave-requests/{self.alice_request.id}"
        chloe_url = f"/api/leave-requests/{self.chloe_request.id}"
        # A request is visible to its owner and the owner's manager. Anyone else gets 404 (A4),
        # even for approve/reject. The owner sees it but may not decide it (A5 → 403).
        view_alice = expect(403, 200, 404, 404, 200, 404)
        view_chloe = expect(403, 404, 404, 200, 404, 200)
        decide_alice = expect(403, 403, 404, 404, 200, 404)
        decide_chloe = expect(403, 404, 404, 403, 404, 200)
        # R9: only the owner cancels. Their manager can see it (403); anyone else gets 404.
        cancel_alice = expect(403, 200, 404, 404, 403, 404)
        cancel_chloe = expect(403, 404, 404, 200, 404, 403)
        managers_only = expect(403, 403, 403, 403, 200, 200)
        wrong_password = {"email": "alice@example.test", "password": "wrong"}

        return [
            ("health", "GET", "/api/health", None, everyone(200)),
            ("auth-csrf", "GET", "/api/auth/csrf", None, everyone(200)),
            ("auth-login", "POST", "/api/auth/login", wrong_password, everyone(400)),
            ("auth-logout", "POST", "/api/auth/logout", None, signed_in(204)),
            ("auth-me", "GET", "/api/auth/me", None, signed_in(200)),
            ("my-balance", "GET", "/api/me/balance", None, signed_in(200)),
            ("leave-requests", "GET", "/api/leave-requests", None, signed_in(200)),
            # A5: managers cannot create requests (Q12).
            ("leave-requests", "POST", "/api/leave-requests", new_request,
             expect(403, 201, 201, 201, 403, 403)),
            ("leave-request-detail", "GET", alice_url, None, view_alice),
            ("leave-request-detail", "GET", chloe_url, None, view_chloe),
            # Requests cannot be edited or deleted by anyone: there is no such endpoint.
            ("leave-request-detail", "PATCH", alice_url, {"status": "APPROVED"}, signed_in(405)),
            ("leave-request-detail", "PUT", alice_url, {"status": "APPROVED"}, signed_in(405)),
            ("leave-request-detail", "DELETE", alice_url, None, signed_in(405)),
            ("leave-request-approve", "POST", f"{alice_url}/approve", None, decide_alice),
            ("leave-request-approve", "POST", f"{chloe_url}/approve", None, decide_chloe),
            ("leave-request-reject", "POST", f"{alice_url}/reject", {"comment": "No"},
             decide_alice),
            ("leave-request-reject", "POST", f"{chloe_url}/reject", {"comment": "No"},
             decide_chloe),
            ("leave-request-cancel", "POST", f"{alice_url}/cancel", None, cancel_alice),
            ("leave-request-cancel", "POST", f"{chloe_url}/cancel", None, cancel_chloe),
            ("team-leave-requests", "GET", "/api/team/leave-requests?status=pending", None,
             managers_only),
            ("team-leave-requests", "GET", "/api/team/leave-requests?status=decided", None,
             managers_only),
        ]

    # --- tests ---

    def test_every_endpoint_for_every_user(self):  # A1–A5, plus no leaks
        for name, method, path, body, expected in self.cases():
            for user in USERS:
                with self.subTest(endpoint=f"{method} {path}", user=user):
                    with transaction.atomic():
                        response = self.call(user, method, path, body)
                        self.assertEqual(response.status_code, expected[user])
                        self.assert_no_leak(user, response)
                        transaction.set_rollback(True)  # undo this cell's changes

    def test_matrix_covers_every_route(self):
        """Adding a URL without adding it to the matrix makes this test fail."""
        routes = {p.name for p in core_urls.urlpatterns if isinstance(p, URLPattern)}
        self.assertEqual(routes - {case[0] for case in self.cases()}, set())

    def test_lists_contain_only_what_each_user_may_see(self):  # A2, A3
        alice_id, chloe_id = self.alice_request.id, self.chloe_request.id
        own = {"alice": [alice_id], "ben": [], "chloe": [chloe_id], "maya": [], "omar": []}
        team = {"maya": [alice_id], "omar": [chloe_id]}
        for user, ids in own.items():
            with self.subTest(list="own", user=user):
                # ?employee= is ignored: the list always belongs to the signed-in user (A6).
                path = f"/api/leave-requests?employee={self.chloe.id}"
                self.assertEqual([r["id"] for r in self.call(user, "GET", path).json()], ids)
        for user, ids in team.items():
            with self.subTest(list="team", user=user):
                rows = self.call(user, "GET", "/api/team/leave-requests").json()
                self.assertEqual([r["id"] for r in rows], ids)

    def test_balance_is_always_your_own(self):  # A6
        # /me/balance covers the current year, so give each employee leave in this year.
        this_year = timezone.localdate().year
        for employee, days, status in ((self.alice, 3, "PENDING"), (self.chloe, 5, "APPROVED")):
            LeaveRequest.objects.create(
                employee=employee,
                leave_type="ANNUAL",
                start_date=date(this_year, 6, 1),
                end_date=date(this_year, 6, 30),
                working_days=days,
                status=status,
            )
        response = self.call("alice", "GET", f"/api/me/balance?employee={self.chloe.id}")
        self.assertEqual(response.json()["pending_days"], 3)  # Alice's leave, not Chloe's
        self.assertEqual(response.json()["approved_days"], 0)

    def test_identity_and_status_in_create_body_are_ignored(self):  # A6
        body = {
            "leave_type": "ANNUAL",
            # The following week, so it doesn't overlap Alice's existing request (R5).
            "start_date": (MONDAY + timedelta(days=7)).isoformat(),
            "end_date": (WEDNESDAY + timedelta(days=7)).isoformat(),
            "employee": self.chloe.id,
            "status": "APPROVED",
            "working_days": 1,
            "decided_by": self.omar.id,
            "decided_at": "2026-01-01T00:00:00Z",
            "role": "MANAGER",
        }
        response = self.call("alice", "POST", "/api/leave-requests", body)
        self.assertEqual(response.status_code, 201)
        saved = LeaveRequest.objects.get(pk=response.json()["id"])
        self.assertEqual(saved.employee, self.alice)
        self.assertEqual(saved.status, "PENDING")
        self.assertEqual(saved.working_days, 3)
        self.assertIsNone(saved.decided_by)
        self.assertIsNone(saved.decided_at)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.role, "EMPLOYEE")

    def test_identity_and_status_in_decision_body_are_ignored(self):  # A6
        body = {"comment": "ok", "status": "REJECTED", "decided_by": self.omar.id}
        url = f"/api/leave-requests/{self.alice_request.id}/approve"
        self.assertEqual(self.call("maya", "POST", url, body).status_code, 200)
        self.alice_request.refresh_from_db()
        self.assertEqual(self.alice_request.status, "APPROVED")  # from the URL, not the body
        self.assertEqual(self.alice_request.decided_by, self.maya)  # from the session

    def test_deactivated_user_loses_access_at_once(self):  # A1, A6
        client = APIClient()
        client.force_login(self.alice)
        self.assertEqual(client.get("/api/auth/me").status_code, 200)
        User.objects.filter(pk=self.alice.pk).update(is_active=False)
        self.assertEqual(client.get("/api/auth/me").status_code, 403)
        self.assertEqual(client.get("/api/leave-requests").status_code, 403)
