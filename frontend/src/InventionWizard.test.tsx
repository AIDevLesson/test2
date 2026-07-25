import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

const wizardGetSmiles = vi.fn<() => Promise<string>>();
const wizardChangeEvent = {
  add: vi.fn(),
  remove: vi.fn(),
};

vi.mock("ketcher-standalone", () => ({
  StandaloneStructServiceProvider: class Provider {},
}));
vi.mock("ketcher-react", () => ({
  Editor: ({
    onInit,
  }: {
    onInit: (api: {
      getSmiles: () => Promise<string>;
      changeEvent: typeof wizardChangeEvent;
    }) => void;
  }) => {
    onInit({ getSmiles: wizardGetSmiles, changeEvent: wizardChangeEvent });
    return <div>구조 편집기 테스트 대역</div>;
  },
}));

import type { InventionInput } from "./cases";
import { FIELD_META } from "./inventionForm";
import { InventionWizard } from "./InventionWizard";

const CASE_ID = "11111111-1111-4111-8111-111111111111";
const SNAPSHOT_ID = "22222222-2222-4222-8222-222222222222";
const RUN_ID = "33333333-3333-4333-8333-333333333333";
const ARTIFACT_ID = "44444444-4444-4444-8444-444444444444";

const emptyInputs: InventionInput = {
  invention_title: null,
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
};

function response(json: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => json,
  };
}

function summary(title: string | null = "합성 OLED 발명", status = "draft") {
  return {
    case_id: CASE_ID,
    version: 1,
    status,
    invention_title: title,
    jurisdiction: "KR",
    document_language: "ko",
    strategy: "registrability_first",
    created_at: "2026-07-14T00:00:00Z",
    updated_at: "2026-07-14T00:00:00Z",
  };
}

function detail(
  inputs: InventionInput,
  options: {
    canGenerate?: boolean;
    findings?: unknown[];
    title?: string | null;
  } = {},
) {
  return {
    case: summary(
      options.title ?? inputs.invention_title,
      options.canGenerate ? "ready" : "draft",
    ),
    latest_snapshot: {
      snapshot_id: SNAPSHOT_ID,
      case_version: 1,
      inputs,
      created_at: "2026-07-14T00:00:00Z",
    },
    readiness: {
      can_generate: options.canGenerate ?? false,
      findings: options.findings ?? [],
    },
  };
}

function caseList(items: unknown[] = []) {
  return { items, offset: 0, limit: 20, total: items.length };
}

afterEach(() => {
  vi.unstubAllGlobals();
  wizardGetSmiles.mockReset();
  wizardChangeEvent.add.mockReset();
  wizardChangeEvent.remove.mockReset();
});

