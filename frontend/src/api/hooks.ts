/**
 * One hook per thing a page needs.
 *
 * Pages call these and render; they never build URLs or calculate totals. The
 * query keys double as the invalidation targets for mutations, so a key and
 * its shape live in one place.
 */

import { useQuery } from "@tanstack/react-query";

import { api, query } from "@/api/client";
import type { Period, Summary, WeekPoint } from "@/api/types";

export const keys = {
  summary: (period: Period) => ["summary", period] as const,
  weekly: (weeks: number) => ["summary", "weekly", weeks] as const,
};

/** Spent, used and gap for the current week or month, plus the previous one. */
export function useSummary(period: Period) {
  return useQuery({
    queryKey: keys.summary(period),
    queryFn: () => api.get<Summary>(`/api/summary${query({ period })}`),
  });
}

/** One point per week for the chart, oldest first. */
export function useWeeklyTotals(weeks: number) {
  return useQuery({
    queryKey: keys.weekly(weeks),
    queryFn: () =>
      api.get<WeekPoint[]>(`/api/summary/weekly${query({ weeks })}`),
  });
}
