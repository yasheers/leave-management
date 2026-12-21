"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { LoadError } from "@/components/LoadError";
import { type Notice, NoticeBanner } from "@/components/NoticeBanner";
import { RequestDecision, RequestFacts, RequestHistory } from "@/components/RequestSections";
import { api, ApiError } from "@/lib/api";
import {
  formatDateRange,
  LEAVE_TYPE_LABELS,
  type LeaveRequestDetail,
  pluralDays,
} from "@/lib/leave";
import { useApiData } from "@/lib/useApiData";

/** R9: the employee withdraws a pending request, after confirming. */
function CancelDialog({
  request,
  onClose,
  onCancelled,
  onConflict,
}: {
  request: LeaveRequestDetail;
  onClose: () => void;
  onCancelled: (updated: LeaveRequestDetail) => void;
  onConflict: (message: string) => void; // 409: no longer pending
}) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleConfirm() {
    setSaving(true);
    setError(null);
    try {
      onCancelled(
        await api<LeaveRequestDetail>(`/leave-requests/${request.id}/cancel`, { method: "POST" }),
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        onConflict(err.message);
        return;
      }
      setSaving(false);
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
    }
  }

  return (
    <ConfirmDialog
      title="Cancel this request?"
      summary={
        <>
          {LEAVE_TYPE_LABELS[request.leave_type]},{" "}
          {formatDateRange(request.start_date, request.end_date)} (
          {pluralDays(request.working_days)}). Your manager will no longer be asked to decide, and
          this can&apos;t be undone.
        </>
      }
      confirmLabel="Cancel request"
      confirmClassName="btn-danger"
      dismissLabel="Keep request" // not "Cancel", which would be confusing here
      saving={saving}
      error={error}
      onConfirm={handleConfirm}
      onClose={onClose}
    />
  );
}

function RequestDetail({ id }: { id: string }) {
  const {
    data: request,
    error,
    retry,
    setData: setRequest,
  } = useApiData<LeaveRequestDetail>(`/leave-requests/${id}`);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);

  function renderRequest() {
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
        <RequestFacts request={request} />
        {request.status === "PENDING" && (
          <div>
            <button type="button" className="btn btn-danger" onClick={() => setDialogOpen(true)}>
              Cancel request
            </button>
          </div>
        )}
        <RequestDecision request={request} />
        <RequestHistory request={request} />
        {dialogOpen && (
          <CancelDialog
            request={request}
            onClose={() => setDialogOpen(false)}
            onCancelled={(updated) => {
              setDialogOpen(false);
              setRequest(updated); // includes the new history entry
              setNotice({ kind: "success", text: "Request cancelled." });
            }}
            onConflict={(message) => {
              setDialogOpen(false);
              setNotice({ kind: "error", text: message });
              retry(); // show the status it has now
            }}
          />
        )}
      </>
    );
  }

  return (
    <>
      {notice && (
        <NoticeBanner notice={notice}>
          <Link href="/requests">Back to my requests</Link>
        </NoticeBanner>
      )}
      {renderRequest()}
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
