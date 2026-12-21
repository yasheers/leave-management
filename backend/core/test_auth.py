from django.test import TestCase
from rest_framework.test import APIClient

from .models import User

PASSWORD = "Test-pass-2026!"
LOGIN_ERROR = {"detail": "Incorrect email or password."}


class AuthTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(
            "manager@example.test",
            PASSWORD,
            first_name="Mia",
            last_name="Manager",
            role=User.Role.MANAGER,
        )
        cls.employee = User.objects.create_user(
            "employee@example.test",
            PASSWORD,
            first_name="Eve",
            last_name="Employee",
            manager=cls.manager,
        )

    def setUp(self):
        # The test client skips CSRF by default; turn it on to behave like a real browser.
        self.client = APIClient(enforce_csrf_checks=True)

    def post(self, path, data=None):
        """POST with a CSRF token, as the frontend does."""
        self.client.get("/api/auth/csrf")
        token = self.client.cookies["csrftoken"].value
        return self.client.post(path, data, format="json", HTTP_X_CSRFTOKEN=token)

    def sign_in(self, email="employee@example.test", password=PASSWORD):
        return self.post("/api/auth/login", {"email": email, "password": password})

    def test_me_requires_sign_in(self):  # A1
        self.assertEqual(self.client.get("/api/auth/me").status_code, 403)

    def test_login_returns_user_and_starts_session(self):
        response = self.sign_in()
        self.assertEqual(response.status_code, 200)
        # Exact match, so a password (or any other new field) cannot slip in unnoticed.
        self.assertEqual(
            response.json(),
            {
                "id": self.employee.id,
                "email": "employee@example.test",
                "first_name": "Eve",
                "last_name": "Employee",
                "full_name": "Eve Employee",
                "role": "EMPLOYEE",
                "manager_name": "Mia Manager",
                "annual_allowance": 20,
            },
        )
        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], "employee@example.test")

    def test_email_is_case_insensitive(self):
        self.assertEqual(self.sign_in(email="Employee@Example.TEST").status_code, 200)

    def test_wrong_password_and_unknown_email_look_the_same(self):
        wrong_password = self.sign_in(password="not-the-password")
        unknown_email = self.sign_in(email="nobody@example.test")
        for response in (wrong_password, unknown_email):
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json(), LOGIN_ERROR)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 403)

    def test_inactive_user_cannot_sign_in(self):
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        response = self.sign_in()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), LOGIN_ERROR)

    def test_login_without_csrf_token_is_refused(self):
        response = self.client.post(
            "/api/auth/login",
            {"email": "employee@example.test", "password": PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("sessionid", self.client.cookies)

    def test_logout_ends_session(self):
        self.sign_in()
        old_session_id = self.client.cookies["sessionid"].value

        self.assertEqual(self.post("/api/auth/logout").status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 403)

        # Replaying the old cookie must not work: the session is gone on the server too.
        self.client.cookies["sessionid"] = old_session_id
        self.assertEqual(self.client.get("/api/auth/me").status_code, 403)
