"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { LoadError } from "@/components/LoadError";
import { BalanceStats } from "@/components/RequestSections";
import { StatusBadge } from "@/components/StatusBadge";
import {
  type Balance,
  formatDateRange,
  formatTimestamp,
  LEAVE_TYPE_LABELS,
  type LeaveRequest,
  pluralDays,
} from "@/lib/leave";
import { useApiData } from "@/lib/useApiData";

/** Balance for this year or next year: the only years leave can be booked for (R2, R3). */
function BalanceSummary() {
  const thisYear = new Date().getFullYear();
  const [year, setYear] = useState(thisYear);
  const { data: balance, error, retry } = useApiData<Balance>(`/me/balance?year=${year}`);

  return (
    <section className="card" aria-labelledby="balance-heading">
      <div className="card-header">
        <h2 id="balance-heading">Annual leave {year}</h2>
        {/* Kept on screen while loading, so keyboard focus stays on the chosen year. */}
        <div className="year-switch" role="group" aria-label="Show balance for">
          {[thisYear, thisYear + 1].map((option) => (
            <button
              key={option}
              type="button"
              className="btn btn-ghost"
              aria-pressed={option === year}
              onClick={() => setYear(option)}
            >
              {option}
            </button>
          ))}
        </div>
      </div>
      {error && <LoadError message={error.message} onRetry={retry} />}
      {!error && !balance && <p className="muted" role="status">Loading balance…</p>}
      {balance && (
        <>
          <BalanceStats balance={balance} />
          <p className="muted hint">Pending requests count until your manager decides.</p>
        </>
      )}
    </section>
  );
}

function RequestList() {
  const { data: requests, error, retry } = useApiData<LeaveRequest[]>("/leave-requests");
  // The form sends people here as /requests?created=<id> after a successful submit.
  const createdId = Number(useSearchParams().get("created"));

  if (error) return <LoadError message={error.message} onRetry={retry} />;
  if (!requests) return <p className="muted" role="status">Loading requests…</p>;
  if (requests.length === 0) {
    return (
      <div className="card">
        <p>You haven&apos;t requested any leave yet.</p>
        <p className="muted">Choose “New request” to ask for time off.</p>
      </div>
    );
  }

  // Take the details from the saved request, so the banner confirms what the server stored.
  const created = requests.find((request) => request.id === createdId);

  return (
    <>
      {created && (
        <p role="status" className="alert alert-success">
          Request submitted: {LEAVE_TYPE_LABELS[created.leave_type]},{" "}
          {formatDateRange(created.start_date, created.end_date)} (
          {pluralDays(created.working_days)}).
        </p>
      )}
      <div className="card table-wrap">
        <table>
          <caption className="visually-hidden">Your leave requests, newest first</caption>
          <thead>
            <tr>
              <th scope="col">Dates</th>
              <th scope="col">Type</th>
              <th scope="col">Working days</th>
              <th scope="col">Status</th>
              <th scope="col">Submitted</th>
            </tr>
          </thead>
          <tbody>
            {requests.map((request) => (
              <tr key={request.id}>
                <td>
                  {/* One real link per row for keyboard users; CSS stretches it over the row. */}
                  <Link href={`/requests/${request.id}`} className="row-link">
                    {formatDateRange(request.start_date, request.end_date)}
                  </Link>
                </td>
                <td>{LEAVE_TYPE_LABELS[request.leave_type]}</td>
                <td>{request.working_days}</td>
                <td><StatusBadge status={request.status} /></td>
                <td>{formatTimestamp(request.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function RequestsPage() {
  return (
    <AppShell role="EMPLOYEE" title="My requests">
      <div className="stack">
        <BalanceSummary />
        <div>
          <Link href="/requests/new" className="btn btn-primary">New request</Link>
        </div>
        {/* useSearchParams needs a Suspense boundary (see the login page). */}
        <Suspense fallback={<p className="muted">Loading requests…</p>}>
          <RequestList />
        </Suspense>
      </div>
    </AppShell>
  );
}
