import type { Metadata } from "next";
import { Shell } from "@/components/shell";
import { AgentTools } from "@/components/agent-tools";
import "./globals.css";
import "./forms.css";
export const metadata: Metadata = {
  title: "Australia WHV Job Tracker",
  description:
    "Track South Australia opportunities, evidence and applications for March 2027.",
  icons: { icon: "/favicon.svg" },
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <AgentTools />
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
