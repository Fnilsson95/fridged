/** Spent, used and gap for one period, each against the period before. */

import { formatMoney, percentChange } from "@/lib/money";
import type { Totals } from "@/api/types";

function Change({ current, previous }: { current: number; previous: number }) {
  const percent = percentChange(current, previous);
  if (percent === null) {
    // Nothing last period, so a percentage would be meaningless.
    return <span className="text-xs text-muted">no comparison</span>;
  }
  const rounded = Math.round(percent);
  const arrow = rounded > 0 ? "▲" : rounded < 0 ? "▼" : "–";
  return (
    <span className="text-xs text-muted">
      {arrow} {Math.abs(rounded)}% vs last
    </span>
  );
}

function Row({
  label,
  current,
  previous,
  strong = false,
}: {
  label: string;
  current: number;
  previous: number;
  strong?: boolean;
}) {
  return (
    <div className="flex items-baseline justify-between py-1.5">
      <span className="text-sm text-muted">{label}</span>
      <span className="text-right">
        <span
          className={
            strong ? "text-lg font-semibold text-brand" : "text-lg text-ink"
          }
        >
          {formatMoney(current)}
        </span>
        <br />
        <Change current={current} previous={previous} />
      </span>
    </div>
  );
}

export default function PeriodTotals({
  current,
  previous,
}: {
  current: Totals;
  previous: Totals;
}) {
  return (
    <div className="divide-y divide-gray-100">
      <Row
        label="Spent"
        current={current.spent_ore}
        previous={previous.spent_ore}
      />
      <Row
        label="Used"
        current={current.used_ore}
        previous={previous.used_ore}
      />
      <Row
        label="Gap"
        current={current.gap_ore}
        previous={previous.gap_ore}
        strong
      />
    </div>
  );
}