describe("invention wizard", () => {
  it("shows permanent Korean guidance, requirement meaning, and accessible steps", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(caseList())));
    const user = userEvent.setup();
    render(<InventionWizard />);

    expect(
      screen.getByText(/대한민국·한국어·등록 가능성 우선 전략으로 고정됩니다/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        (_text, element) =>
          element?.classList.contains("wizard-lead") === true &&
          element.textContent?.includes("초안 생성 필수는 생성 전에 필요") ===
            true,
      ),
    ).toBeInTheDocument();
    const title = screen.getByLabelText("발명의 명칭");
    expect(title).toHaveValue("");
    expect(title).toHaveAttribute(
      "aria-describedby",
      "invention-title-description invention-title-requirement invention-title-example",
    );
    expect(screen.getByText(/작업 중 사용할 임시 제목/)).toBeInTheDocument();
    expect(screen.getByText(/헤테로고리 호스트 재료/)).toBeInTheDocument();

    const currentStep = screen.getByRole("button", { name: /발명 개요/ });
    expect(currentStep).toHaveAttribute("aria-current", "step");
    await user.click(screen.getByRole("button", { name: "다음" }));
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "핵심 발명" })).toHaveFocus(),
    );
    expect(screen.getByRole("button", { name: /핵심 발명/ })).toHaveAttribute(
      "aria-current",
      "step",
    );
    expect(screen.queryByLabelText(/파일/)).not.toBeInTheDocument();
    expect(screen.queryByText(/로그인/)).not.toBeInTheDocument();
    expect(screen.queryByText(/미국 관할/)).not.toBeInTheDocument();
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
  });

  it("activates stepper buttons with Enter and Space", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(caseList())));
    const user = userEvent.setup();
    render(<InventionWizard />);

    const coreStep = screen.getByRole("button", { name: /핵심 발명/ });
    coreStep.focus();
    await user.keyboard("{Enter}");
    expect(
      screen.getByRole("heading", { name: "핵심 발명" }),
    ).toBeInTheDocument();

    const structureStep = screen.getByRole("button", { name: /구조·근거/ });
    structureStep.focus();
    await user.keyboard(" ");
    expect(
      screen.getByRole("heading", { name: "구조·근거" }),
    ).toBeInTheDocument();
  });

  it("matches the conditional SMILES requirement to the selected invention type", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(caseList())));
    const user = userEvent.setup();
    render(<InventionWizard />);

    await user.selectOptions(
      screen.getByLabelText("발명 유형"),
      "new_compound",
    );
    expect(
      screen.getByText(/검증된 대표 SMILES가 초안 생성에 필요합니다/),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /구조·근거/ }));
    expect(
      screen.getByText(/독립항 근거 골격의 구조 한정으로 포함됩니다/),
    ).toBeInTheDocument();
    const smiles = screen.getByLabelText("대표 구조 SMILES");
    expect(
      within(smiles.closest(".field-group") as HTMLElement).getByText(
        "해당 유형에서 초안 생성 필수",
      ),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /발명 개요/ }));
    await user.selectOptions(screen.getByLabelText("발명 유형"), "composition");
    await user.click(screen.getByRole("button", { name: /구조·근거/ }));
    expect(
      within(
        screen
          .getByLabelText("대표 구조 SMILES")
          .closest(".field-group") as HTMLElement,
      ).getByText("선택 입력"),
    ).toBeInTheDocument();
    expect(
      screen.getAllByText(
        /명세서의 제공 구조로만 표시되고 청구항 근거 골격에서는 제외됩니다/,
      ),
    ).toHaveLength(2);
  });

  it("connects every guided input to visible requirements, help, and examples", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(caseList())));
    const user = userEvent.setup();
    render(<InventionWizard />);

    const fieldsByStep = [
      ["invention_title", "invention_type"],
      [
        "technical_field",
        "invention_idea",
        "problem",
        "solution",
        "inventive_features",
      ],
      ["representative_smiles", "background", "synthesis_route"],
      ["expected_effects"],
    ] as const;
    const stepNames = ["발명 개요", "핵심 발명", "구조·근거", "효과·성능"];

    for (const [index, keys] of fieldsByStep.entries()) {
      if (index > 0) {
        await user.click(
          screen.getByRole("button", { name: new RegExp(stepNames[index]!) }),
        );
      }
      for (const key of keys) {
        const meta = FIELD_META[key];
        const control = screen.getByLabelText(meta.label);
        const describedBy = control
          .getAttribute("aria-describedby")
          ?.split(" ");
        expect(describedBy).toEqual(
          expect.arrayContaining([
            `${meta.id}-description`,
            `${meta.id}-requirement`,
            `${meta.id}-example`,
          ]),
        );
        for (const id of describedBy ?? []) {
          expect(document.getElementById(id), id).toBeInTheDocument();
        }
        expect(control).toHaveValue("");
      }
      if (index === 2) {
        expect(
          screen.getByText(/실제로 수행했거나 기록으로 확인한 절차만/),
        ).toBeInTheDocument();
        expect(
          screen.getByText(/계획·추정 경로는 현재 입력하지 마세요/),
        ).toBeInTheDocument();
      }
    }
  });

  it("saves a partial case and maps a generic backend blocker to its field", async () => {
    const user = userEvent.setup();
    const findings = [
      {
        rule_id: "VAL-INPUT-001",
        severity: "high",
        field_path: "/inputs/problem",
        code: "REQUIRED_INPUT_MISSING",
        safe_message: "초안 생성에 필요한 입력이 누락되었습니다.",
        dispositions: ["generation_blocked"],
      },
    ];
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(response(caseList()))
      .mockResolvedValueOnce(
        response(
          detail(
            { ...emptyInputs, invention_title: "OLED 소재" },
            { findings },
          ),
          201,
        ),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<InventionWizard />);

    await user.type(screen.getByLabelText("발명의 명칭"), "OLED 소재");
    await user.click(screen.getByRole("button", { name: "현재 입력 저장" }));
    expect(
      await screen.findByText("현재 입력을 로컬에 저장했습니다."),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /검토·생성/ }));
    const correction = screen.getByRole("button", {
      name: "해결하려는 기술적 과제 입력하러 가기",
    });
    expect(correction).toBeInTheDocument();
    await user.click(correction);
    await waitFor(() =>
      expect(screen.getByLabelText("해결하려는 기술적 과제")).toHaveFocus(),
    );

    const request = fetchMock.mock.calls[1]![1] as RequestInit;
    const body = JSON.parse(request.body as string);
    expect(body.inputs.invention_title).toBe("OLED 소재");
  });

  it("preserves feature spaces while typing and trims only at the save boundary", async () => {
    const user = userEvent.setup();
    let savedBody: { inputs: InventionInput } | undefined;
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(response(caseList()))
      .mockImplementationOnce(async (_url, init?: RequestInit) => {
        savedBody = JSON.parse(String(init?.body)) as {
          inputs: InventionInput;
        };
        return response(detail(savedBody.inputs), 201);
      });
    vi.stubGlobal("fetch", fetchMock);
    render(<InventionWizard />);

    await user.click(screen.getByRole("button", { name: /핵심 발명/ }));
    const features = screen.getByLabelText("핵심 발명 특징");
    await user.type(features, "특징 A{enter}특징 B");
    expect(features).toHaveValue("특징 A\n특징 B");
    await user.click(screen.getByRole("button", { name: "현재 입력 저장" }));
    await screen.findByText("현재 입력을 로컬에 저장했습니다.");
    expect(savedBody?.inputs.inventive_features).toEqual(["특징 A", "특징 B"]);
  });

  it("requires explicit confirmation before a dirty form is replaced", async () => {
    const user = userEvent.setup();
    const loadedInputs = { ...emptyInputs, invention_title: "재개 사건" };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(response(caseList([summary("재개 사건")])))
      .mockResolvedValueOnce(response(detail(loadedInputs)));
    vi.stubGlobal("fetch", fetchMock);
    const storageSpy = vi.spyOn(Storage.prototype, "setItem");
    render(<InventionWizard />);

    await screen.findByRole("option", {
      name: "재개 사건 · 작성 중 · 2026-07-14 · 11111111",
    });
    await user.type(screen.getByLabelText("발명의 명칭"), "미저장 입력");
    await user.selectOptions(screen.getByLabelText("저장된 사건"), CASE_ID);
    const resumeButton = screen.getByRole("button", {
      name: "선택한 사건 불러오기",
    });
    await user.click(resumeButton);
    expect(
      screen.getByRole("region", {
        name: "저장하지 않은 현재 입력이 있습니다.",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/‘재개 사건 · 작성 중 · 2026-07-14 · 11111111’ 사건/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "현재 입력 유지" }),
    ).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(
      screen.queryByRole("region", {
        name: "저장하지 않은 현재 입력이 있습니다.",
      }),
    ).not.toBeInTheDocument();
    expect(resumeButton).toHaveFocus();
    expect(screen.getByLabelText("발명의 명칭")).toHaveValue("미저장 입력");
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await user.click(resumeButton);
    await user.click(
      screen.getByRole("button", { name: "저장하지 않고 불러오기" }),
    );
    expect(await screen.findByDisplayValue("재개 사건")).toBeInTheDocument();
    expect(storageSpy).not.toHaveBeenCalled();
    storageSpy.mockRestore();
  });

  it("disambiguates titleless saved cases with status, date, and a short id", async () => {
    const secondCase = {
      ...summary(null, "ready"),
      case_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
      updated_at: "2026-07-13T12:00:00Z",
    };
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(response(caseList([summary(null), secondCase]))),
    );
    render(<InventionWizard />);

    expect(
      await screen.findByRole("option", {
        name: "제목 미입력 · 작성 중 · 2026-07-14 · 11111111",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("option", {
        name: "제목 미입력 · 생성 준비됨 · 2026-07-13 · aaaaaaaa",
      }),
    ).toBeInTheDocument();
  });

  it("locks the form while a save is pending so a late response cannot erase edits", async () => {
    const user = userEvent.setup();
    let resolveSave!: (value: ReturnType<typeof response>) => void;
    const pendingSave = new Promise<ReturnType<typeof response>>((resolve) => {
      resolveSave = resolve;
    });
    const savedInputs = {
      ...emptyInputs,
      invention_title: "응답에 저장된 제목",
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(response(caseList()))
      .mockReturnValueOnce(pendingSave);
    vi.stubGlobal("fetch", fetchMock);
    render(<InventionWizard />);

    await user.type(screen.getByLabelText("발명의 명칭"), "응답에 저장된 제목");
    await user.click(screen.getByRole("button", { name: "현재 입력 저장" }));
    expect(screen.getByLabelText("발명의 명칭")).toBeDisabled();
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
    resolveSave(response(detail(savedInputs), 201));
    expect(
      await screen.findByText("현재 입력을 로컬에 저장했습니다."),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("발명의 명칭")).toHaveValue(
      "응답에 저장된 제목",
    );
  });

  it("locks direct input and navigation until a deferred SMILES read settles", async () => {
    let resolveSmiles!: (value: string) => void;
    wizardGetSmiles.mockReturnValueOnce(
      new Promise<string>((resolve) => {
        resolveSmiles = resolve;
      }),
    );
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(caseList())));
    const user = userEvent.setup();
    render(<InventionWizard />);

    await user.click(screen.getByRole("button", { name: /구조·근거/ }));
    await user.click(
      screen.getByRole("button", { name: "로컬 구조 편집기 열기" }),
    );
    await screen.findByText("구조 편집기 테스트 대역");
    await user.click(
      screen.getByRole("button", { name: "편집기의 SMILES 가져오기" }),
    );

    expect(screen.getByLabelText("대표 구조 SMILES")).toBeDisabled();
    expect(screen.getByRole("button", { name: /효과·성능/ })).toBeDisabled();
    expect(screen.getByLabelText("저장된 사건")).toBeDisabled();
    expect(
      screen.getByRole("group", { name: "발명정보 입력과 단계 이동" }),
    ).toHaveAttribute("aria-busy", "true");
    await user.click(screen.getByRole("button", { name: /효과·성능/ }));
    expect(
      screen.getByRole("heading", { name: "구조·근거" }),
    ).toBeInTheDocument();

    resolveSmiles("CCO");
    await waitFor(() =>
      expect(screen.getByLabelText("대표 구조 SMILES")).toHaveValue("CCO"),
    );
    expect(screen.getByLabelText("대표 구조 SMILES")).toBeEnabled();
    expect(screen.getByRole("button", { name: /효과·성능/ })).toBeEnabled();
  });

  it("validates numeric performance locally and reviews its Korean context", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(caseList())));
    render(<InventionWizard />);
    await user.click(screen.getByRole("button", { name: /효과·성능/ }));

    await user.click(
      screen.getByRole("button", { name: "확인된 성능값 추가" }),
    );
    expect(
      screen.getByText("확인한 수치와 단위를 모두 입력해 주세요."),
    ).toBeInTheDocument();
    await user.type(screen.getByLabelText("확인한 수치"), "측정값");
    await user.click(
      screen.getByRole("button", { name: "확인된 성능값 추가" }),
    );
    expect(
      screen.getByText("설명이나 단위를 제외한 숫자 형식으로 입력해 주세요."),
    ).toBeInTheDocument();
    await user.clear(screen.getByLabelText("확인한 수치"));
    await user.type(screen.getByLabelText("확인한 수치"), "12.3");
    await user.type(screen.getByLabelText("시료 또는 실시예 이름"), "실시예 1");
    await user.type(screen.getByLabelText("측정 조건"), "동일 측정 환경");
    await user.click(
      screen.getByRole("button", { name: "확인된 성능값 추가" }),
    );
    const summaryText =
      "효율 12.3 % · 시료: 실시예 1 · 측정 조건: 동일 측정 환경";
    expect(screen.getByText(summaryText)).toBeInTheDocument();
    await user.click(
      screen.getByRole("button", { name: `${summaryText} 삭제` }),
    );
    expect(screen.queryByText(summaryText)).not.toBeInTheDocument();
  });

  it("treats an unadded performance draft as unsaved and never silently saves it", async () => {
    const user = userEvent.setup();
    const loadedInputs = { ...emptyInputs, invention_title: "재개 사건" };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(response(caseList([summary("재개 사건")])))
      .mockResolvedValueOnce(response(detail(loadedInputs)));
    vi.stubGlobal("fetch", fetchMock);
    render(<InventionWizard />);

    await screen.findByRole("option", {
      name: "재개 사건 · 작성 중 · 2026-07-14 · 11111111",
    });
    await user.selectOptions(screen.getByLabelText("저장된 사건"), CASE_ID);
    await user.click(screen.getByRole("button", { name: /효과·성능/ }));
    await user.type(screen.getByLabelText("확인한 수치"), "12.3");
    const dirtyEvent = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(dirtyEvent);
    expect(dirtyEvent.defaultPrevented).toBe(true);

    await user.click(screen.getByRole("button", { name: "현재 입력 저장" }));
    expect(
      await screen.findByText(/아직 목록에 추가하지 않은 성능 입력/),
    ).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText("확인한 수치")).toHaveFocus();

    await user.click(
      screen.getByRole("button", { name: "선택한 사건 불러오기" }),
    );
    expect(
      screen.getByRole("region", {
        name: "저장하지 않은 현재 입력이 있습니다.",
      }),
    ).toBeInTheDocument();
    await user.click(
      screen.getByRole("button", { name: "저장하지 않고 불러오기" }),
    );
    expect(await screen.findByDisplayValue("재개 사건")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /효과·성능/ }));
    expect(screen.getByLabelText("확인한 수치")).toHaveValue("");
  });

  it("shows every input with Korean enums and a non-blocking red-team review", async () => {
    const user = userEvent.setup();
    const fullInputs: InventionInput = {
      invention_title: "혼합 호스트 발명",
      invention_type: "composition",
      technical_field: "OLED 발광층 기술",
      invention_idea: "두 호스트를 함께 적용",
      problem: "전하 전달 균형 조절",
      solution: "제1 호스트와 제2 호스트를 포함하는 발광층",
      inventive_features: ["두 호스트의 전하 수송 특성이 서로 다른 것"],
      structure: { smiles: "CCO" },
      background: "사용자가 확인한 공개 배경",
      synthesis_route: "사용자가 실제 확인한 제조 절차",
      expected_effects: "전하 균형 조절이 예상됨",
      performance_data: [
        {
          metric: "efficiency",
          value: "12.3",
          unit: "%",
          sample_label: "실시예 1",
          measurement_conditions: "동일 조건",
        },
      ],
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        response(caseList([summary("혼합 호스트 발명", "ready")])),
      )
      .mockResolvedValueOnce(
        response(
          detail(fullInputs, { canGenerate: true, title: "혼합 호스트 발명" }),
        ),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<InventionWizard />);

    await screen.findByRole("option", {
      name: "혼합 호스트 발명 · 생성 준비됨 · 2026-07-14 · 11111111",
    });
    await user.selectOptions(screen.getByLabelText("저장된 사건"), CASE_ID);
    await user.click(
      screen.getByRole("button", { name: "선택한 사건 불러오기" }),
    );
    await screen.findByDisplayValue("혼합 호스트 발명");
    await user.click(screen.getByRole("button", { name: /검토·생성/ }));
    expect(screen.getByText("조성물")).toBeInTheDocument();
    expect(screen.getByText("혼합 호스트 발명")).toBeInTheDocument();
    expect(screen.getByText("OLED 발광층 기술")).toBeInTheDocument();
    expect(screen.getByText("두 호스트를 함께 적용")).toBeInTheDocument();
    expect(screen.getByText("전하 전달 균형 조절")).toBeInTheDocument();
    expect(
      screen.getByText("제1 호스트와 제2 호스트를 포함하는 발광층"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("두 호스트의 전하 수송 특성이 서로 다른 것"),
    ).toBeInTheDocument();
    expect(screen.getByText("CCO")).toBeInTheDocument();
    expect(screen.getByText("사용자가 확인한 공개 배경")).toBeInTheDocument();
    expect(
      screen.getByText("사용자가 실제 확인한 제조 절차"),
    ).toBeInTheDocument();
    expect(screen.getByText("전하 균형 조절이 예상됨")).toBeInTheDocument();
    expect(
      screen.getByText("효율 12.3 % · 시료: 실시예 1 · 측정 조건: 동일 조건"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "초안 품질 위험 점검" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("현재 규칙에서 추가 품질 위험을 찾지 못했습니다."),
    ).toBeInTheDocument();
    expect(screen.getByText("필수 입력 완성도")).toBeInTheDocument();
    expect(screen.getByText("6/6 완료")).toBeInTheDocument();
  });

  it("distinguishes list failure, invalid input, and save conflicts", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce(response({}, 422))
      .mockResolvedValueOnce(response({}, 409));
    vi.stubGlobal("fetch", fetchMock);
    render(<InventionWizard />);
    expect(
      await screen.findByText(/저장된 사건 목록을 불러오지 못했습니다/),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "현재 입력 저장" }));
    expect(
      await screen.findByText(/저장할 수 없는 입력 형식이 있습니다/),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "현재 입력 저장" }));
    expect(
      await screen.findByText(/다른 변경이 먼저 저장되었습니다/),
    ).toBeInTheDocument();
  });

  it("keeps the grounded generation and safe DOCX flow tied to the saved snapshot", async () => {
    const user = userEvent.setup();
    const readyInputs: InventionInput = {
      ...emptyInputs,
      invention_title: "합성 OLED 발명",
      invention_type: "composition",
      technical_field: "OLED 기술",
      invention_idea: "합성 아이디어",
      problem: "합성 과제",
      solution: "합성 해결수단",
      inventive_features: ["합성 특징"],
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        response(caseList([summary("합성 OLED 발명", "ready")])),
      )
      .mockResolvedValueOnce(
        response(detail(readyInputs, { canGenerate: true })),
      )
      .mockResolvedValueOnce(
        response({
          run_id: RUN_ID,
          case_id: CASE_ID,
          snapshot_id: SNAPSHOT_ID,
          case_version: 1,
          provider: "mock",
          status: "validated",
          created_at: "2026-07-14T00:00:00Z",
          updated_at: "2026-07-14T00:00:01Z",
          draft: {
            blocks: [
              { section: "invention_title", content: "합성 OLED 발명" },
              { section: "technical_field", content: "OLED 기술" },
              { section: "background", content: "[입력 필요]" },
              { section: "problem", content: "합성 과제" },
              { section: "solution", content: "합성 해결수단" },
              { section: "effects", content: "[입력 필요]" },
              { section: "examples", content: "[입력 필요]" },
              { section: "claims", content: "합성 해결수단" },
            ],
            claims: [
              { number: 1, parent_number: null, text: "합성 해결수단" },
              { number: 2, parent_number: 1, text: "합성 추가 특징" },
            ],
            review_required: true,
            prior_art_status: "not_searched",
          },
        }),
      )
      .mockResolvedValueOnce(
        response({
          artifact_id: ARTIFACT_ID,
          run_id: RUN_ID,
          status: "completed",
          sha256: "a".repeat(64),
          download_path: `/api/v1/artifacts/${ARTIFACT_ID}/docx`,
        }),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<InventionWizard />);

    await screen.findByRole("option", {
      name: "합성 OLED 발명 · 생성 준비됨 · 2026-07-14 · 11111111",
    });
    await user.selectOptions(screen.getByLabelText("저장된 사건"), CASE_ID);
    await user.click(
      screen.getByRole("button", { name: "선택한 사건 불러오기" }),
    );
    await screen.findByDisplayValue("합성 OLED 발명");
    await user.click(screen.getByRole("button", { name: /검토·생성/ }));
    await user.click(
      screen.getByRole("button", { name: "근거 기반 초안 생성" }),
    );
    expect(await screen.findByText("법률 검토 전 초안")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", {
        name: "청구항 초안용 근거 골격(법률 문장화 전)",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/출원용 청구항 문장이 아닙니다/),
    ).toBeInTheDocument();
    expect(
      screen.getByText("종속 근거 골격(상위 1번 연결): 합성 추가 특징"),
    ).toBeInTheDocument();
    expect(screen.getAllByText("합성 해결수단").length).toBeGreaterThanOrEqual(
      2,
    );
    await user.click(screen.getByRole("button", { name: "검증된 DOCX 생성" }));
    const link = await screen.findByRole("link", { name: "DOCX 다운로드" });
    expect(link).toHaveAttribute(
      "href",
      `/api/v1/artifacts/${ARTIFACT_ID}/docx`,
    );

    await user.click(screen.getByRole("button", { name: /효과·성능/ }));
    await user.type(screen.getByLabelText("예상 효과"), "저장 전 변경");
    await user.click(screen.getByRole("button", { name: /검토·생성/ }));
    expect(
      screen.queryByRole("link", { name: "DOCX 다운로드" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText(/입력이 변경되었습니다/)).toBeInTheDocument();
  });

  it("warns the browser only after meaningful unsaved input exists", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(caseList())));
    const user = userEvent.setup();
    render(<InventionWizard />);

    const cleanEvent = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(cleanEvent);
    expect(cleanEvent.defaultPrevented).toBe(false);
    await user.type(screen.getByLabelText("발명의 명칭"), "미저장 발명");
    const dirtyEvent = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(dirtyEvent);
    expect(dirtyEvent.defaultPrevented).toBe(true);
  });
});
