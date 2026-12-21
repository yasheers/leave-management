"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { LoadError } from "@/components/LoadError";
import { RequestDecision, RequestFacts, RequestHistory } from "@/components/RequestSections";
import type { LeaveRequestDetail } from "@/lib/leave";
import { useApiData } from "@/lib/useApiData";

function RequestDetail({ id }: { id: string }) {
  const { data: request, error, retry } = useApiData<LeaveRequestDetail>(`/leave-requests/${id}`);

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
      <RequestDecision request={request} />
      <RequestHistory request={request} />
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
