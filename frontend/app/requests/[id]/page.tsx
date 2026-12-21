"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { LoadError } from "@/components/LoadError";
import { StatusBadge } from "@/components/StatusBadge";
import {
  formatDateRange,
  formatTimestamp,
  LEAVE_TYPE_LABELS,
  type LeaveRequestDetail,
  pluralDays,
  STATUS_LABELS,
} from "@/lib/leave";
import { useApiData } from "@/lib/useApiData";

function RequestDetail({ id }: { id: string }) {
  const { data: request, error, retry } = useApiData<LeaveRequestDetail>(`/leave-requests/${id}`);

  if (error?.status === 404) {
    return (
      <div className="card">
        <p role="alert">We couldn&apos;t find this request.</p>
      </div>
    );
  }
  if (error) return <LoadError message={error.message} onRetry={retry} />;
  if (!request) return <p className="muted" role="status">Loading request…</p>;

  return (
    <>
      <section className="card" aria-labelledby="details-heading">
        <h2 id="details-heading">{LEAVE_TYPE_LABELS[request.leave_type]}</h2>
        <dl className="details">
          <dt>Status</dt>
          <dd><StatusBadge status={request.status} /></dd>
          <dt>Dates</dt>
          <dd>{formatDateRange(request.start_date, request.end_date)}</dd>
          <dt>Duration</dt>
          <dd>{pluralDays(request.working_days)}</dd>
          <dt>Reason</dt>
          <dd className="user-text">{request.reason || "No reason given"}</dd>
        </dl>
      </section>

      {request.decided_by_name && request.decided_at && (
        <section className="card" aria-labelledby="decision-heading">
          <h2 id="decision-heading">Manager&apos;s decision</h2>
          <p>
            {STATUS_LABELS[request.status]} by {request.decided_by_name} on{" "}
            {formatTimestamp(request.decided_at)}
          </p>
          <p className="user-text">{request.decision_comment || "No comment"}</p>
        </section>
      )}

      <section className="card" aria-labelledby="history-heading">
        <h2 id="history-heading">History</h2>
        <ol className="timeline">
          {request.events.map((event) => (
            <li key={event.id}>
              <strong>
                {event.from_status === "" ? "Submitted" : STATUS_LABELS[event.to_status]}
              </strong>{" "}
              by {event.actor_name}
              <br />
              <time className="muted hint" dateTime={event.created_at}>
                {formatTimestamp(event.created_at)}
              </time>
              {event.comment && <p className="user-text">{event.comment}</p>}
            </li>
          ))}
        </ol>
      </section>
    </>
  );
}

export default function RequestDetailPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <AppShell role="EMPLOYEE" title="Leave request">
      <div className="stack">
        <Link href="/requests">← Back to my requests</Link>
        <RequestDetail id={id} />
      </div>
    </AppShell>
  );
}
