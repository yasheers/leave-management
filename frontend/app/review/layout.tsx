import type { Metadata } from "next";

// "default" is this page's own title. The template is repeated here because a plain string
// title in a layout stops the root template from reaching the pages below it.
export const metadata: Metadata = { title: { default: "Team requests", template: "%s · LeaveDesk" } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
