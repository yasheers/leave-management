"use client";

import { useEffect, useRef, useState } from "react";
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
  onConflict: (message: string) => void; // 409: someone already decided this request
};

/**
 * Confirmation before a decision, because decisions are final (Q9).
 * showModal() on the native <dialog> gives us the accessible behaviour for free: focus moves in and
 * stays in, the page behind is inactive, Esc closes it, and closing returns focus to the button.
 */
export function DecisionDialog({
  request,
  action,
  onClose,
  onDecided,
  onConflict,
}: DecisionDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const commentRef = useRef<HTMLTextAreaElement>(null);
  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const isReject = action === "reject";
  // Count what the server will store: trimmed, with an emoji as 1 character.
  const length = [...comment.trim()].length;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  function showCommentError(message: string) {
    setCommentError(message);
    commentRef.current?.focus();
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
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
    <dialog
      ref={dialogRef}
      className="dialog"
      role="dialog"
      aria-modal="true"
      aria-labelledby="dialog-title"
      aria-describedby="dialog-summary"
      onCancel={(event) => {
        if (saving) event.preventDefault(); // "cancel" is Esc: ignore it while saving
      }}
      onClose={onClose}
    >
      <form onSubmit={handleSubmit} noValidate>
        <h2 id="dialog-title">{isReject ? "Reject this request?" : "Approve this request?"}</h2>
        <p id="dialog-summary">
          {request.employee_name}: {LEAVE_TYPE_LABELS[request.leave_type]},{" "}
          {formatDateRange(request.start_date, request.end_date)} (
          {pluralDays(request.working_days)}). This decision can&apos;t be changed later.
        </p>
        {error && <p role="alert" className="alert alert-error">{error}</p>}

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

        <div className="form-actions">
          <button
            type="submit"
            className={`btn ${isReject ? "btn-danger" : "btn-primary"}`}
            disabled={saving}
          >
            {saving ? "Saving…" : isReject ? "Reject request" : "Approve request"}
          </button>
          <button
            type="button"
            className="btn btn-ghost"
            disabled={saving}
            onClick={() => dialogRef.current?.close()}
          >
            Cancel
          </button>
        </div>
      </form>
    </dialog>
  );
}
