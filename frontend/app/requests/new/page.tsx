"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api, ApiError } from "@/lib/api";
import {
  countWorkingDays,
  LEAVE_TYPE_LABELS,
  type LeaveRequestDetail,
  type LeaveType,
  pluralDays,
  REASON_MAX_LENGTH,
} from "@/lib/leave";

function previewText(startDate: string, endDate: string): string {
  if (!startDate || !endDate) return "Choose both dates to see the number of working days.";
  if (endDate < startDate) return "The end date is before the start date.";
  const days = countWorkingDays(startDate, endDate);
  if (days === 0) return "These dates only cover a weekend.";
  return `${pluralDays(days)} (weekends excluded). Confirmed when you submit.`;
}

function RequestForm() {
  const router = useRouter();
  const [leaveType, setLeaveType] = useState<LeaveType>("ANNUAL");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  // Spread counts characters the way the server does (an emoji is 1, not 2).
  const reasonLength = [...reason].length;

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const created = await api<LeaveRequestDetail>("/leave-requests", {
        method: "POST",
        body: {
          leave_type: leaveType,
          // Leave out empty dates so the API answers "This field is required."
          start_date: startDate || undefined,
          end_date: endDate || undefined,
          reason,
        },
      });
      // "saving" stays true, so the form can't be sent twice while the next page loads.
      setSaved(true);
      // replace, not push: the Back button should not return to a form already submitted.
      router.replace(`/requests?created=${created.id}`);
    } catch (err) {
      setError(
        err instanceof ApiError ? err : new ApiError(0, "Something went wrong. Please try again."),
      );
      setSaving(false);
    }
  }

  function fieldError(field: string): string | undefined {
    return error?.fieldErrors[field]?.join(" ");
  }

  /** Attributes that tell screen readers an input is invalid and which text describes it. */
  function errorProps(field: string, hintId?: string) {
    const describedBy = [fieldError(field) && `${field}-error`, hintId].filter(Boolean).join(" ");
    return {
      "aria-invalid": fieldError(field) ? true : undefined,
      "aria-describedby": describedBy || undefined,
    };
  }

  function errorMessage(field: string) {
    const message = fieldError(field);
    return message && <p id={`${field}-error`} className="field-error">{message}</p>;
  }

  return (
    // noValidate: the API checks every rule, so all messages come from one place and look the same.
    <form className="card form-card" onSubmit={handleSubmit} noValidate>
      {error && <p role="alert" className="alert alert-error">{error.message}</p>}
      {saved && <p role="status" className="alert alert-success">Request submitted.</p>}

      <div className="field">
        <label htmlFor="leave_type">Leave type</label>
        <select
          id="leave_type"
          value={leaveType}
          onChange={(event) => setLeaveType(event.target.value as LeaveType)}
          {...errorProps("leave_type")}
        >
          {Object.entries(LEAVE_TYPE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        {errorMessage("leave_type")}
      </div>

      <div className="field-row">
        <div className="field">
          <label htmlFor="start_date">Start date</label>
          <input
            id="start_date"
            type="date"
            required
            value={startDate}
            onChange={(event) => setStartDate(event.target.value)}
            {...errorProps("start_date")}
          />
          {errorMessage("start_date")}
        </div>
        <div className="field">
          <label htmlFor="end_date">End date</label>
          <input
            id="end_date"
            type="date"
            required
            value={endDate}
            onChange={(event) => setEndDate(event.target.value)}
            {...errorProps("end_date")}
          />
          {errorMessage("end_date")}
        </div>
      </div>
      <p className="preview" role="status">{previewText(startDate, endDate)}</p>

      <div className="field">
        <label htmlFor="reason">Reason (optional)</label>
        <textarea
          id="reason"
          rows={4}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          {...errorProps("reason", "reason-count")}
        />
        <p
          id="reason-count"
          className={`hint ${reasonLength > REASON_MAX_LENGTH ? "field-error" : "muted"}`}
        >
          {reasonLength} / {REASON_MAX_LENGTH} characters
        </p>
        {errorMessage("reason")}
      </div>

      <div className="form-actions">
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Submitting…" : "Submit request"}
        </button>
        <Link href="/requests" className="btn btn-ghost">Cancel</Link>
      </div>
    </form>
  );
}

export default function NewRequestPage() {
  return (
    <AppShell role="EMPLOYEE" title="New request">
      <RequestForm />
    </AppShell>
  );
}
