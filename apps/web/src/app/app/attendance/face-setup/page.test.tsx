import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api/client", () => ({ apiClient: { get: vi.fn() } }));

import FaceSetupPage from "@/app/app/attendance/face-setup/page";
import { apiClient } from "@/lib/api/client";

const get = vi.mocked(apiClient.get);
beforeEach(() => vi.clearAllMocks());

describe("Face setup page", () => {
  it("reads the canonical status from the server", async () => {
    get.mockResolvedValue({
      profile: null,
      open_window: null,
      enrollment_state: "ENROLLMENT_AVAILABLE",
    });
    render(<FaceSetupPage />);
    expect(await screen.findByText(/Status: Enrollment open/)).toBeInTheDocument();
    expect(get).toHaveBeenCalledWith("/attendance/face-enrollment/me");
  });

  it("says how many tries are left while enrollment is open", async () => {
    get.mockResolvedValue({
      profile: null,
      open_window: null,
      enrollment_state: "ENROLLMENT_AVAILABLE",
      attempts_remaining: 1,
      max_attempts: 5,
    });
    render(<FaceSetupPage />);
    expect(await screen.findByText(/You have 1 try left/)).toBeInTheDocument();
  });

  it("shows no tries line when the server does not say (older server)", async () => {
    get.mockResolvedValue({
      profile: null,
      open_window: null,
      enrollment_state: "ENROLLMENT_AVAILABLE",
    });
    render(<FaceSetupPage />);
    await screen.findByText(/Status: Enrollment open/);
    expect(screen.queryByText(/tries? left/)).not.toBeInTheDocument();
  });

  it("after a rejection with a reason, shows the matching tip", async () => {
    get.mockResolvedValue({
      profile: { status: "REJECTED", review_reason_code: "BLURRY", review_note: null },
      open_window: null,
      enrollment_state: "REJECTED",
    });
    render(<FaceSetupPage />);
    expect(await screen.findByText(/Hold the phone steady/)).toBeInTheDocument();
  });

  it("shows an error state", async () => {
    get.mockRejectedValue(new Error("x"));
    render(<FaceSetupPage />);
    expect(await screen.findByText(/Couldn’t load your enrollment status/)).toBeInTheDocument();
  });
});
