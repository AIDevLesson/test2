import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

const getSmiles = vi.fn().mockResolvedValue("c1ccccc1");
vi.mock("ketcher-standalone", () => ({
  StandaloneStructServiceProvider: class Provider {},
}));
vi.mock("ketcher-react", () => ({
  Editor: ({
    onInit,
  }: {
    onInit: (api: { getSmiles: () => Promise<string> }) => void;
  }) => {
    onInit({ getSmiles });
    return <div>편집기 테스트 대역</div>;
  },
}));

import { KetcherEditor } from "./KetcherEditor";

describe("local Ketcher adapter", () => {
  it("loads on demand and exports SMILES through the shared callback", async () => {
    const user = userEvent.setup();
    const onSmiles = vi.fn();
    render(<KetcherEditor onSmiles={onSmiles} />);
    await user.click(
      screen.getByRole("button", { name: "로컬 구조 편집기 열기" }),
    );
    expect(await screen.findByText("편집기 테스트 대역")).toBeInTheDocument();
    await user.click(
      screen.getByRole("button", { name: "편집기의 SMILES 가져오기" }),
    );
    expect(onSmiles).toHaveBeenCalledWith("c1ccccc1");
  });
});
