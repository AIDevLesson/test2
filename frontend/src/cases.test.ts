import { afterEach, describe, expect, it, vi } from "vitest";

import { getCase, listCases, saveCase, type InventionInput } from "./cases";

const inputs: InventionInput = {
  invention_title: "OLED 발명",
  invention_type: "new_compound",
  technical_field: null,
  invention_idea: null,
  problem: null,
  solution: null,
  inventive_features: [],
  structure: { smiles: "CC" },
  background: null,
  synthesis_route: null,
  expected_effects: null,
  performance_data: [],
};

const summary = {
  case_id: "11111111-1111-4111-8111-111111111111",
  version: 1,
  status: "draft",
  invention_title: "OLED 발명",
  jurisdiction: "KR",
  document_language: "ko",
  strategy: "registrability_first",
  created_at: "2026-07-13T00:00:00Z",
  updated_at: "2026-07-13T00:00:00Z",
};

const detail = {
  case: summary,
  latest_snapshot: {
    snapshot_id: "22222222-2222-4222-8222-222222222222",
    case_version: 1,
    inputs,
    created_at: "2026-07-13T00:00:00Z",
  },
  readiness: { can_generate: false, findings: [] },
};

afterEach(() => vi.unstubAllGlobals());

describe("local case API", () => {
  it("uses the same structure schema for create and update without browser persistence", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: true, json: async () => detail })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          ...detail,
          case: { ...summary, version: 2 },
          latest_snapshot: { ...detail.latest_snapshot, case_version: 2 },
        }),
      });
    vi.stubGlobal("fetch", fetchMock);

    await saveCase(inputs);
    await saveCase(inputs, { caseId: summary.case_id, version: 1 });

    const createInit = fetchMock.mock.calls[0]![1] as RequestInit;
    const updateInit = fetchMock.mock.calls[1]![1] as RequestInit;
    expect(JSON.parse(createInit.body as string)).toEqual({ inputs });
    expect(JSON.parse(updateInit.body as string)).toEqual({
      expected_version: 1,
      inputs,
    });
    expect(fetchMock.mock.calls[1]![0]).toBe(
      `/api/v1/cases/${summary.case_id}`,
    );
  });

  it("lists and resumes local cases", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({
            items: [summary],
            offset: 0,
            limit: 20,
            total: 1,
          }),
        })
        .mockResolvedValueOnce({ ok: true, json: async () => detail }),
    );
    expect(await listCases()).toEqual([
      expect.objectContaining({ case_id: summary.case_id }),
    ]);
    expect(
      (await getCase(summary.case_id)).latest_snapshot.inputs.structure,
    ).toEqual({ smiles: "CC" });
  });

  it("rejects extra response fields and reports stale updates", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ ...detail, secret: true }),
        })
        .mockResolvedValueOnce({ ok: false, status: 409 }),
    );
    await expect(getCase(summary.case_id)).rejects.toThrow("invalid_response");
    await expect(
      saveCase(inputs, { caseId: summary.case_id, version: 1 }),
    ).rejects.toThrow("conflict");
  });
});
