import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { isAbortError } from "@/hooks/use-latest-request";
import { reportHandledError } from "@/lib/observability/report-client-error";

export interface ReferenceLists {
  /** The list, or `[]` when it could not be read — then `label` is added to `failed`. */
  load: <T>(path: string, label: string) => Promise<T[]>;
  /** Names of the lists that could not be read, for `ReferenceListNotice`. */
  failed: string[];
}

/** Loads the pick-lists a form offers (branches, departments…). One that fails does not take the
 * page down, but it is remembered, so the page can say so instead of showing an empty list that
 * looks as if the company had none. A cancelled request still propagates.
 *
 * `readOnly` is for a page that only shows names from the lists: someone who may open the page but
 * not read the lists (a team manager) has nothing to retry, so being refused is not reported. */
export function referenceLists({
  signal,
  readOnly = false,
}: { signal?: AbortSignal; readOnly?: boolean } = {}): ReferenceLists {
  const failed: string[] = [];
  return {
    failed,
    load: async <T>(path: string, label: string): Promise<T[]> => {
      try {
        return await (signal ? apiClient.get<T[]>(path, { signal }) : apiClient.get<T[]>(path));
      } catch (error) {
        if (isAbortError(error)) throw error;
        reportHandledError(error);
        const refused = error instanceof ApiError && error.status === 403;
        if (!(readOnly && refused)) failed.push(label);
        return [];
      }
    },
  };
}
