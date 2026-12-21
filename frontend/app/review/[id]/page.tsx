"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { type DecisionAction, DecisionDialog } from "@/components/DecisionDialog";
import { LoadError } from "@/components/LoadError";
import { type Notice, NoticeBanner } from "@/components/NoticeBanner";
import {
  BalanceCard,
  RequestDecision,
  RequestFacts,
  RequestHistory,
} from "@/components/RequestSections";
import { type ManagerRequestDetail, STATUS_LABELS } from "@/lib/leave";
import { useApiData } from "@/lib/useApiData";

function balanceHint(request: ManagerRequestDetail): string {
  if (request.leave_type === "UNPAID") return "Unpaid leave doesn't use this allowance.";
  if (request.status === "PENDING") return "Pending already includes this request.";
  return "Remaining is what is left after approved and pending requests.";
}

function ReviewDetail({ id }: { id: string }) {
  const {
    data: request,
    error,
    retry,
    setData: setRequest,
  } = useApiData<ManagerRequestDetail>(`/leave-requests/${id}`);
  const [openDialog, setOpenDialog] = useState<DecisionAction | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);

  function handleDecided(updated: ManagerRequestDetail) {
    setOpenDialog(null);
    setRequest(updated); // the API returns the saved request, so no reload is needed
    setNotice({
      kind: "success",
      text: `Request ${STATUS_LABELS[updated.status].toLowerCase()}. ${updated.employee_name} can now see your decision.`,
    });
  }

  // 409: already decided elsewhere, or approving would go over the allowance (R12).
  function handleConflict(message: string) {
    setOpenDialog(null);
    setNotice({ kind: "error", text: message });
    retry(); // show the request as it is now
  }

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
        <RequestFacts request={request} employeeName={request.employee_name} />
        <BalanceCard balance={request.employee_balance} hint={balanceHint(request)} />
        {request.status === "PENDING" && (
          <div className="form-actions">
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setOpenDialog("approve")}
            >
              Approve
            </button>
            <button type="button" className="btn btn-danger" onClick={() => setOpenDialog("reject")}>
              Reject
            </button>
          </div>
        )}
        <RequestDecision request={request} />
        <RequestHistory request={request} />
        {openDialog && (
          <DecisionDialog
            request={request}
            action={openDialog}
            onClose={() => setOpenDialog(null)}
            onDecided={handleDecided}
            onConflict={handleConflict}
          />
        )}
      </>
    );
  }

  return (
    <>
      {notice && (
        <NoticeBanner notice={notice}>
          <Link href="/review">Back to the queue</Link>
        </NoticeBanner>
      )}
      {renderRequest()}
    </>
  );
}

export default function ReviewDetailPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <AppShell role="MANAGER" title="Review request">
      <div className="stack">
        <Link href="/review">← Back to team requests</Link>
        <ReviewDetail id={id} />
      </div>
    </AppShell>
  );
}
