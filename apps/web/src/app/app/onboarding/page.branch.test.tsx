import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a>,
}));
vi.mock("@/components/common/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));
vi.mock("@/lib/api/client", () => ({
  apiClient: { get: vi.fn(), getList: vi.fn(), post: vi.fn() },
}));
vi.mock("@/lib/auth/auth-context", () => ({
  useAuth: () => ({
    user: { id: "u1", permissions: ["ONBOARDING.CREATE", "ONBOARDING.VIEW"], branch_restricted: true },
  }),
}));

import OnboardingPage from "@/app/app/onboarding/page";
import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";

const KOCHI = { id: "b1", name: "Kochi", is_active: true };
const PUNE = { id: "b2", name: "Pune", is_active: true };
let branches: unknown;

beforeEach(() => {
  branches = [KOCHI, PUNE];
  vi.mocked(apiClient.getList).mockResolvedValue({ data: [], pagination: null } as never);
  vi.mocked(apiClient.get).mockImplementation((async (path: string) => {
    if (path !== "/branches") return [];
    if (branches instanceof Error) throw branches;
    return branches;
  }) as never);
});
afterEach(() => vi.resetAllMocks());

async function openForm() {
  render(<OnboardingPage />);
  fireEvent.click((await screen.findAllByRole("button", { name: /start onboarding/i }))[0]);
  fireEvent.change(await screen.findByLabelText(/first name/i), { target: { value: "Asha" } });
  fireEvent.change(screen.getByLabelText(/personal email/i), { target: { value: "asha@personal.example" } });
  fireEvent.change(screen.getByLabelText(/proposed joining date/i), { target: { value: "2027-01-15" } });
}
const submit = () => fireEvent.click(screen.getByRole("button", { name: "Start onboarding" }));

describe("starting onboarding as someone limited to their branches", () => {
  it("asks for a branch before sending anything", async () => {
    await openForm();
    submit();
    expect(await screen.findByText("Choose one of the branches assigned to you.")).toBeInTheDocument();
    expect(apiClient.post).not.toHaveBeenCalled();
  });

  it("fills in the branch when there is only one", async () => {
    branches = [KOCHI];
    vi.mocked(apiClient.post).mockResolvedValue({ id: "case-1", candidate_first_name: "Asha" });
    await openForm();
    submit();
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/onboarding/case-1?compose=1"));
    expect(vi.mocked(apiClient.post).mock.calls[0][1]).toMatchObject({ branch_id: "b1" });
  });

  it("keeps the form and what was typed when the server refuses the branch", async () => {
    vi.mocked(apiClient.post).mockRejectedValue(
      new ApiError({ status: 403, code: "BRANCH_NOT_ASSIGNED", message: "Choose one of your branches" }),
    );
    await openForm();
    fireEvent.change(screen.getByLabelText(/^branch/i), { target: { value: "b2" } });
    submit();
    expect(await screen.findByText("Choose one of your branches")).toBeInTheDocument();
    expect(screen.getByLabelText(/first name/i)).toHaveValue("Asha");
  });

  it("says when the branch list could not be loaded instead of showing an empty one", async () => {
    branches = new ApiError({ status: 403, code: "PERMISSION_DENIED", message: "no" });
    await openForm();
    expect(screen.getByText(/Could not load: branches/)).toBeInTheDocument();
  });
});
