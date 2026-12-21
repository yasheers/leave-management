import { AppShell } from "@/components/AppShell";

export default function RequestsPage() {
  return (
    <AppShell role="EMPLOYEE" title="My requests">
      <div className="card">
        <p className="muted">Your leave requests will appear here (issue #6).</p>
      </div>
    </AppShell>
  );
}
