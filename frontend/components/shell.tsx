"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BriefcaseBusiness,
  LayoutDashboard,
  Send,
  Building2,
  ChartNoAxesCombined,
  Settings,
  MapPin,
  ArrowUpRight,
} from "lucide-react";

const navigation = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/activity", label: "Activity Inbox", icon: Send },
  { href: "/sync", label: "Sources / Sync", icon: ArrowUpRight },
  { href: "/imports", label: "Import & review", icon: BriefcaseBusiness },
  { href: "/jobs", label: "Jobs", icon: BriefcaseBusiness },
  { href: "/applications", label: "Applications", icon: Send },
  { href: "/companies", label: "Companies", icon: Building2 },
  { href: "/analytics", label: "Analytics", icon: ChartNoAxesCombined },
  { href: "/settings", label: "Settings", icon: Settings },
];
export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside className="sidebar">
        <Link href="/" className="brand">
          <span className="brand-mark">
            W<span>↗</span>
          </span>
          <span>
            WHV Tracker<small>AUSTRALIA / 2027</small>
          </span>
        </Link>
        <div className="workspace-label">YOUR WORKSPACE</div>
        <nav aria-label="Main navigation">
          {navigation.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={
                (href === "/" ? pathname === href : pathname.startsWith(href))
                  ? "page"
                  : undefined
              }
            >
              <Icon size={19} />
              {label}
            </Link>
          ))}
        </nav>
        <div className="journey-card">
          <MapPin size={19} />
          <p>
            Next stop
            <br />
            <strong>South Australia</strong>
          </p>
          <span>Arriving March 2027</span>
          <div className="journey-line" />
          <small>WHV work → Software & Cloud</small>
        </div>
        <div className="sidebar-bottom">
          <span className="avatar">JW</span>
          <span>
            My job search<small>Personal workspace</small>
          </span>
        </div>
      </aside>
      <div className="workspace">
        <div className="topbar">
          <span>
            <span className="status-dot" /> SOUTH AUSTRALIA
          </span>
          <a
            href="https://immi.homeaffairs.gov.au/what-we-do/whm-program/specified-work-conditions/specified-work-417"
            target="_blank"
            rel="noreferrer"
          >
            Visa guidance <ArrowUpRight size={14} />
          </a>
        </div>
        <main id="main">{children}</main>
        <footer>
          Australia WHV Job Tracker{" "}
          <span>Evidence first. Every opportunity in one place.</span>
        </footer>
      </div>
    </div>
  );
}
