/** Spent against used, one point per week, oldest on the left. */

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { formatMoney, formatMoneyShort } from "@/lib/money";
import type { WeekPoint } from "@/api/types";

/** "2026-09-28" becomes "28/9", which fits a phone. */
function shortDate(isoDate: string): string {
  const [, month, day] = isoDate.split("-");
  return `${Number(day)}/${Number(month)}`;
}

export default function SpendChart({ weeks }: { weeks: WeekPoint[] }) {
  const data = weeks.map((week) => ({
    week: shortDate(week.week_start),
    Spent: week.spent_ore,
    Used: week.used_ore,
  }));

  return (
    // A fixed height: ResponsiveContainer needs a parent with one to measure.
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={data}
          margin={{ top: 4, right: 4, bottom: 0, left: -12 }}
        >
          <CartesianGrid stroke="#e8ece9" vertical={false} />
          <XAxis
            dataKey="week"
            tick={{ fontSize: 11 }}
            // Every other label, so twelve weeks do not overlap.
            interval={1}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 11 }}
            tickFormatter={(ore: number) => formatMoneyShort(ore)}
            tickLine={false}
            axisLine={false}
            width={64}
          />
          <Tooltip formatter={(value) => formatMoney(Number(value))} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line
            type="monotone"
            dataKey="Spent"
            stroke="#0f5f57"
            strokeWidth={2}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="Used"
            stroke="#9aa8a1"
            strokeWidth={2}
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
