import { TriangleAlert } from "lucide-react";

import { Button } from "@/components/ui/button";

/** Says which pick-lists could not be loaded, so an empty list is not mistaken for "there are
 * none". Renders nothing when they all loaded. */
export function ReferenceListNotice({
  failed,
  onRetry,
}: {
  failed: readonly string[] | undefined;
  onRetry?: () => void;
}) {
  if (!failed || failed.length === 0) return null;
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-3 rounded-lg border border-warning-border bg-warning-subtle/60 px-4 py-3 text-sm text-foreground"
    >
      <TriangleAlert className="h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
      <p className="min-w-0 flex-1">
        Could not load: {failed.join(", ")}. Names and choices from these lists are missing.
      </p>
      {onRetry ? (
        <Button type="button" variant="outline" size="sm" onClick={onRetry}>
          Try again
        </Button>
      ) : null}
    </div>
  );
}
