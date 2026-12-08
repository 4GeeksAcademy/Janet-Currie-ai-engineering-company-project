import Link from "next/link";

const sections = [
  { href: "/operations", label: "Operations" },
  { href: "/incidents", label: "Incidents" },
  { href: "/backoffice/inventory/products", label: "Inventory" },
  { href: "/backoffice/reporting/monthly-clinic-supply-performance", label: "Clinic supply" },
  { href: "/knowledge", label: "Compliance assistant" },
  { href: "/backoffice/rfp", label: "RFP intake" },
  { href: "/suppliers", label: "Suppliers" },
];

export default function WelcomePage() {
  return (
    <div className="mx-auto max-w-3xl">
      <h2 className="text-3xl font-semibold tracking-tight text-slate-900">HealthCore Digital</h2>
      <ul className="mt-8 grid gap-3 sm:grid-cols-2">
        {sections.map((section) => (
          <li key={section.href}>
            <Link
              href={section.href}
              className="block rounded-xl border border-slate-200 bg-white px-5 py-4 text-sm font-semibold text-slate-900 shadow-sm hover:border-sky-300 hover:bg-sky-50"
            >
              {section.label}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
