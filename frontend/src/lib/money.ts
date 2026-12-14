/**
 * Money helpers.
 *
 * The API speaks öre, always as whole numbers: 1250 means 12,50 kr. Nothing
 * here rounds or does arithmetic on kronor, so the integers the backend sends
 * are the integers it gets back.
 */

const KRONOR = new Intl.NumberFormat("sv-SE", {
  style: "currency",
  currency: "SEK",
  minimumFractionDigits: 2,
});

const KRONOR_SHORT = new Intl.NumberFormat("sv-SE", {
  style: "currency",
  currency: "SEK",
  maximumFractionDigits: 0,
});

/** 1250 becomes "12,50 kr". */
export function formatMoney(ore: number): string {
  return KRONOR.format(ore / 100);
}

/** 125000 becomes "1 250 kr", for axis labels where decimals are noise. */
export function formatMoneyShort(ore: number): string {
  return KRONOR_SHORT.format(ore / 100);
}

/**
 * Turn what someone typed into öre: "12,50", "12.50" and "12" all give 1250.
 *
 * Returns null when the text is not a price, so a form can say so rather than
 * sending NaN to the API.
 */
export function parseMoney(text: string): number | null {
  const cleaned = text.trim().replace(/\s/g, "").replace(",", ".");
  if (!/^\d+(\.\d{1,2})?$/.test(cleaned)) return null;
  return Math.round(Number(cleaned) * 100);
}

/**
 * The change from one period to the next, as a share of the earlier one.
 *
 * Returns null when there is nothing to compare against, because "up from
 * zero" has no meaningful percentage. The caller shows a dash instead.
 */
export function percentChange(
  current: number,
  previous: number,
): number | null {
  if (previous === 0) return null;
  return ((current - previous) / previous) * 100;
}
