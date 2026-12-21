"use client";

import { useRef, useState } from "react";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { api, ApiError } from "@/lib/api";
import {
  COMMENT_MAX_LENGTH,
  formatDateRange,
  LEAVE_TYPE_LABELS,
  type ManagerRequestDetail,
  pluralDays,
} from "@/lib/leave";

export type DecisionAction = "approve" | "reject";

type DecisionDialogProps = {
  request: ManagerRequestDetail;
  action: DecisionAction;
  onClose: () => void; // closed without a decision
  onDecided: (updated: ManagerRequestDetail) => void;
  // 409: already decided by someone else, or approving would exceed the allowance (R12)
  onConflict: (message: string) => void;
};

/** Approve or reject, with a comment. Decisions are final (Q9), so they are confirmed first. */
export function DecisionDialog({
  request,
  action,
  onClose,
  onDecided,
  onConflict,
}: DecisionDialogProps) {
  const commentRef = useRef<HTMLTextAreaElement>(null);
  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const isReject = action === "reject";
  // Count what the server will store: trimmed, with an emoji as 1 character.
  const length = [...comment.trim()].length;

  function showCommentError(message: string) {
    setCommentError(message);
    commentRef.current?.focus();
  }

  async function handleConfirm() {
    setError(null);
    setCommentError(null);

    // R11, checked here for a quick answer. The API enforces the same rule.
    if (isReject && length === 0) {
      showCommentError("Please give a reason, so the employee understands the decision.");
      return;
    }
    if (length > COMMENT_MAX_LENGTH) {
      showCommentError(`Please keep the comment to ${COMMENT_MAX_LENGTH} characters or fewer.`);
      return;
    }

    setSaving(true);
    try {
      const updated = await api<ManagerRequestDetail>(`/leave-requests/${request.id}/${action}`, {
        method: "POST",
        body: { comment },
      });
      onDecided(updated);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        onConflict(err.message);
        return;
      }
      setSaving(false);
      if (err instanceof ApiError && err.fieldErrors.comment) {
        showCommentError(err.fieldErrors.comment.join(" "));
      } else {
        setError(
          err instanceof ApiError ? err.message : "Something went wrong. Please try again.",
        );
      }
    }
  }

  return (
    <ConfirmDialog
      title={isReject ? "Reject this request?" : "Approve this request?"}
      summary={
        <>
          {request.employee_name}: {LEAVE_TYPE_LABELS[request.leave_type]},{" "}
          {formatDateRange(request.start_date, request.end_date)} (
          {pluralDays(request.working_days)}). This decision can&apos;t be changed later.
        </>
      }
      confirmLabel={isReject ? "Reject request" : "Approve request"}
      confirmClassName={isReject ? "btn-danger" : "btn-primary"}
      saving={saving}
      error={error}
      onConfirm={handleConfirm}
      onClose={onClose}
    >
      <div className="field">
        <label htmlFor="comment">
          {isReject ? "Reason for rejecting (required)" : "Comment (optional)"}
        </label>
        <textarea
          id="comment"
          ref={commentRef}
          rows={4}
          required={isReject}
          value={comment}
          onChange={(event) => setComment(event.target.value)}
          aria-invalid={commentError ? true : undefined}
          aria-describedby={commentError ? "comment-error comment-count" : "comment-count"}
        />
        <p
          id="comment-count"
          className={`hint ${length > COMMENT_MAX_LENGTH ? "field-error" : "muted"}`}
        >
          {length} / {COMMENT_MAX_LENGTH} characters
        </p>
        {commentError && (
          <p id="comment-error" role="alert" className="field-error">{commentError}</p>
        )}
      </div>
    </ConfirmDialog>
  );
}
