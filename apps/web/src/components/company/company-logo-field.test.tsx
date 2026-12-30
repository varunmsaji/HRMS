import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CompanyLogoField } from "@/components/company/company-logo-field";
import { dataUriBytes, fitWithin, LOGO_MAX_BYTES } from "@/lib/company/logo-image";

const uriOf = (bytes: number) => `data:image/png;base64,${"A".repeat(Math.ceil(bytes / 3) * 4)}`;

/** jsdom has neither image decoding nor a canvas. */
function fakeCanvas(uriForWidth: (width: number) => string) {
  vi.stubGlobal(
    "createImageBitmap",
    vi.fn().mockResolvedValue({ width: 1200, height: 400, close: vi.fn() }),
  );
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
    drawImage: vi.fn(),
  } as never);
  vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockImplementation(function (
    this: HTMLCanvasElement,
  ) {
    return uriForWidth(this.width);
  });
}

const png = () => new File(["x"], "logo.png", { type: "image/png" });

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("CompanyLogoField", () => {
  it("scales a detailed logo down until it fits the limit", async () => {
    fakeCanvas((width) => uriOf(width === 480 ? LOGO_MAX_BYTES + 3 : 300));
    const onChange = vi.fn();
    render(<CompanyLogoField value="" onChange={onChange} />);
    await userEvent.upload(screen.getByLabelText("Company logo file"), png());
    expect(onChange).toHaveBeenCalledExactlyOnceWith(uriOf(300));
  });

  it("explains a file that is not a readable image and keeps the current logo", async () => {
    vi.stubGlobal("createImageBitmap", vi.fn().mockRejectedValue(new Error("decode")));
    const onChange = vi.fn();
    render(<CompanyLogoField value={uriOf(30)} onChange={onChange} />);
    await userEvent.upload(screen.getByLabelText("Company logo file"), png());
    expect(await screen.findByRole("alert")).toHaveTextContent("could not be read");
    expect(onChange).not.toHaveBeenCalled();
  });

  it("removes the logo, and says why an old web address is not shown", async () => {
    const onChange = vi.fn();
    render(<CompanyLogoField value="https://x.example/l.png" onChange={onChange} />);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByText(/saved logo is a web address/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(onChange).toHaveBeenCalledWith("");
  });
});

it("keeps the shape, never enlarges, and counts decoded bytes", () => {
  expect(fitWithin(1200, 400, 480, 160)).toEqual({ width: 480, height: 160 });
  expect(fitWithin(500, 500, 480, 160)).toEqual({ width: 160, height: 160 });
  expect(fitWithin(40, 20, 480, 160)).toEqual({ width: 40, height: 20 });
  expect(dataUriBytes("data:image/png;base64,QUI=")).toBe(2);
});
