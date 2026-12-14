/** The three states every page shares: loading, failed, and nothing to show. */

import type { ReactNode } from "react";

import { ApiError } from "@/api/client";

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <p className="py-10 text-center text-sm text-muted" role="status">
      {label}…
    </p>
  );
}

export function ErrorMessage({ error }: { error: unknown }) {
  const message =
    error instanceof ApiError
      ? error.message
      : "Could not reach the backend. Is it running?";
  return (
    <p className="rounded-lg bg-warn p-4 text-sm text-ink" role="alert">
      {message}
    </p>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="py-8 text-center text-sm text-muted">{children}</p>;
}
