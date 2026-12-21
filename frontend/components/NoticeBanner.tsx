"use client";

import { useEffect, useRef } from "react";

export type Notice = { kind: "success" | "error"; text: string };

/**
 * The result of an action. Keyboard focus moves here, because the button that was pressed
 * (Approve, Cancel...) usually disappears once the request is no longer pending.
 */
export function NoticeBanner({ notice, children }: { notice: Notice; children?: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    ref.current?.focus();
  }, [notice]);

  return (
    <div
      ref={ref}
      tabIndex={-1} // focusable from code, but not a Tab stop
      role={notice.kind === "error" ? "alert" : "status"}
      className={`alert alert-${notice.kind}`}
    >
      {notice.text} {children}
    </div>
  );
}
