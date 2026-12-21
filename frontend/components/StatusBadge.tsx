import { STATUS_LABELS, type LeaveStatus } from "@/lib/leave";

export function StatusBadge({ status }: { status: LeaveStatus }) {
  return <span className={`badge badge-${status.toLowerCase()}`}>{STATUS_LABELS[status]}</span>;
}
