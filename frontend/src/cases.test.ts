import { afterEach, describe, expect, it, vi } from "vitest";

import {
  createDocx,
  generateDraft,
  getCase,
  listCases,
  saveCase,
  type InventionInput,
} from "./cases";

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

  it("validates grounded generation and UUID-only artifact responses", async () => {
    const runId = "33333333-3333-4333-8333-333333333333";
    const artifactId = "44444444-4444-4444-8444-444444444444";
    const generation = {
      run_id: runId,
      case_id: summary.case_id,
      snapshot_id: detail.latest_snapshot.snapshot_id,
      case_version: 1,
      provider: "mock",
      status: "validated",
      created_at: "2026-07-13T00:00:00Z",
      updated_at: "2026-07-13T00:00:01Z",
      draft: {
        blocks: [
          { section: "invention_title", content: "OLED 발명" },
          { section: "technical_field", content: "OLED 기술" },
          { section: "background", content: "[입력 필요]" },
          { section: "problem", content: "과제" },
          { section: "solution", content: "해결수단" },
          { section: "effects", content: "[입력 필요]" },
          { section: "examples", content: "[입력 필요]" },
          { section: "claims", content: "해결수단" },
        ],
        claims: [{ number: 1, parent_number: null, text: "해결수단" }],
        review_required: true,
        prior_art_status: "not_searched",
      },
    };
    const artifact = {
      artifact_id: artifactId,
      run_id: runId,
      status: "completed",
      sha256: "a".repeat(64),
      download_path: `/api/v1/artifacts/${artifactId}/docx`,
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: true, json: async () => generation })
      .mockResolvedValueOnce({ ok: true, json: async () => artifact });
    vi.stubGlobal("fetch", fetchMock);

    expect(
      await generateDraft(
        summary.case_id,
        1,
        detail.latest_snapshot.snapshot_id,
      ),
    ).toEqual(generation);
    expect(await createDocx(runId)).toEqual(artifact);
    expect(
      JSON.parse((fetchMock.mock.calls[0]![1] as RequestInit).body as string),
    ).toEqual({
      expected_version: 1,
    });
    expect((fetchMock.mock.calls[1]![1] as RequestInit).body).toBe("{}");
  });

  it("rejects responses that do not belong to the requested case, snapshot, or run", async () => {
    const otherCaseId = "55555555-5555-4555-8555-555555555555";
    const otherSnapshotId = "66666666-6666-4666-8666-666666666666";
    const requestedRunId = "77777777-7777-4777-8777-777777777777";
    const otherRunId = "88888888-8888-4888-8888-888888888888";
    const artifactId = "99999999-9999-4999-8999-999999999999";
    const wrongDetail = {
      ...detail,
      case: { ...summary, case_id: otherCaseId },
    };
    const wrongUpdate = {
      ...detail,
      case: { ...summary, case_id: otherCaseId, version: 2 },
      latest_snapshot: { ...detail.latest_snapshot, case_version: 2 },
    };
    const wrongGeneration = {
      run_id: requestedRunId,
      case_id: summary.case_id,
      snapshot_id: otherSnapshotId,
      case_version: 1,
      provider: "mock",
      status: "validated",
      created_at: "2026-07-13T00:00:00Z",
      updated_at: "2026-07-13T00:00:01Z",
      draft: {
        blocks: [
          { section: "invention_title", content: "OLED 발명" },
          { section: "technical_field", content: "OLED 기술" },
          { section: "background", content: "[입력 필요]" },
          { section: "problem", content: "과제" },
          { section: "solution", content: "해결수단" },
          { section: "effects", content: "[입력 필요]" },
          { section: "examples", content: "[입력 필요]" },
          { section: "claims", content: "해결수단" },
        ],
        claims: [{ number: 1, parent_number: null, text: "해결수단" }],
        review_required: true,
        prior_art_status: "not_searched",
      },
    };
    const wrongArtifact = {
      artifact_id: artifactId,
      run_id: otherRunId,
      status: "completed",
      sha256: "b".repeat(64),
      download_path: `/api/v1/artifacts/${artifactId}/docx`,
    };
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({ ok: true, json: async () => wrongDetail })
        .mockResolvedValueOnce({ ok: true, json: async () => wrongUpdate })
        .mockResolvedValueOnce({ ok: true, json: async () => wrongGeneration })
        .mockResolvedValueOnce({ ok: true, json: async () => wrongArtifact }),
    );

    await expect(getCase(summary.case_id)).rejects.toThrow("invalid_response");
    await expect(
      saveCase(inputs, { caseId: summary.case_id, version: 1 }),
    ).rejects.toThrow("invalid_response");
    await expect(
      generateDraft(summary.case_id, 1, detail.latest_snapshot.snapshot_id),
    ).rejects.toThrow("invalid_response");
    await expect(createDocx(requestedRunId)).rejects.toThrow(
      "invalid_response",
    );
  });
});
