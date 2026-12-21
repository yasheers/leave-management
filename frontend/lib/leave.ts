// Types, labels and date helpers for leave requests.

export type LeaveType = "ANNUAL" | "UNPAID";
export type LeaveStatus = "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED";

export type LeaveRequest = {
  id: number;
  leave_type: LeaveType;
  start_date: string; // "YYYY-MM-DD"
  end_date: string;
  working_days: number;
  status: LeaveStatus;
  created_at: string; // ISO timestamp
};

export type LeaveRequestEvent = {
  id: number;
  actor_name: string;
  from_status: LeaveStatus | ""; // "" = the request was created
  to_status: LeaveStatus;
  comment: string;
  created_at: string;
};

export type LeaveRequestDetail = LeaveRequest & {
  reason: string;
  decided_by_name: string | null;
  decided_at: string | null;
  decision_comment: string;
  events: LeaveRequestEvent[];
};

export type Balance = {
  year: number;
  allowance: number;
  approved_days: number;
  pending_days: number;
  remaining: number;
};

/** A row in the manager's team list. */
export type TeamRequest = LeaveRequest & {
  employee_name: string;
  employee_email: string;
  decided_at: string | null;
  updated_at: string;
};

/** What a manager gets for one request: also who asked, and their balance for that year. */
export type ManagerRequestDetail = LeaveRequestDetail & {
  employee_name: string;
  employee_email: string;
  employee_balance: Balance;
};

export const LEAVE_TYPE_LABELS: Record<LeaveType, string> = {
  ANNUAL: "Annual leave",
  UNPAID: "Unpaid leave",
};

export const STATUS_LABELS: Record<LeaveStatus, string> = {
  PENDING: "Pending",
  APPROVED: "Approved",
  REJECTED: "Rejected",
  CANCELLED: "Cancelled",
};

export const REASON_MAX_LENGTH = 500; // R7
export const COMMENT_MAX_LENGTH = 500; // R11

export function pluralDays(days: number): string {
  return `${days} working ${days === 1 ? "day" : "days"}`;
}

/** "2027-01-04" → "4 Jan 2027". Formatted in UTC so the day can't shift with the time zone. */
export function formatDate(isoDate: string): string {
  return new Date(isoDate).toLocaleDateString("en-GB", { dateStyle: "medium", timeZone: "UTC" });
}

export function formatDateRange(start: string, end: string): string {
  return start === end ? formatDate(start) : `${formatDate(start)} – ${formatDate(end)}`;
}

/** Timestamps are real moments in time, so show them in the user's own time zone. */
export function formatTimestamp(timestamp: string): string {
  return new Date(timestamp).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}

/**
 * Preview of the server's count_working_days (Monday–Friday, both ends included).
 * The server's own count is the one that gets saved.
 */
export function countWorkingDays(start: string, end: string): number {
  const DAY_MS = 24 * 60 * 60 * 1000;
  const startMs = Date.parse(start); // date-only strings are parsed as UTC
  const totalDays = (Date.parse(end) - startMs) / DAY_MS + 1;
  if (!(totalDays > 0)) return 0; // end before start, or an invalid date

  // Every full week has 5 working days, so only the leftover days need checking one by one.
  const fullWeeks = Math.floor(totalDays / 7);
  let days = fullWeeks * 5;
  for (let i = fullWeeks * 7; i < totalDays; i++) {
    const weekday = new Date(startMs + i * DAY_MS).getUTCDay(); // 0 = Sunday, 6 = Saturday
    if (weekday !== 0 && weekday !== 6) days++;
  }
  return days;
}
