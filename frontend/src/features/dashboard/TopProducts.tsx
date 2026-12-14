/** What most of this period's money went into. */

import { Link } from "react-router-dom";

import { formatMoney } from "@/lib/money";
import type { TopProduct } from "@/api/types";

export default function TopProducts({ products }: { products: TopProduct[] }) {
  return (
    <ul className="divide-y divide-gray-100">
      {products.map((row) => (
        <li key={row.product.id}>
          <Link
            to={`/products/${row.product.id}`}
            className="flex min-h-11 items-center justify-between gap-3 py-2"
          >
            <span className="min-w-0">
              <span className="block truncate text-sm text-ink">
                {row.product.name ?? row.product.barcode}
              </span>
              <span className="text-xs text-muted">
                {row.scan_count} {row.scan_count === 1 ? "scan" : "scans"}
              </span>
            </span>
            <span className="shrink-0 text-sm text-ink">
              {formatMoney(row.spent_ore)}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
