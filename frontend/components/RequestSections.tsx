import { StatusBadge } from "@/components/StatusBadge";
import {
  type Balance,
  formatDateRange,
  formatTimestamp,
  LEAVE_TYPE_LABELS,
  type LeaveRequestDetail,
  pluralDays,
  STATUS_LABELS,
} from "@/lib/leave";

// Parts of a request page shared by the employee view (/requests) and manager view (/review).

export function RequestFacts({
  request,
  employeeName,
}: {
  request: LeaveRequestDetail;
  employeeName?: string; // shown to managers; employees know it is their own request
}) {
  return (
    <section className="card" aria-labelledby="details-heading">
      <h2 id="details-heading">{LEAVE_TYPE_LABELS[request.leave_type]}</h2>
      <dl className="details">
        {employeeName && (
          <>
            <dt>Employee</dt>
            <dd>{employeeName}</dd>
          </>
        )}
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
  );
}

/** The manager's decision. Shows nothing until there is one. */
export function RequestDecision({ request }: { request: LeaveRequestDetail }) {
  if (!request.decided_by_name || !request.decided_at) return null;
  return (
    <section className="card" aria-labelledby="decision-heading">
      <h2 id="decision-heading">Manager&apos;s decision</h2>
      <p>
        {STATUS_LABELS[request.status]} by {request.decided_by_name} on{" "}
        {formatTimestamp(request.decided_at)}
      </p>
      <p className="user-text">{request.decision_comment || "No comment"}</p>
    </section>
  );
}

export function RequestHistory({ request }: { request: LeaveRequestDetail }) {
  return (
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
  );
}

export function BalanceCard({ balance, hint }: { balance: Balance; hint: string }) {
  return (
    <section className="card" aria-labelledby="balance-heading">
      <h2 id="balance-heading">Annual leave {balance.year}</h2>
      <BalanceStats balance={balance} />
      <p className="muted hint">{hint}</p>
    </section>
  );
}

export function BalanceStats({ balance }: { balance: Balance }) {
  return (
    <dl className="stats">
      <div>
        <dt>Remaining</dt>
        <dd><strong>{balance.remaining}</strong> of {balance.allowance} days</dd>
      </div>
      <div>
        <dt>Approved</dt>
        <dd><strong>{balance.approved_days}</strong> days</dd>
      </div>
      <div>
        <dt>Pending</dt>
        <dd><strong>{balance.pending_days}</strong> days</dd>
      </div>
    </dl>
  );
}
