import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/auth/auth-context", () => ({
  useAuth: () => ({ user: { company_timezone: "Asia/Kolkata" } }),
}));
vi.mock("@/lib/attendance/format", () => ({
  businessToday: () => "2026-12-09",
}));

import { DateInput } from "@/components/ui/date-input";

// Radix Popper measures its content with ResizeObserver, which jsdom lacks.
const RealResizeObserver = globalThis.ResizeObserver;
beforeAll(() => {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});
afterAll(() => {
  globalThis.ResizeObserver = RealResizeObserver;
});

function Harness({
  initial = "",
  onValue,
  min,
  max,
  required,
}: {
  initial?: string;
  onValue?: (value: string) => void;
  min?: string;
  max?: string;
  required?: boolean;
}) {
  const [value, setValue] = useState(initial);
  return (
    <>
      <label htmlFor="d">Start date</label>
      <DateInput
        id="d"
        value={value}
        min={min}
        max={max}
        required={required}
        onChange={(e) => {
          setValue(e.target.value);
          onValue?.(e.target.value);
        }}
      />
      <output data-testid="iso">{value}</output>
    </>
  );
}

describe("DateInput", () => {
  it("shows the ISO value in the company format", () => {
    render(<Harness initial="2027-02-01" />);
    expect(screen.getByLabelText("Start date")).toHaveValue("01/02/2027");
  });

  it("accepts a typed company-format date and emits ISO", async () => {
    const user = userEvent.setup();
    const onValue = vi.fn();
    render(<Harness onValue={onValue} />);
    await user.type(screen.getByLabelText("Start date"), "15/08/2027");
    expect(screen.getByTestId("iso")).toHaveTextContent("2027-08-15");
    // Only the complete date was emitted, never a partial year.
    expect(onValue).toHaveBeenCalledTimes(1);
    expect(onValue).toHaveBeenCalledWith("2027-08-15");
  });

  it("accepts typed ISO, as the native input did", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.type(screen.getByLabelText("Start date"), "2027-02-01");
    expect(screen.getByTestId("iso")).toHaveTextContent("2027-02-01");
  });

  it("accepts a change event carrying ISO", () => {
    render(<Harness />);
    fireEvent.change(screen.getByLabelText("Start date"), { target: { value: "2027-01-15" } });
    expect(screen.getByTestId("iso")).toHaveTextContent("2027-01-15");
  });

  it("puts a half-typed date back on blur", async () => {
    const user = userEvent.setup();
    render(<Harness initial="2027-02-01" />);
    const input = screen.getByLabelText("Start date");
    await user.clear(input);
    expect(screen.getByTestId("iso")).toHaveTextContent("");
    await user.type(input, "01/02/20");
    await user.tab();
    expect(input).toHaveValue("");
  });

  it("opens a calendar on today's month and picks a day", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: /open calendar/i }));
    expect(screen.getByRole("grid", { name: "December 2026" })).toBeInTheDocument();
    await user.click(screen.getByRole("gridcell", { name: "18/12/2026" }));
    expect(screen.getByTestId("iso")).toHaveTextContent("2026-12-18");
    expect(screen.queryByRole("grid")).not.toBeInTheDocument();
  });

  it("jumps by month and year with the selects", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: /open calendar/i }));
    await user.selectOptions(screen.getByLabelText("Year"), "1990");
    await user.selectOptions(screen.getByLabelText("Month"), "5");
    expect(screen.getByRole("grid", { name: "June 1990" })).toBeInTheDocument();
    await user.click(screen.getByRole("gridcell", { name: "09/06/1990" }));
    expect(screen.getByTestId("iso")).toHaveTextContent("1990-06-09");
  });

  it("supports the keyboard", async () => {
    const user = userEvent.setup();
    render(<Harness initial="2027-02-01" />);
    await user.click(screen.getByRole("button", { name: /open calendar/i }));
    await act(async () => {});
    expect(screen.getByRole("gridcell", { name: "01/02/2027" })).toHaveFocus();
    await user.keyboard("{ArrowRight}{ArrowDown}");
    expect(screen.getByRole("gridcell", { name: "09/02/2027" })).toHaveFocus();
    await user.keyboard("{PageDown}");
    expect(screen.getByRole("grid", { name: "March 2027" })).toBeInTheDocument();
    await user.keyboard("{Enter}");
    expect(screen.getByTestId("iso")).toHaveTextContent("2027-03-09");
  });

  it("disables days outside min and max", async () => {
    const user = userEvent.setup();
    render(<Harness min="2026-12-05" max="2026-12-20" />);
    await user.click(screen.getByRole("button", { name: /open calendar/i }));
    expect(screen.getByRole("gridcell", { name: "04/12/2026" })).toBeDisabled();
    expect(screen.getByRole("gridcell", { name: "21/12/2026" })).toBeDisabled();
    expect(screen.getByRole("gridcell", { name: "10/12/2026" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Previous month" })).toBeDisabled();
  });

  it("offers Today and Clear", async () => {
    const user = userEvent.setup();
    render(<Harness initial="2027-02-01" />);
    await user.click(screen.getByRole("button", { name: /open calendar/i }));
    await user.click(screen.getByRole("button", { name: "Today" }));
    expect(screen.getByTestId("iso")).toHaveTextContent("2026-12-09");
    await user.click(screen.getByRole("button", { name: "Clear date" }));
    expect(screen.getByTestId("iso")).toHaveTextContent("");
  });

  it("hides Clear for required fields", () => {
    render(<Harness initial="2027-02-01" required />);
    expect(screen.queryByRole("button", { name: "Clear date" })).not.toBeInTheDocument();
  });
});
