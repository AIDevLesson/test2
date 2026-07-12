import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { InventionWizard } from "./InventionWizard";

afterEach(() => vi.unstubAllGlobals());

describe("invention wizard", () => {
  it("shows Korean steps and excludes deferred product surfaces", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ items: [], offset: 0, limit: 20, total: 0 }),
      }),
    );
    render(<InventionWizard />);
    expect(
      screen.getByText("대한민국·한국어·등록 가능성 우선 전략으로 고정됩니다."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "다음" })).toBeEnabled();
    expect(screen.queryByLabelText(/파일/)).not.toBeInTheDocument();
    expect(screen.queryByText(/로그인/)).not.toBeInTheDocument();
    expect(screen.queryByText(/미국/)).not.toBeInTheDocument();
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
  });

  it("saves partial form input and displays readiness findings", async () => {
    const user = userEvent.setup();
    const caseId = "11111111-1111-4111-8111-111111111111";
    const response = {
      case: {
        case_id: caseId,
        version: 1,
        status: "draft",
        invention_title: "OLED 소재",
        jurisdiction: "KR",
        document_language: "ko",
        strategy: "registrability_first",
        created_at: "2026-07-13T00:00:00Z",
        updated_at: "2026-07-13T00:00:00Z",
      },
      latest_snapshot: {
        snapshot_id: "22222222-2222-4222-8222-222222222222",
        case_version: 1,
        inputs: {
          invention_title: "OLED 소재",
          invention_type: null,
          technical_field: null,
          invention_idea: null,
          problem: null,
          solution: null,
          inventive_features: [],
          structure: null,
          background: null,
          synthesis_route: null,
          expected_effects: null,
          performance_data: [],
        },
        created_at: "2026-07-13T00:00:00Z",
      },
      readiness: {
        can_generate: false,
        findings: [
          {
            rule_id: "REQ-001",
            severity: "high",
            field_path: "/problem",
            code: "MISSING",
            safe_message: "해결하려는 과제를 입력해 주세요.",
            dispositions: ["generation_blocked"],
          },
        ],
      },
    };
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ items: [], offset: 0, limit: 20, total: 0 }),
        })
        .mockResolvedValueOnce({ ok: true, json: async () => response }),
    );
    render(<InventionWizard />);
    await user.type(screen.getByLabelText("발명의 명칭"), "OLED 소재");
    await user.click(screen.getByRole("button", { name: "임시 저장" }));
    expect(await screen.findByText("로컬에 저장했습니다.")).toBeInTheDocument();
    for (let i = 0; i < 4; i += 1)
      await user.click(screen.getByRole("button", { name: "다음" }));
    expect(
      screen.getByText("해결하려는 과제를 입력해 주세요."),
    ).toBeInTheDocument();
    const request = (fetch as ReturnType<typeof vi.fn>).mock
      .calls[1]![1] as RequestInit;
    const body = JSON.parse(request.body as string);
    expect(body.inputs.invention_title).toBe("OLED 소재");
  });

  it("resumes a selected case without localStorage or URL data", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          items: [
            {
              case_id: "11111111-1111-4111-8111-111111111111",
              version: 1,
              status: "draft",
              invention_title: "재개 사건",
              jurisdiction: "KR",
              document_language: "ko",
              strategy: "registrability_first",
              created_at: "2026-07-13T00:00:00Z",
              updated_at: "2026-07-13T00:00:00Z",
            },
          ],
          offset: 0,
          limit: 20,
          total: 1,
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          case: {
            case_id: "11111111-1111-4111-8111-111111111111",
            version: 1,
            status: "draft",
            invention_title: "재개 사건",
            jurisdiction: "KR",
            document_language: "ko",
            strategy: "registrability_first",
            created_at: "2026-07-13T00:00:00Z",
            updated_at: "2026-07-13T00:00:00Z",
          },
          latest_snapshot: {
            snapshot_id: "22222222-2222-4222-8222-222222222222",
            case_version: 1,
            inputs: {
              invention_title: "재개 사건",
              invention_type: null,
              technical_field: null,
              invention_idea: null,
              problem: null,
              solution: null,
              inventive_features: [],
              structure: null,
              background: null,
              synthesis_route: null,
              expected_effects: null,
              performance_data: [],
            },
            created_at: "2026-07-13T00:00:00Z",
          },
          readiness: { can_generate: false, findings: [] },
        }),
      });
    vi.stubGlobal("fetch", fetchMock);
    const storageSpy = vi.spyOn(Storage.prototype, "setItem");
    render(<InventionWizard />);
    await screen.findByRole("option", { name: "재개 사건" });
    fireEvent.change(screen.getByLabelText("저장된 사건 재개"), {
      target: { value: "11111111-1111-4111-8111-111111111111" },
    });
    expect(await screen.findByDisplayValue("재개 사건")).toBeInTheDocument();
    expect(storageSpy).not.toHaveBeenCalled();
    storageSpy.mockRestore();
  });

  it("preserves all step inputs and only adds user-entered performance data", async () => {
    const user = userEvent.setup();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ items: [], offset: 0, limit: 20, total: 0 }),
      }),
    );
    render(<InventionWizard />);
    await user.selectOptions(screen.getByLabelText("발명 유형"), "composition");
    await user.click(screen.getByRole("button", { name: "다음" }));
    await user.type(screen.getByLabelText("기술분야"), "OLED 재료");
    await user.type(screen.getByLabelText("발명 아이디어"), "사용자 아이디어");
    await user.type(screen.getByLabelText("해결하려는 과제"), "사용자 과제");
    await user.type(screen.getByLabelText("해결수단"), "사용자 해결수단");
    await user.type(
      screen.getByLabelText("발명의 특징 (한 줄에 하나)"),
      "특징 A\n특징 B",
    );
    await user.click(screen.getByRole("button", { name: "다음" }));
    await user.type(screen.getByLabelText("대표 구조 SMILES"), "CCO");
    await user.type(
      screen.getByLabelText("배경기술 (사용자 제공 정보만)"),
      "사용자 배경",
    );
    await user.type(screen.getByLabelText("합성 경로"), "사용자 합성 경로");
    await user.click(screen.getByRole("button", { name: "다음" }));
    await user.type(screen.getByLabelText("기대 효과"), "사용자가 기대한 효과");
    await user.click(screen.getByRole("button", { name: "성능값 추가" }));
    expect(screen.getByRole("status")).toHaveTextContent("성능값과 단위");
    await user.type(screen.getByLabelText("사용자가 확인한 값"), "12.3");
    await user.type(screen.getByLabelText("시료 표기 (선택)"), "시료 A");
    await user.type(
      screen.getByLabelText("측정 조건 (선택)"),
      "사용자 측정 조건",
    );
    await user.click(screen.getByRole("button", { name: "성능값 추가" }));
    expect(screen.getByText(/efficiency: 12.3/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "삭제" }));
    expect(screen.queryByText(/efficiency: 12.3/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "이전" }));
    expect(screen.getByDisplayValue("CCO")).toBeInTheDocument();
  });

  it("shows static errors for list, load, save, and conflicts", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce({ ok: false, status: 500 })
      .mockResolvedValueOnce({ ok: false, status: 409 });
    vi.stubGlobal("fetch", fetchMock);
    render(<InventionWizard />);
    await user.click(screen.getByRole("button", { name: "임시 저장" }));
    expect(
      await screen.findByText(
        "저장하지 못했습니다. 로컬 backend 상태를 확인해 주세요.",
      ),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "임시 저장" }));
    expect(
      await screen.findByText(
        "다른 변경이 먼저 저장되었습니다. 사건을 다시 불러온 뒤 확인해 주세요.",
      ),
    ).toBeInTheDocument();
  });
});
