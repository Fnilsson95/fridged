/**
 * Names for the shapes the API returns.
 *
 * Everything here comes from schema.d.ts, which is generated from the
 * backend's own OpenAPI document (`npm run types`). Nothing is typed by hand,
 * so a change in the backend turns into a compile error here rather than a
 * bug in the browser.
 */

import type { components } from "@/api/schema";

type Schemas = components["schemas"];

export type Totals = Schemas["Totals"];
export type Summary = Schemas["SummaryOut"];
export type TopProduct = Schemas["TopProduct"];
export type WeekPoint = Schemas["WeekPoint"];
export type Product = Schemas["ProductSummary"];
export type ProductWithStock = Schemas["ProductWithStock"];
export type ProductUpdate = Schemas["ProductUpdate"];
export type EventOut = Schemas["EventOut"];
export type EventPage = Schemas["EventPage"];

export type Period = Summary["period"];
