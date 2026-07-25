import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const getSmiles = vi.fn().mockResolvedValue("c1ccccc1");
let providerShouldFail = false;
const changeHandlers = new Set<() => void>();
const changeEvent = {
  add: vi.fn((handler: () => void) => changeHandlers.add(handler)),
  remove: vi.fn((handler: () => void) => changeHandlers.delete(handler)),
};

vi.mock("ketcher-standalone", () => ({
  StandaloneStructServiceProvider: class Provider {
    constructor() {
      if (providerShouldFail) throw new Error("synthetic load failure");
    }
  },
}));
vi.mock("ketcher-react", () => ({
  Editor: ({
    onInit,
  }: {
    onInit: (api: {
      getSmiles: () => Promise<string>;
      changeEvent: typeof changeEvent;
    }) => void;
  }) => {
    onInit({ getSmiles, changeEvent });
    return <div>편집기 테스트 대역</div>;
  },
}));

import { KetcherEditor } from "./KetcherEditor";

beforeEach(() => {
  getSmiles.mockReset();
  getSmiles.mockResolvedValue("c1ccccc1");
  changeHandlers.clear();
  changeEvent.add.mockClear();
  changeEvent.remove.mockClear();
  providerShouldFail = false;
});

describe("local Ketcher adapter", () => {
  it("tracks editor changes and exports SMILES through a guarded callback", async () => {
    const user = userEvent.setup();
    const onSmiles = vi.fn();
    const onPendingChange = vi.fn();
    const onDirtyChange = vi.fn();
    render(
      <KetcherEditor
        onSmiles={onSmiles}
        onPendingChange={onPendingChange}
        onDirtyChange={onDirtyChange}
      />,
    );
    await user.click(
      screen.getByRole("button", { name: "로컬 구조 편집기 열기" }),
    );
    expect(await screen.findByText("편집기 테스트 대역")).toBeInTheDocument();

    changeHandlers.forEach((handler) => handler());
    expect(onDirtyChange).toHaveBeenCalledWith(true);
    await user.click(
      screen.getByRole("button", { name: "편집기의 SMILES 가져오기" }),
    );
    await waitFor(() => expect(onSmiles).toHaveBeenCalledWith("c1ccccc1"));
    expect(onPendingChange.mock.calls).toEqual([[true], [false]]);
    expect(onDirtyChange).toHaveBeenLastCalledWith(false);
  });

  it("keeps save controls locked until a deferred SMILES read settles", async () => {
    let resolveSmiles!: (value: string) => void;
    getSmiles.mockReturnValueOnce(
      new Promise<string>((resolve) => {
        resolveSmiles = resolve;
      }),
    );
    const onSmiles = vi.fn();

    function GuardedEditor() {
      const [pending, setPending] = useState(false);
      return (
        <>
          <button type="button" disabled={pending}>
            저장
          </button>
          <KetcherEditor
            disabled={pending}
            onSmiles={onSmiles}
            onPendingChange={setPending}
          />
        </>
      );
    }

    const user = userEvent.setup();
    const { container } = render(<GuardedEditor />);
    await user.click(
      screen.getByRole("button", { name: "로컬 구조 편집기 열기" }),
    );
    await screen.findByText("편집기 테스트 대역");
    await user.click(
      screen.getByRole("button", { name: "편집기의 SMILES 가져오기" }),
    );
    expect(screen.getByRole("button", { name: "저장" })).toBeDisabled();
    expect(
      screen.getByRole("button", { name: "SMILES 가져오는 중…" }),
    ).toBeDisabled();
    const canvas = container.querySelector<HTMLElement>(".ketcher-canvas");
    expect(canvas).toHaveAttribute("aria-disabled", "true");
    expect(canvas?.inert).toBe(true);

    resolveSmiles("CCO");
    await waitFor(() => expect(onSmiles).toHaveBeenCalledWith("CCO"));
    expect(screen.getByRole("button", { name: "저장" })).toBeEnabled();
    expect(canvas).not.toHaveAttribute("aria-disabled");
    expect(canvas?.inert).toBe(false);
  });

  it("rejects a stale SMILES result when the editor changes during the read", async () => {
    let resolveSmiles!: (value: string) => void;
    getSmiles.mockReturnValueOnce(
      new Promise<string>((resolve) => {
        resolveSmiles = resolve;
      }),
    );
    const onSmiles = vi.fn();
    const onDirtyChange = vi.fn();

    function RevisionGuardedEditor() {
      const [pending, setPending] = useState(false);
      return (
        <KetcherEditor
          disabled={pending}
          onSmiles={onSmiles}
          onPendingChange={setPending}
          onDirtyChange={onDirtyChange}
        />
      );
    }

    const user = userEvent.setup();
    render(<RevisionGuardedEditor />);
    await user.click(
      screen.getByRole("button", { name: "로컬 구조 편집기 열기" }),
    );
    await screen.findByText("편집기 테스트 대역");
    await user.click(
      screen.getByRole("button", { name: "편집기의 SMILES 가져오기" }),
    );
    changeHandlers.forEach((handler) => handler());
    resolveSmiles("stale-smiles");

    expect(
      await screen.findByText(/SMILES를 읽는 동안 구조가 변경되었습니다/),
    ).toBeInTheDocument();
    expect(onSmiles).not.toHaveBeenCalled();
    expect(onDirtyChange).toHaveBeenLastCalledWith(true);
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "편집기의 SMILES 가져오기" }),
      ).toBeEnabled(),
    );
  });

  it("unlocks the fallback controls when getSmiles throws synchronously", async () => {
    getSmiles.mockImplementationOnce(() => {
      throw new Error("synthetic synchronous read failure");
    });

    function GuardedEditor() {
      const [pending, setPending] = useState(false);
      return (
        <KetcherEditor
          disabled={pending}
          onSmiles={vi.fn()}
          onPendingChange={setPending}
        />
      );
    }

    const user = userEvent.setup();
    const { container } = render(<GuardedEditor />);
    await user.click(
      screen.getByRole("button", { name: "로컬 구조 편집기 열기" }),
    );
    await screen.findByText("편집기 테스트 대역");
    await user.click(
      screen.getByRole("button", { name: "편집기의 SMILES 가져오기" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "SMILES를 가져오지 못했습니다",
    );
    expect(
      screen.getByRole("button", { name: "편집기의 SMILES 가져오기" }),
    ).toBeEnabled();
    const canvas = container.querySelector<HTMLElement>(".ketcher-canvas");
    expect(canvas).not.toHaveAttribute("aria-disabled");
    expect(canvas?.inert).toBe(false);
  });

  it("fails safely and directs the user to the SMILES fallback", async () => {
    providerShouldFail = true;
    const user = userEvent.setup();
    render(<KetcherEditor onSmiles={vi.fn()} />);

    await user.click(
      screen.getByRole("button", { name: "로컬 구조 편집기 열기" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "아래 SMILES 직접 입력을 사용하세요",
    );
    expect(
      screen.getByRole("button", { name: "로컬 구조 편집기 열기" }),
    ).toBeEnabled();
  });
});
