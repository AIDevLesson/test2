import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchRuntimeState, isRuntimeState } from "./runtime";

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

describe("runtime response validation", () => {
  it("accepts only the exact safe runtime response", () => {
    expect(isRuntimeState(validRuntime)).toBe(true);
  });

  it.each([null, [], "ready", { ...validRuntime, extra: true }])(
    "rejects a non-contract response %#",
    (value) => {
      expect(isRuntimeState(value)).toBe(false);
    },
  );

  it.each(Object.keys(validRuntime))("rejects a mismatch in %s", (key) => {
    expect(isRuntimeState({ ...validRuntime, [key]: "unsafe" })).toBe(false);
  });
});

describe("runtime request", () => {
  it("uses the relative endpoint and forwards an abort signal", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => validRuntime,
    });
    vi.stubGlobal("fetch", fetchMock);
    const signal = new AbortController().signal;

    await expect(fetchRuntimeState(signal)).resolves.toEqual(validRuntime);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/runtime",
      expect.objectContaining({ signal }),
    );
  });

  it("rejects a non-success response before parsing a payload", async () => {
    const json = vi.fn();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, json }));

    await expect(fetchRuntimeState()).rejects.toThrow(
      "Runtime status request failed.",
    );
    expect(json).not.toHaveBeenCalled();
  });

  it("rejects a successful response whose payload is unsafe", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ ...validRuntime, ai_provider: "external" }),
      }),
    );

    await expect(fetchRuntimeState()).rejects.toThrow(
      "Runtime status response is invalid.",
    );
  });
});
