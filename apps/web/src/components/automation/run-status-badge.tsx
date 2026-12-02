import { Badge } from "@/components/ui/badge";
import { STATUS_LABEL, STATUS_TONE } from "@/lib/automation/labels";
import type { RunStatus } from "@/lib/automation/types";

/** The outcome of a run, in words as well as colour. `inProgress` is a daily check that is
 * working through a large company over several runs (see `isContinuing`). */
export function RunStatusBadge({ status, inProgress = false }: { status: RunStatus; inProgress?: boolean }) {
  if (inProgress) return <Badge variant="info">In progress</Badge>;
  return <Badge variant={STATUS_TONE[status]}>{STATUS_LABEL[status]}</Badge>;
}
