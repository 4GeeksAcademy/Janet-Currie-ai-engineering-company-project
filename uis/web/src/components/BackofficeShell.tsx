"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useAuth } from "@/components/AuthProvider";

const groups = [
  {
    label: "Incidents",
    links: [
      { href: "/incidents", label: "Incidents" },
      { href: "/incidents/new", label: "Register incident" },
    ],
  },
  {
    label: "Inventory",
    links: [{ href: "/backoffice/inventory/products", label: "Inventory" }],
  },
  {
    label: "Reporting",
    links: [
      { href: "/operations", label: "Operations" },
      { href: "/backoffice/reporting/monthly-clinic-supply-performance", label: "Clinic supply report" },
    ],
  },
  {
    label: "Compliance",
    links: [
      { href: "/knowledge", label: "Knowledge assistant" },
      { href: "/backoffice/rfp", label: "RFP intake" },
      { href: "/suppliers", label: "Supplier directory" },
    ],
  },
  {
    label: "Account",
    links: [
      { href: "/account/profile", label: "Profile" },
      { href: "/account/change-password", label: "Change password" },
    ],
  },
];

export function BackofficeShell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const displayName = user?.profile.name || user?.email || "Signed in";

  return (
    <div className="min-h-screen md:grid md:grid-cols-[240px_1fr]">
      <aside className="border-b border-slate-800 bg-slate-950 text-slate-100 md:border-b-0 md:border-r">
        <div className="px-5 py-6">
          <Link href="/" className="text-xl font-semibold text-white">
            HealthCore Digital
          </Link>
        </div>
        <nav className="flex flex-wrap gap-4 px-3 pb-4 md:flex-col md:flex-nowrap md:gap-5" aria-label="Backoffice">
          {groups.map((group) => (
            <div key={group.label}>
              <p className="px-3 text-xs font-semibold text-slate-400">{group.label}</p>
              <div className="mt-1 flex flex-wrap gap-1 md:flex-col">
                {group.links.map((item) => (
                  <Link
                    key={item.href}
                    href={item.href}
                    className="rounded-md px-3 py-2 text-sm font-medium text-slate-200 hover:bg-slate-800 hover:text-white"
                  >
                    {item.label}
                  </Link>
                ))}
              </div>
            </div>
          ))}
        </nav>
      </aside>
      <div className="min-h-screen">
        <header className="flex flex-wrap items-center justify-end gap-3 border-b border-slate-200 bg-white px-6 py-4">
          <div className="flex items-center gap-3 text-sm">
            <span className="text-slate-600">
              {displayName}
              {user ? <span className="text-slate-600"> · {user.role}</span> : null}
            </span>
            <button
              type="button"
              onClick={logout}
              className="rounded-md border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Sign out
            </button>
          </div>
        </header>
        <main className="px-6 py-8">{children}</main>
      </div>
    </div>
  );
}
