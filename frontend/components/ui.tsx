import type { ReactNode } from "react";
import { AlertCircle, ArrowUpRight } from "lucide-react";

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: string;
}) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}
export function statusTone(value: string) {
  if (["Confirmed eligible", "Excellent", "Offer", "Accepted"].includes(value))
    return "green";
  if (["Likely eligible", "Possible", "Follow-up", "High"].includes(value))
    return "amber";
  if (["Applied", "Interview", "Interested", "Good"].includes(value))
    return "blue";
  if (["Rejected", "Not eligible", "Poor"].includes(value)) return "red";
  return "neutral";
}
export function ErrorMessage({ message }: { message: string }) {
  return (
    <div role="alert" className="error">
      <AlertCircle size={18} />
      {message}
    </div>
  );
}
export function PageHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <header className="page-header">
      <div>
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        {description && <p className="muted">{description}</p>}
      </div>
      {action}
    </header>
  );
}
export function ExternalLink({
  href,
  children,
}: {
  href: string | null;
  children: ReactNode;
}) {
  if (!href || !/^https?:\/\//i.test(href)) return <span>{children}</span>;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="external-link"
    >
      {children}
      <ArrowUpRight size={14} />
    </a>
  );
}
export function Empty({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty">
      <h3>{title}</h3>
      {children && <p className="muted">{children}</p>}
    </div>
  );
}
