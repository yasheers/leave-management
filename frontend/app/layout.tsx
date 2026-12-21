import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Leave Management",
  description: "Request and approve time off",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
