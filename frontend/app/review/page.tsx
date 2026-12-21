"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AppShell } from "@/components/AppShell";
import { LoadError } from "@/components/LoadError";
import { StatusBadge } from "@/components/StatusBadge";
import {
  formatDateRange,
  formatTimestamp,
  LEAVE_TYPE_LABELS,
  type TeamRequest,
} from "@/lib/leave";
import { useApiData } from "@/lib/useApiData";

type Tab = "pending" | "decided";

function TeamTable({ rows, tab }: { rows: TeamRequest[]; tab: Tab }) {
  const isPending = tab === "pending";
  return (
    <div className="card table-wrap">
      <table>
        <caption className="visually-hidden">
          {isPending
            ? "Requests waiting for your decision, oldest first"
            : "Decided requests, most recent first"}
        </caption>
        <thead>
          <tr>
            <th scope="col">Employee</th>
            <th scope="col">Type</th>
            <th scope="col">Dates</th>
            <th scope="col">Working days</th>
            {!isPending && <th scope="col">Status</th>}
            <th scope="col">{isPending ? "Submitted" : "Decided"}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const dates = formatDateRange(row.start_date, row.end_date);
            return (
              <tr key={row.id}>
                <td>
                  {/* The label adds the dates, so two requests from one person sound different. */}
                  <Link
                    href={`/review/${row.id}`}
                    className="row-link"
                    aria-label={`${row.employee_name}, ${dates}`}
                  >
                    {row.employee_name}
                  </Link>
                </td>
                <td>{LEAVE_TYPE_LABELS[row.leave_type]}</td>
                <td>{dates}</td>
                <td>{row.working_days}</td>
                {!isPending && <td><StatusBadge status={row.status} /></td>}
                <td>
                  {/* A cancelled request has no manager decision, so use when it last changed. */}
                  {formatTimestamp(isPending ? row.created_at : (row.decided_at ?? row.updated_at))}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function TeamRequests({ tab }: { tab: Tab }) {
  // Pending is loaded on both tabs, because its count is always shown in the tab label.
  const pending = useApiData<TeamRequest[]>("/team/leave-requests?status=pending");

  return (
    <>
      <nav className="tabs" aria-label="Filter requests">
        <Link
          href="/review"
          className="nav-link"
          aria-current={tab === "pending" ? "page" : undefined}
        >
          Pending{pending.data && ` (${pending.data.length})`}
        </Link>
        <Link
          href="/review?status=decided"
          className="nav-link"
          aria-current={tab === "decided" ? "page" : undefined}
        >
          Decided
        </Link>
      </nav>
      {tab === "pending" ? (
        <TabContent
          tab="pending"
          {...pending}
          emptyText="No requests waiting for you."
        />
      ) : (
        <DecidedTab />
      )}
    </>
  );
}

function DecidedTab() {
  const decided = useApiData<TeamRequest[]>("/team/leave-requests?status=decided");
  return <TabContent tab="decided" {...decided} emptyText="No decided requests yet." />;
}

function TabContent({
  tab,
  data,
  error,
  retry,
  emptyText,
}: Pick<ReturnType<typeof useApiData<TeamRequest[]>>, "data" | "error" | "retry"> & {
  tab: Tab;
  emptyText: string;
}) {
  if (error) return <LoadError message={error.message} onRetry={retry} />;
  if (!data) return <p className="muted" role="status">Loading requests…</p>;
  if (data.length === 0) return <div className="card"><p>{emptyText}</p></div>;
  return <TeamTable rows={data} tab={tab} />;
}

/** The tab is kept in the URL, so refresh and the Back button return to the same one. */
function TabFromUrl() {
  const tab: Tab = useSearchParams().get("status") === "decided" ? "decided" : "pending";
  // A new key starts the component again, so switching tabs always loads fresh data.
  return <TeamRequests key={tab} tab={tab} />;
}

export default function ReviewPage() {
  return (
    <AppShell role="MANAGER" title="Team requests">
      <div className="stack">
        {/* useSearchParams needs a Suspense boundary (see the login page). */}
        <Suspense fallback={<p className="muted">Loading requests…</p>}>
          <TabFromUrl />
        </Suspense>
      </div>
    </AppShell>
  );
}
