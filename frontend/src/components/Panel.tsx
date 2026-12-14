/** A white card. Every block on a page sits in one of these. */

import type { ReactNode } from "react";

export default function Panel({
  title,
  action,
  children,
}: {
  title?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="rounded-xl bg-white p-4 shadow-sm">
      {title && (
        <header className="mb-3 flex items-baseline justify-between">
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}
