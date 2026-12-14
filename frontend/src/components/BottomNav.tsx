/** The tab bar. Unknown carries a badge, since it is the page that needs action. */

import { NavLink } from "react-router-dom";

import { useSummary } from "@/api/hooks";

const tabs = [
  { to: "/", label: "Home" },
  { to: "/inventory", label: "Stock" },
  { to: "/unknown", label: "Unknown" },
  { to: "/history", label: "History" },
];

export default function BottomNav() {
  // Shares the cache with Home, so this costs no extra request there.
  const summary = useSummary("week");
  const unknownCount = summary.data?.unknown_count ?? 0;

  return (
    <nav className="fixed inset-x-0 bottom-0 flex border-t border-gray-200 bg-white pb-3">
      {tabs.map((tab) => (
        <NavLink
          key={tab.to}
          to={tab.to}
          end={tab.to === "/"}
          className={({ isActive }) =>
            `flex min-h-13 flex-1 items-center justify-center gap-1.5 text-xs ${
              isActive ? "font-bold text-brand" : "text-muted"
            }`
          }
        >
          {tab.label}
          {tab.to === "/unknown" && unknownCount > 0 && (
            <span className="rounded-full bg-brand px-1.5 py-0.5 text-[10px] font-semibold text-white">
              {unknownCount}
            </span>
          )}
        </NavLink>
      ))}
    </nav>
  );
}
