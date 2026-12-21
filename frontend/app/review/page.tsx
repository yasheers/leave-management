import { AppShell } from "@/components/AppShell";

export default function ReviewPage() {
  return (
    <AppShell role="MANAGER" title="Team requests">
      <div className="card">
        <p className="muted">Your team&apos;s leave requests will appear here (issue #7).</p>
      </div>
    </AppShell>
  );
}
