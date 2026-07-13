import { render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";

const validRuntime = {
  status: "ready",
  jurisdiction: "KR",
  document_language: "ko",
  ui_language: "ko",
  ai_provider: "mock",
  external_ai_enabled: false,
  outbound_network_enabled: false,
  application_outbound_guard_enabled: true,
  prior_art_status: "not_searched",
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("PatentPilot app shell", () => {
  it("shows the verified mock-only runtime state", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => validRuntime,
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    expect(screen.getByText("전문가 검토가 필요한 초안")).toBeInTheDocument();
    expect(await screen.findByText("안전 설정 확인")).toBeInTheDocument();
    expect(screen.getByText("mock")).toBeInTheDocument();
    expect(screen.getByText("미수행")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/runtime",
      expect.objectContaining({
        cache: "no-store",
        credentials: "same-origin",
      }),
    );
  });

  it("fails closed when runtime verification fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));

    render(<App />);

    const runtime = screen.getByRole("region", { name: "로컬 안전 상태" });
    expect(await within(runtime).findByRole("alert")).toHaveTextContent(
      "안전 상태 확인 실패",
    );
    expect(screen.queryByText("안전 설정 확인")).not.toBeInTheDocument();
  });

  it("rejects a runtime response with an extra field", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ ...validRuntime, unexpected: "unsafe" }),
      }),
    );

    render(<App />);

    const runtime = screen.getByRole("region", { name: "로컬 안전 상태" });
    expect(await within(runtime).findByRole("alert")).toHaveTextContent(
      "안전 상태 확인 실패",
    );
  });
});
