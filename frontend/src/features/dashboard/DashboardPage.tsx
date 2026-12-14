/** Home: what this week and this month cost, and where the money went. */

import { Link } from "react-router-dom";

import { useSummary, useWeeklyTotals } from "@/api/hooks";
import { Empty, ErrorMessage, Loading } from "@/components/Feedback";
import Panel from "@/components/Panel";
import PeriodTotals from "@/features/dashboard/PeriodTotals";
import SpendChart from "@/features/dashboard/SpendChart";
import TopProducts from "@/features/dashboard/TopProducts";

const CHART_WEEKS = 12;

export default function DashboardPage() {
  const week = useSummary("week");
  const month = useSummary("month");
  const weekly = useWeeklyTotals(CHART_WEEKS);

  const error = week.error ?? month.error ?? weekly.error;
  if (error) return <ErrorMessage error={error} />;
  // One check for all three, which also tells TypeScript the data is there.
  if (!week.data || !month.data || !weekly.data) return <Loading />;

  const unknownCount = week.data.unknown_count;
  const nothingScannedYet =
    weekly.data.every(
      (point) => point.spent_ore === 0 && point.used_ore === 0,
    ) && week.data.top_products.length === 0;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold text-ink">fridged</h1>

      {unknownCount > 0 && (
        <Link
          to="/unknown"
          className="flex min-h-11 items-center justify-between rounded-xl bg-warn px-4 py-3 text-sm text-ink"
        >
          <span>
            {unknownCount} {unknownCount === 1 ? "item needs" : "items need"}{" "}
            details
          </span>
          <span aria-hidden="true">›</span>
        </Link>
      )}

      {nothingScannedYet ? (
        <Panel>
          <Empty>Nothing scanned yet. Scan something in IN mode.</Empty>
        </Panel>
      ) : (
        <>
          <Panel title="This week">
            <PeriodTotals
              current={week.data.current}
              previous={week.data.previous}
            />
          </Panel>

          <Panel title="This month">
            <PeriodTotals
              current={month.data.current}
              previous={month.data.previous}
            />
          </Panel>

          <Panel title={`Last ${CHART_WEEKS} weeks`}>
            <SpendChart weeks={weekly.data} />
          </Panel>

          <Panel title="Most spent this week">
            {week.data.top_products.length === 0 ? (
              <Empty>No purchases yet this week.</Empty>
            ) : (
              <TopProducts products={week.data.top_products} />
            )}
          </Panel>
        </>
      )}
    </div>
  );
}
