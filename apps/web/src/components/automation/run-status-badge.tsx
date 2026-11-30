import { Badge } from "@/components/ui/badge";
import { STATUS_LABEL, STATUS_TONE } from "@/lib/automation/labels";
import type { RunStatus } from "@/lib/automation/types";

/** The outcome of a run, in words as well as colour. */
export function RunStatusBadge({ status }: { status: RunStatus }) {
  return <Badge variant={STATUS_TONE[status]}>{STATUS_LABEL[status]}</Badge>;
}
