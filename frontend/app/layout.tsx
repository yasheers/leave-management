import type { Metadata } from "next";
import { AuthProvider } from "@/components/AuthProvider";
import "./globals.css";

export const metadata: Metadata = {
  // Each page sets its own title in a small layout.tsx, e.g. "My requests · LeaveDesk".
  title: { template: "%s · LeaveDesk", default: "LeaveDesk" },
  description: "Request and approve time off",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB">
      <body>
        {/* First Tab stop on every page: jump past the top bar to the page content. */}
        <a href="#main" className="skip-link">Skip to main content</a>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
