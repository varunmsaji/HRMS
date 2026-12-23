import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { platformApi, type FaceComparison, type FaceComparisonSummary } from "@/lib/platform/api";

import FaceComparisonPage from "./page";

const engine = {
  provider: "FACEPP",
  matched: 2,
  latency: { samples: 2, p50_ms: 900, p95_ms: 1200 },
  failures: { errors: 0, timeouts: 0, error_rate: 0 },
  labelled: {
    genuine_attempts: 4,
    impostor_attempts: 0,
    false_rejects: 1,
    false_accepts: 0,
    far: null,
    frr: 0.25,
  },
};
const summary: FaceComparisonSummary = {
  total: 5,
  comparable: 4,
  both_matched: 3,
  both_rejected: 0,
  primary_only_matched: 1,
  shadow_only_matched: 0,
  agreement_pct: 75,
  shadow_not_enrolled: 1,
  primary: engine,
  shadow: { ...engine, provider: "OPENSOURCE" },
};
const row: FaceComparison = {
  id: "r1",
  created_at: "2026-12-23T04:00:00Z",
  employee_id: "e1",
  employee_code: "EMP-1",
  employee_name: "Asha Rao",
  primary_provider: "FACEPP",
  shadow_provider: "OPENSOURCE",
  primary_result: "MATCHED",
  shadow_result: "NO_MATCH",
  primary_matched: true,
  shadow_matched: false,
  primary_score: "0.9700",
  shadow_score: "0.2000",
  primary_threshold: "0.9000",
  shadow_threshold: "0.4500",
  primary_latency_ms: 900,
  shadow_latency_ms: 200,
  results_agree: false,
  primary_error: null,
  ground_truth: null,
};
const pagination = { page: 1, per_page: 25, total: 1, total_pages: 1 };

describe("platform face comparison page", () => {
  beforeEach(() => {
    vi.spyOn(platformApi, "listCompanies").mockResolvedValue({
      items: [{ id: "c1", name: "Acme" }] as never,
      pagination: pagination as never,
    });
    vi.spyOn(platformApi, "faceSetup").mockResolvedValue({
      enabled: true,
      primary_provider: "facepp",
      shadow_provider: "opensource",
    });
    vi.spyOn(platformApi, "faceSummary").mockResolvedValue(summary);
    vi.spyOn(platformApi, "faceComparisons").mockResolvedValue({
      items: [row],
      pagination: pagination as never,
    });
  });
  afterEach(() => vi.restoreAllMocks());

  it("shows both verdicts and the sample size behind each rate", async () => {
    render(<FaceComparisonPage />);
    expect(await screen.findByText("Asha Rao")).toBeInTheDocument();
    expect(screen.getByText("Accepted")).toBeInTheDocument();
    expect(screen.getByText("Rejected")).toBeInTheDocument();
    expect(screen.getByText("75%")).toBeInTheDocument();
    expect(screen.getAllByText("25.0% (1 of 4 marked)")).toHaveLength(2);
    expect(screen.getAllByText("— (0 of 0 marked)")).toHaveLength(2);
    expect(platformApi.faceSummary).toHaveBeenCalledWith({
      company_id: "c1",
      primary_provider: "facepp",
      shadow_provider: "opensource",
    });
  });

  it("saves who really punched and refreshes the totals", async () => {
    const save = vi.spyOn(platformApi, "labelFaceComparison").mockResolvedValue(row);
    render(<FaceComparisonPage />);
    fireEvent.change(await screen.findByLabelText("Who punched as Asha Rao"), {
      target: { value: "IMPOSTOR" },
    });
    await waitFor(() => expect(save).toHaveBeenCalledWith("c1", "r1", "IMPOSTOR"));
    await waitFor(() => expect(platformApi.faceSummary).toHaveBeenCalledTimes(2));
  });
});
