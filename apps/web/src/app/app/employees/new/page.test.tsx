import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn() }));
const push = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api/client", () => ({ apiClient: api }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/components/common/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));
vi.mock("@/lib/auth/use-permissions", () => ({
  usePermissions: () => ({ can: (code: string) => code === "EMPLOYEE.CREATE", branchRestricted: false }),
}));

import NewEmployeePage from "@/app/app/employees/new/page";
import { ApiError } from "@/lib/api/errors";

let check: Record<string, unknown>;
let sequence: () => Promise<unknown>;

/** Fills in the one required field, and the ID when given, then submits. */
async function submit(id?: string) {
  const user = userEvent.setup();
  render(<NewEmployeePage />);
  const box = await screen.findByRole("textbox", { name: "Employee ID" });
  await waitFor(() => expect(api.get).toHaveBeenCalledWith("/employees/id-sequence"));
  await user.type(screen.getByLabelText(/First name/), "Asha");
  if (id !== undefined) {
    await user.clear(box);
    if (id) await user.type(box, id);
  }
  await user.click(screen.getByRole("button", { name: "Add employee" }));
  return { user, box };
}

const sent = () => api.post.mock.calls[0][1] as Record<string, unknown>;

describe("Add employee: employee ID", () => {
  beforeEach(() => {
    push.mockReset();
    Element.prototype.scrollIntoView = vi.fn(); // jsdom has none
    check = { employee_code: "CEO-01", in_use: false, next_code: "SS-0046", next_code_if_continued: "CEO-02" };
    sequence = () => Promise.resolve({ prefix: "SS-", next_number: "0046", next_codes: ["SS-0046"] });
    api.post.mockReset().mockResolvedValue({ id: "e1", employee_code: "SS-0046", version: 1 });
    api.get.mockReset().mockImplementation((path: string) => {
      if (path.startsWith("/employees/id-sequence/check")) return Promise.resolve(check);
      if (path === "/employees/id-sequence") return sequence();
      return Promise.resolve([]);
    });
  });

  it("shows the next ID, and sends none when it is left alone", async () => {
    const { box } = await submit();
    expect(box).toHaveValue("SS-0046");
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/employees/e1"));
    expect(sent()).not.toHaveProperty("employee_code");
  });

  it("numbers automatically when the box is emptied", async () => {
    await submit("");
    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(sent()).not.toHaveProperty("employee_code");
  });

  it("still works when the next ID can't be loaded", async () => {
    sequence = () => Promise.reject(new ApiError({ status: 500, code: "X", message: "x" }));
    await submit();
    expect(screen.getByText(/The next ID could not be loaded/)).toBeInTheDocument();
    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(sent()).not.toHaveProperty("employee_code");
  });

  it("warns about a different ID and by default uses it once", async () => {
    const { user } = await submit("CEO-01");
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("CEO-01 is not the next ID in your sequence");
    expect(screen.getByRole("radio", { name: /this employee only/ })).toBeChecked();
    expect(api.post).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Add employee" }));
    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(sent()).toMatchObject({ employee_code: "CEO-01", continue_from_employee_code: false });
  });

  it("continues from the ID when that is chosen", async () => {
    const { user } = await submit("CEO-01");
    await user.click(await screen.findByRole("radio", { name: /Continue from this ID.*CEO-02/ }));
    await user.click(screen.getByRole("button", { name: "Add employee" }));
    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(sent()).toMatchObject({ employee_code: "CEO-01", continue_from_employee_code: true });
  });

  it("doesn't offer to continue from an ID with no number", async () => {
    check = { ...check, employee_code: "RAVI", next_code_if_continued: null };
    await submit("RAVI");
    expect(await screen.findByRole("dialog")).toHaveTextContent("used for this employee only");
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
  });

  it("goes back without adding anyone", async () => {
    const { user, box } = await submit("CEO-01");
    await user.click(await screen.findByRole("button", { name: "Go back" }));
    expect(api.post).not.toHaveBeenCalled();
    expect(box).toHaveValue("CEO-01");
  });

  it("says when the ID is taken, before or while saving", async () => {
    check = { ...check, in_use: true };
    const { user } = await submit("CEO-01");
    expect(await screen.findByText(/CEO-01 is already used/)).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    check = { ...check, in_use: false };
    api.post.mockRejectedValue(new ApiError({ status: 409, code: "DUPLICATE_EMPLOYEE_CODE", message: "x" }));
    await user.click(screen.getByRole("button", { name: "Add employee" }));
    await screen.findByRole("dialog");
    await user.click(screen.getByRole("button", { name: "Add employee" }));
    expect(await screen.findByText(/CEO-01 is already used/)).toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
  });
});
