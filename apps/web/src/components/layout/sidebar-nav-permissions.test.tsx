import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

let mockPermissions: string[] = [];

vi.mock("next/navigation", () => ({ usePathname: () => "/app/dashboard" }));
vi.mock("@/lib/auth/auth-context", () => ({
  useAuth: () => ({ user: { employee_id: "emp-1", permissions: mockPermissions } }),
}));
vi.mock("@/lib/auth/use-employee-mode", () => ({ useEmployeeMode: () => false }));

import { SidebarNav } from "@/components/layout/sidebar-nav";

describe("the Automation link", () => {
  beforeEach(() => {
    mockPermissions = [];
  });

  it("is hidden from a user without AUTOMATION.VIEW", () => {
    mockPermissions = ["EMPLOYEE.VIEW"];
    render(<SidebarNav />);
    expect(screen.queryByRole("link", { name: "Automation" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Settings" })).toBeInTheDocument(); // others unaffected
  });

  it("is shown to a user who holds AUTOMATION.VIEW", () => {
    mockPermissions = ["AUTOMATION.VIEW"];
    render(<SidebarNav />);
    expect(screen.getByRole("link", { name: "Automation" })).toHaveAttribute("href", "/app/automation");
  });

  it("stays hidden for AUTOMATION.MANAGE alone, since every read needs VIEW", () => {
    mockPermissions = ["AUTOMATION.MANAGE"];
    render(<SidebarNav />);
    expect(screen.queryByRole("link", { name: "Automation" })).not.toBeInTheDocument();
  });
});
