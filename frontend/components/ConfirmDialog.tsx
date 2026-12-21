"use client";

import { useEffect, useRef } from "react";

type ConfirmDialogProps = {
  title: string;
  summary: React.ReactNode; // what is about to happen, read out when the dialog opens
  confirmLabel: string;
  confirmClassName?: string;
  dismissLabel?: string;
  saving: boolean;
  error: string | null;
  onConfirm: () => void;
  onClose: () => void; // closed without confirming (Esc or the dismiss button)
  children?: React.ReactNode; // extra fields, e.g. a comment box
};

/**
 * Confirmation before an action that can't be undone.
 * showModal() on the native <dialog> gives us the accessible behaviour for free: focus moves in and
 * stays in, the page behind is inactive, Esc closes it, and closing returns focus to the button.
 */
export function ConfirmDialog({
  title,
  summary,
  confirmLabel,
  confirmClassName = "btn-primary",
  dismissLabel = "Cancel",
  saving,
  error,
  onConfirm,
  onClose,
  children,
}: ConfirmDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const dismissRef = useRef<HTMLButtonElement>(null);
  const hasFields = Boolean(children);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal(); // focuses the first field or button
    // With no fields, the first button would be the confirm one, so a stray Enter would act.
    // Start on the safe choice instead.
    if (!hasFields) dismissRef.current?.focus();
  }, [hasFields]);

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
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          onConfirm();
        }}
      >
        <h2 id="dialog-title">{title}</h2>
        <p id="dialog-summary">{summary}</p>
        {error && <p role="alert" className="alert alert-error">{error}</p>}
        {children}
        <div className="form-actions">
          <button type="submit" className={`btn ${confirmClassName}`} disabled={saving}>
            {saving ? "Saving…" : confirmLabel}
          </button>
          <button
            ref={dismissRef}
            type="button"
            className="btn btn-ghost"
            disabled={saving}
            onClick={() => dialogRef.current?.close()}
          >
            {dismissLabel}
          </button>
        </div>
      </form>
    </dialog>
  );
}
