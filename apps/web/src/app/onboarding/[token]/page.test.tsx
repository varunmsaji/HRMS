import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ useParams: () => ({ token: "tok" }) }));
vi.mock("@/components/common/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));
vi.mock("@/lib/api/client", () => ({
  apiClient: { get: vi.fn(), patch: vi.fn(), post: vi.fn(), delete: vi.fn() },
}));

import OnboardingWizardPage from "@/app/onboarding/[token]/page";
import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import type { PublicOnboardingCase } from "@/lib/onboarding/types";

const LOGO = "data:image/png;base64,iVBORw0KGgo=";

const baseCase: PublicOnboardingCase = {
  status: "IN_PROGRESS",
  candidate_first_name: "Asha",
  candidate_last_name: null,
  proposed_joining_date: "2027-01-15",
  writable: true,
  personal_info: { first_name: "Asha" },
  address_info: {},
  emergency_contact: {},
  bank_info: {},
  statutory_info: {},
  compensation_info: {},
  previous_employment_info: {},
  education_info: {},
  nominee_info: {},
  section_reviews: [],
  role_summary: {
    company_name: "Acme Foods",
    company_logo: LOGO,
    designation: null,
    department: null,
    branch: null,
  },
};

function serve(data: PublicOnboardingCase) {
  vi.mocked(apiClient.get).mockImplementation((path: string) =>
    Promise.resolve(path.endsWith("/documents") ? [] : data),
  );
}

const header = () => within(screen.getByRole("banner"));
const logo = () => screen.getByRole("banner").querySelector(`img[src="${LOGO}"]`);

describe("onboarding page company identity", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.scrollTo = vi.fn();
  });

  it("keeps the company name and logo after a save, whose response leaves them out", async () => {
    serve(baseCase);
    vi.mocked(apiClient.patch).mockResolvedValue({ ...baseCase, role_summary: null });
    render(<OnboardingWizardPage />);
    expect(await screen.findByText("Pre-joining onboarding at Acme Foods")).toBeInTheDocument();
    expect(header().getByText("Acme Foods")).toBeInTheDocument();
    expect(logo()).not.toBeNull();

    await userEvent.click(screen.getByRole("button", { name: "Get started" }));
    await userEvent.click(screen.getByRole("button", { name: "Save & Continue" }));
    await waitFor(() => expect(apiClient.patch).toHaveBeenCalled());
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Saving…" })).not.toBeInTheDocument(),
    );
    expect(header().getByText("Acme Foods")).toBeInTheDocument();
    expect(logo()).not.toBeNull();
  });

  it("shows the name and initials when no logo was uploaded", async () => {
    serve({ ...baseCase, role_summary: { ...baseCase.role_summary!, company_logo: null } });
    render(<OnboardingWizardPage />);
    expect(await screen.findByText("Welcome aboard, Asha")).toBeInTheDocument();
    expect(header().getByText("Acme Foods")).toBeInTheDocument();
    expect(header().getByText("AF")).toBeInTheDocument();
  });

  it("shows the company once the form has been submitted", async () => {
    serve({ ...baseCase, status: "SUBMITTED", writable: false });
    render(<OnboardingWizardPage />);
    expect(await screen.findByText("Thanks, Asha!")).toBeInTheDocument();
    expect(header().getByText("Acme Foods")).toBeInTheDocument();
    expect(logo()).not.toBeNull();
  });

  it("names no company on an invalid link", async () => {
    vi.mocked(apiClient.get).mockRejectedValue(
      new ApiError({ status: 404, code: "NOT_FOUND", message: "x" }),
    );
    render(<OnboardingWizardPage />);
    expect(await screen.findByText("Link not available")).toBeInTheDocument();
    expect(header().getByRole("img", { name: "Krewoxa" })).toBeInTheDocument();
    expect(header().queryByText("Employee onboarding")).not.toBeInTheDocument();
  });
});
