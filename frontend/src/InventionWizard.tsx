import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type Ref,
  type ReactNode,
} from "react";

import {
  createDocx,
  generateDraft,
  getCase,
  listCases,
  saveCase,
  type CaseDetail,
  type CaseSummary,
  type DocxArtifact,
  type GenerationResult,
  type InventionInput,
  type PerformanceMetric,
} from "./cases";
import {
  buildQualityRisks,
  decimalContractError,
  FIELD_META,
  fieldMetadataFromPath,
  hasMeaningfulInput,
  INVENTION_TYPE_DESCRIPTIONS,
  INVENTION_TYPE_LABELS,
  INPUT_LIMITS,
  PERFORMANCE_METRIC_LABELS,
  requiredFieldStatuses,
  structureIsRequired,
  type FieldMetadata,
  type GuidedFieldKey,
} from "./inventionForm";
import { KetcherEditor } from "./KetcherEditor";

const steps = [
  { label: "발명 개요", summary: "유형과 작업 제목" },
  { label: "핵심 발명", summary: "과제와 필수 구성" },
  { label: "구조·근거", summary: "구조, 배경과 실제 절차" },
  { label: "효과·성능", summary: "예상과 측정 사실 분리" },
  { label: "검토·생성", summary: "누락과 위험 최종 확인" },
];

const CASE_STATUS_LABELS: Record<CaseSummary["status"], string> = {
  draft: "작성 중",
  ready: "생성 준비됨",
};

function caseOptionLabel(item: CaseSummary): string {
  return [
    item.invention_title ?? "제목 미입력",
    CASE_STATUS_LABELS[item.status],
    item.updated_at.slice(0, 10),
    item.case_id.slice(0, 8),
  ].join(" · ");
}

const metricUnits: Record<PerformanceMetric, string[]> = {
  efficiency: ["%", "cd/A", "lm/W"],
  color_coordinate_x: ["coordinate"],
  color_coordinate_y: ["coordinate"],
  driving_voltage: ["V"],
  lifetime: ["h", "시간"],
  yield: ["%"],
  nmr: ["ppm", "MHz", "Hz"],
  mass_spectrometry: ["m/z"],
  other: [],
};

const performanceMetricMeta: FieldMetadata = {
  key: "expected_effects",
  id: "performance-metric",
  step: 3,
  label: "성능 항목",
  requirement: "optional",
  description: "실제로 확인한 측정 항목을 선택하세요.",
  example: "효율, 구동전압, 수명, 색좌표, 수율 또는 분석값",
};
const performanceValueMeta: FieldMetadata = {
  key: "expected_effects",
  id: "performance-value",
  step: 3,
  label: "확인한 수치",
  requirement: "optional",
  description:
    "단위를 제외한 숫자만 입력하세요. 쉼표나 설명 문장은 넣지 않습니다.",
  example: "12.3",
};
const sampleLabelMeta: FieldMetadata = {
  key: "expected_effects",
  id: "performance-sample",
  step: 3,
  label: "시료 또는 실시예 이름",
  requirement: "optional",
  description: "어떤 시료에서 확인한 값인지 구별할 수 있는 이름을 입력하세요.",
  example: "실시예 1",
};
const measurementConditionsMeta: FieldMetadata = {
  key: "expected_effects",
  id: "measurement-conditions",
  step: 3,
  label: "측정 조건",
  requirement: "optional",
  description:
    "장비, 환경, 전류밀도 또는 평가 기준 등 값의 해석에 필요한 조건을 적으세요.",
  example: "동일 소자 구조 및 동일 측정 환경",
};

const emptyInput: InventionInput = {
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

type Notice = { kind: "success" | "info" | "error"; message: string };

interface PerformanceDraft {
  metric: PerformanceMetric;
  value: string;
  unit: string;
  sampleLabel: string;
  conditions: string;
}

function initialPerformanceDraft(): PerformanceDraft {
  return {
    metric: "efficiency",
    value: "",
    unit: "%",
    sampleLabel: "",
    conditions: "",
  };
}

function hasPendingPerformance(draft: PerformanceDraft): boolean {
  return (
    draft.metric !== "efficiency" ||
    draft.value.trim().length > 0 ||
    draft.unit !== "%" ||
    draft.sampleLabel.trim().length > 0 ||
    draft.conditions.trim().length > 0
  );
}

function optional(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

function normalized(inputs: InventionInput): InventionInput {
  const clean = (value: string | null) =>
    value === null ? null : optional(value);
  return {
    ...inputs,
    invention_title: clean(inputs.invention_title),
    technical_field: clean(inputs.technical_field),
    invention_idea: clean(inputs.invention_idea),
    problem: clean(inputs.problem),
    solution: clean(inputs.solution),
    inventive_features: inputs.inventive_features
      .map((value) => value.trim())
      .filter(Boolean),
    structure: inputs.structure
      ? optional(inputs.structure.smiles)
        ? { smiles: inputs.structure.smiles.trim() }
        : null
      : null,
    background: clean(inputs.background),
    synthesis_route: clean(inputs.synthesis_route),
    expected_effects: clean(inputs.expected_effects),
  };
}

function performanceText(
  datum: InventionInput["performance_data"][number],
): string {
  const context = [
    datum.sample_label ? `시료: ${datum.sample_label}` : null,
    datum.measurement_conditions
      ? `측정 조건: ${datum.measurement_conditions}`
      : null,
  ]
    .filter(Boolean)
    .join(" · ");
  return `${PERFORMANCE_METRIC_LABELS[datum.metric]} ${datum.value} ${datum.unit}${context ? ` · ${context}` : ""}`;
}

export function InventionWizard() {
  const [step, setStep] = useState(0);
  const [inputs, setInputs] = useState<InventionInput>(emptyInput);
  const [featureDraft, setFeatureDraft] = useState("");
  const [saved, setSaved] = useState<CaseDetail | null>(null);
  const [recent, setRecent] = useState<CaseSummary[]>([]);
  const [recentState, setRecentState] = useState<
    "loading" | "ready" | "failed"
  >("loading");
  const [selectedCaseId, setSelectedCaseId] = useState("");
  const [confirmResume, setConfirmResume] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [generation, setGeneration] = useState<GenerationResult | null>(null);
  const [artifact, setArtifact] = useState<DocxArtifact | null>(null);
  const [busy, setBusy] = useState(false);
  const [structureReadPending, setStructureReadPending] = useState(false);
  const [structureEditorDirty, setStructureEditorDirty] = useState(false);
  const [featureError, setFeatureError] = useState("");
  const [performanceError, setPerformanceError] = useState("");
  const [performanceDraft, setPerformanceDraft] = useState<PerformanceDraft>(
    initialPerformanceDraft,
  );
  const stepHeadingRef = useRef<HTMLHeadingElement>(null);
  const keepDraftButtonRef = useRef<HTMLButtonElement>(null);
  const resumeTriggerRef = useRef<HTMLButtonElement>(null);
  const structureEditEpochRef = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    void listCases(controller.signal)
      .then((items) => {
        setRecent(items);
        setRecentState("ready");
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setRecent([]);
          setRecentState("failed");
        }
      });
    return () => controller.abort();
  }, []);

  const pendingPerformance = hasPendingPerformance(performanceDraft);

  useEffect(() => {
    setGeneration(null);
    setArtifact(null);
  }, [inputs, pendingPerformance, structureReadPending]);

  const cleanInputs = useMemo(() => normalized(inputs), [inputs]);
  const hasUnsavedChanges =
    pendingPerformance ||
    structureReadPending ||
    structureEditorDirty ||
    saved === null ||
    JSON.stringify(cleanInputs) !==
      JSON.stringify(saved.latest_snapshot.inputs);
  const hasDirtyDraft =
    saved === null
      ? hasMeaningfulInput(cleanInputs) ||
        pendingPerformance ||
        structureReadPending ||
        structureEditorDirty
      : hasUnsavedChanges;

  useEffect(() => {
    function warnBeforeLeave(event: BeforeUnloadEvent) {
      if (!hasDirtyDraft) return;
      event.preventDefault();
      event.returnValue = "";
    }
    window.addEventListener("beforeunload", warnBeforeLeave);
    return () => window.removeEventListener("beforeunload", warnBeforeLeave);
  }, [hasDirtyDraft]);

  useEffect(() => {
    if (confirmResume) keepDraftButtonRef.current?.focus();
  }, [confirmResume]);

  const completion = useMemo(
    () => requiredFieldStatuses(cleanInputs),
    [cleanInputs],
  );
  const completedRequired = completion.filter((item) => item.complete).length;
  const qualityRisks = useMemo(
    () => buildQualityRisks(cleanInputs),
    [cleanInputs],
  );
  const currentFindings =
    saved && !hasUnsavedChanges ? saved.readiness.findings : [];
  const selectedCase = recent.find((item) => item.case_id === selectedCaseId);

  function fieldError(key: GuidedFieldKey): string | undefined {
    return currentFindings.find(
      (finding) => fieldMetadataFromPath(finding.field_path)?.key === key,
    )?.safe_message;
  }

  function text(name: keyof InventionInput, value: string) {
    setInputs((current) => ({
      ...current,
      [name]: value === "" ? null : value,
    }));
  }

  function updateFeatures(value: string) {
    const features = value
      .split(/\r?\n/)
      .filter((line) => line.trim().length > 0);
    setFeatureDraft(value);
    setFeatureError(
      features.length > INPUT_LIMITS.collection
        ? `핵심 발명 특징은 ${INPUT_LIMITS.collection}개 이하로 입력해 주세요.`
        : features.some((feature) => feature.length > INPUT_LIMITS.text)
          ? `각 핵심 발명 특징은 ${INPUT_LIMITS.text.toLocaleString()}자 이하여야 합니다.`
          : "",
    );
    setInputs((current) => ({
      ...current,
      inventive_features: features,
    }));
  }

  function handleStructureDirtyChange(dirty: boolean) {
    if (dirty) structureEditEpochRef.current += 1;
    setStructureEditorDirty(dirty);
  }

  function moveToStep(target: number, focusId?: string) {
    if (step === 2 && target !== 2 && structureEditorDirty) {
      setNotice({
        kind: "error",
        message:
          "구조 편집기에 아직 반영하지 않은 변경이 있습니다. SMILES를 가져오거나 변경을 명시적으로 무시해 주세요.",
      });
      return;
    }
    setStep(target);
    window.setTimeout(() => {
      if (focusId) document.getElementById(focusId)?.focus();
      else stepHeadingRef.current?.focus();
    }, 0);
  }

  function focusField(key: GuidedFieldKey) {
    const meta = FIELD_META[key];
    moveToStep(meta.step, meta.id);
  }

  async function persist() {
    if (structureReadPending) {
      setNotice({
        kind: "error",
        message:
          "구조 편집기에서 SMILES를 가져오는 중입니다. 완료된 구조를 확인한 뒤 저장해 주세요.",
      });
      moveToStep(2);
      return;
    }
    if (structureEditorDirty) {
      setNotice({
        kind: "error",
        message:
          "구조 편집기의 변경을 대표 SMILES로 가져오거나 명시적으로 무시한 뒤 저장해 주세요.",
      });
      moveToStep(2);
      return;
    }
    if (featureError) {
      setNotice({
        kind: "error",
        message: "핵심 발명 특징의 입력 제한을 확인해 주세요.",
      });
      moveToStep(1, FIELD_META.inventive_features.id);
      return;
    }
    if (pendingPerformance) {
      setPerformanceError(
        "입력 중인 성능값을 목록에 추가하거나 지운 뒤 저장해 주세요.",
      );
      setNotice({
        kind: "error",
        message:
          "아직 목록에 추가하지 않은 성능 입력이 있습니다. 추가하거나 지운 뒤 저장해 주세요.",
      });
      moveToStep(3, performanceValueMeta.id);
      return;
    }
    const editorEpochAtSave = structureEditEpochRef.current;
    setBusy(true);
    setNotice(null);
    try {
      const detail = await saveCase(
        cleanInputs,
        saved
          ? { caseId: saved.case.case_id, version: saved.case.version }
          : undefined,
      );
      setSaved(detail);
      setGeneration(null);
      setArtifact(null);
      setInputs(detail.latest_snapshot.inputs);
      setFeatureDraft(
        detail.latest_snapshot.inputs.inventive_features.join("\n"),
      );
      setFeatureError("");
      const editorChangedWhileSaving =
        structureEditEpochRef.current !== editorEpochAtSave;
      if (!editorChangedWhileSaving) setStructureEditorDirty(false);
      setNotice({
        kind: editorChangedWhileSaving ? "error" : "success",
        message: editorChangedWhileSaving
          ? "저장은 완료됐지만 저장 중 구조 편집 변경이 감지되었습니다. 최신 구조를 SMILES로 가져온 뒤 다시 저장해 주세요."
          : "현재 입력을 로컬에 저장했습니다.",
      });
      setRecent((items) => [
        detail.case,
        ...items.filter((item) => item.case_id !== detail.case.case_id),
      ]);
      setRecentState("ready");
    } catch (error) {
      const code = error instanceof Error ? error.message : "request_failed";
      setNotice({
        kind: "error",
        message:
          code === "conflict"
            ? "다른 변경이 먼저 저장되었습니다. 사건을 다시 불러온 뒤 확인해 주세요."
            : code === "invalid_input"
              ? "저장할 수 없는 입력 형식이 있습니다. 각 입력란과 성능값을 확인해 주세요."
              : "저장하지 못했습니다. 로컬 backend 상태를 확인해 주세요.",
      });
    } finally {
      setBusy(false);
    }
  }

  async function resume(caseId: string) {
    if (!caseId) return;
    if (structureReadPending) {
      setNotice({
        kind: "error",
        message:
          "구조 편집기에서 SMILES를 가져오는 중입니다. 완료 후 사건을 불러와 주세요.",
      });
      moveToStep(2);
      return;
    }
    const editorEpochAtResume = structureEditEpochRef.current;
    setBusy(true);
    setNotice(null);
    try {
      const detail = await getCase(caseId);
      if (structureEditEpochRef.current !== editorEpochAtResume) {
        setNotice({
          kind: "error",
          message:
            "사건을 불러오는 동안 구조 편집 변경이 감지되어 전환을 취소했습니다. 최신 구조를 확인해 주세요.",
        });
        return;
      }
      setSaved(detail);
      setGeneration(null);
      setArtifact(null);
      setInputs(detail.latest_snapshot.inputs);
      setFeatureDraft(
        detail.latest_snapshot.inputs.inventive_features.join("\n"),
      );
      setPerformanceDraft(initialPerformanceDraft());
      setPerformanceError("");
      setFeatureError("");
      setStructureEditorDirty(false);
      setStep(0);
      setSelectedCaseId("");
      setConfirmResume(false);
      setNotice({ kind: "success", message: "저장된 사건을 불러왔습니다." });
      window.setTimeout(() => stepHeadingRef.current?.focus(), 0);
    } catch {
      setNotice({ kind: "error", message: "사건을 불러오지 못했습니다." });
    } finally {
      setBusy(false);
    }
  }

  function requestResume() {
    if (!selectedCaseId) {
      setNotice({
        kind: "error",
        message: "불러올 사건을 먼저 선택해 주세요.",
      });
      return;
    }
    if (structureReadPending) {
      setNotice({
        kind: "error",
        message:
          "구조 편집기에서 SMILES를 가져오는 중입니다. 완료 후 사건을 불러와 주세요.",
      });
      moveToStep(2);
      return;
    }
    if (hasDirtyDraft) {
      setConfirmResume(true);
      return;
    }
    void resume(selectedCaseId);
  }

  function dismissResumeConfirmation() {
    setConfirmResume(false);
    window.setTimeout(() => resumeTriggerRef.current?.focus(), 0);
  }

  function addPerformance() {
    const value = performanceDraft.value.trim();
    const unit = performanceDraft.unit.trim();
    if (!value || !unit) {
      setPerformanceError("확인한 수치와 단위를 모두 입력해 주세요.");
      return;
    }
    const decimalError = decimalContractError(value);
    if (decimalError) {
      setPerformanceError(decimalError);
      return;
    }
    if (inputs.performance_data.length >= INPUT_LIMITS.collection) {
      setPerformanceError(
        `확인된 성능값은 ${INPUT_LIMITS.collection}개 이하로 추가해 주세요.`,
      );
      return;
    }
    setPerformanceError("");
    setInputs((current) => ({
      ...current,
      performance_data: [
        ...current.performance_data,
        {
          metric: performanceDraft.metric,
          value,
          unit,
          ...(optional(performanceDraft.sampleLabel)
            ? { sample_label: performanceDraft.sampleLabel.trim() }
            : {}),
          ...(optional(performanceDraft.conditions)
            ? { measurement_conditions: performanceDraft.conditions.trim() }
            : {}),
        },
      ],
    }));
    setPerformanceDraft(initialPerformanceDraft());
    setNotice({
      kind: "info",
      message: "사용자가 확인한 성능값을 목록에 추가했습니다.",
    });
  }

  async function generate() {
    if (!saved?.readiness.can_generate || hasUnsavedChanges) {
      setNotice({
        kind: "error",
        message: "초안 생성 전에 필수 입력과 구조 검증 결과를 확인해 주세요.",
      });
      return;
    }
    setBusy(true);
    setNotice(null);
    try {
      const result = await generateDraft(
        saved.case.case_id,
        saved.case.version,
        saved.latest_snapshot.snapshot_id,
      );
      setGeneration(result);
      setArtifact(null);
      setNotice({
        kind: "success",
        message: "입력 근거를 검증한 mock 초안을 만들었습니다.",
      });
    } catch {
      setNotice({
        kind: "error",
        message: "안전 검증을 통과한 초안을 만들지 못했습니다.",
      });
    } finally {
      setBusy(false);
    }
  }

  async function exportDocx() {
    if (!generation) return;
    setBusy(true);
    setNotice(null);
    try {
      const result = await createDocx(generation.run_id);
      setArtifact(result);
      setNotice({
        kind: "success",
        message: "검증된 DOCX를 로컬에 생성했습니다.",
      });
    } catch {
      setNotice({
        kind: "error",
        message: "검증된 DOCX를 생성하지 못했습니다.",
      });
    } finally {
      setBusy(false);
    }
  }

  const structureRequired = structureIsRequired(inputs.invention_type);
  const structureRequirement =
    inputs.invention_type === null
      ? "발명 유형 선택 후 결정"
      : structureRequired
        ? "해당 유형에서 초안 생성 필수"
        : "선택 입력";

  const reviewSections = [
    {
      step: 0,
      title: "발명 개요",
      items: [
        {
          label: FIELD_META.invention_title.label,
          value: inputs.invention_title,
        },
        {
          label: FIELD_META.invention_type.label,
          value: inputs.invention_type
            ? INVENTION_TYPE_LABELS[inputs.invention_type]
            : null,
        },
      ],
    },
    {
      step: 1,
      title: "핵심 발명",
      items: [
        {
          label: FIELD_META.technical_field.label,
          value: inputs.technical_field,
        },
        {
          label: FIELD_META.invention_idea.label,
          value: inputs.invention_idea,
        },
        { label: FIELD_META.problem.label, value: inputs.problem },
        { label: FIELD_META.solution.label, value: inputs.solution },
        {
          label: FIELD_META.inventive_features.label,
          value:
            inputs.inventive_features.length > 0
              ? inputs.inventive_features.join("\n")
              : null,
        },
      ],
    },
    {
      step: 2,
      title: "구조·근거",
      items: [
        {
          label: FIELD_META.representative_smiles.label,
          value: inputs.structure?.smiles ?? null,
        },
        { label: FIELD_META.background.label, value: inputs.background },
        {
          label: FIELD_META.synthesis_route.label,
          value: inputs.synthesis_route,
        },
      ],
    },
    {
      step: 3,
      title: "효과·성능",
      items: [
        {
          label: FIELD_META.expected_effects.label,
          value: inputs.expected_effects,
        },
        {
          label: "확인된 정량 성능",
          value:
            inputs.performance_data.length > 0
              ? inputs.performance_data.map(performanceText).join("\n")
              : null,
        },
      ],
    },
  ];

  return (
    <section className="panel wizard" aria-labelledby="wizard-title">
      <div className="panel-heading">
        <div>
          <p className="section-label">INVENTION WIZARD</p>
          <h2 id="wizard-title">발명정보 단계별 입력</h2>
          <p className="wizard-lead">
            <strong>초안 생성 필수</strong>는 생성 전에 필요하고,
            <strong> 선택 입력</strong>은 비워도 임시 저장할 수 있습니다.
          </p>
        </div>
        <button
          type="button"
          className="secondary"
          disabled={busy || structureReadPending}
          onClick={() => void persist()}
        >
          {busy ? "처리 중…" : "현재 입력 저장"}
        </button>
      </div>

      <fieldset
        className="wizard-controls"
        disabled={busy || structureReadPending}
        aria-busy={busy || structureReadPending}
      >
        <legend className="sr-only">발명정보 입력과 단계 이동</legend>
        <div className="resume-section">
          <div className="resume-row">
            <label htmlFor="recent-case">저장된 사건</label>
            <select
              id="recent-case"
              value={selectedCaseId}
              onChange={(event) => {
                setSelectedCaseId(event.target.value);
                setConfirmResume(false);
              }}
            >
              <option value="">
                {recentState === "loading"
                  ? "목록을 불러오는 중…"
                  : "사건을 선택하세요"}
              </option>
              {recent.map((item) => (
                <option key={item.case_id} value={item.case_id}>
                  {caseOptionLabel(item)}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="secondary"
              ref={resumeTriggerRef}
              onClick={requestResume}
            >
              선택한 사건 불러오기
            </button>
          </div>
          {recentState === "failed" && (
            <p className="inline-error" role="alert">
              저장된 사건 목록을 불러오지 못했습니다. 새 사건 입력과 저장은
              계속할 수 있습니다.
            </p>
          )}
          {confirmResume && (
            <div
              className="resume-confirmation"
              role="region"
              aria-labelledby="resume-confirmation-title"
              aria-describedby="resume-confirmation-description"
              aria-live="assertive"
              onKeyDown={(event) => {
                if (event.key === "Escape") dismissResumeConfirmation();
              }}
            >
              <strong id="resume-confirmation-title">
                저장하지 않은 현재 입력이 있습니다.
              </strong>
              <p id="resume-confirmation-description">
                {selectedCase
                  ? "‘" +
                    caseOptionLabel(selectedCase) +
                    "’ 사건을 불러오면 현재 화면의 미저장 입력은 사라집니다."
                  : "선택한 사건을 불러오면 현재 화면의 미저장 입력은 사라집니다."}{" "}
                먼저 저장하거나 현재 입력을 유지할 수 있습니다.
              </p>
              <div className="inline-actions">
                <button
                  type="button"
                  className="secondary"
                  ref={keepDraftButtonRef}
                  onClick={dismissResumeConfirmation}
                >
                  현재 입력 유지
                </button>
                <button
                  type="button"
                  className="danger-action"
                  onClick={() => void resume(selectedCaseId)}
                >
                  저장하지 않고 불러오기
                </button>
              </div>
            </div>
          )}
        </div>

        <ol className="stepper" aria-label="입력 단계">
          {steps.map((item, index) => (
            <li
              key={item.label}
              className={index === step ? "active" : index < step ? "done" : ""}
            >
              <button
                type="button"
                className="step-button"
                aria-current={index === step ? "step" : undefined}
                onClick={() => moveToStep(index)}
              >
                <span className="step-number" aria-hidden="true">
                  {index < step ? "✓" : index + 1}
                </span>
                <span className="step-copy">
                  <strong>{item.label}</strong>
                  <small>{item.summary}</small>
                </span>
                <span className="step-progress" aria-hidden="true">
                  {index + 1}/{steps.length}
                </span>
              </button>
            </li>
          ))}
        </ol>

        <div className="step-panel">
          {step === 0 && (
            <>
              <StepHeading headingRef={stepHeadingRef}>발명 개요</StepHeading>
              <p className="step-intro">
                대한민국·한국어·등록 가능성 우선 전략으로 고정됩니다. 제목은
                선택이지만 발명 유형은 초안 생성에 필요합니다.
              </p>
              <Field
                meta={FIELD_META.invention_title}
                value={inputs.invention_title ?? ""}
                onChange={(value) => text("invention_title", value)}
                maxLength={INPUT_LIMITS.shortText}
                error={fieldError("invention_title")}
              />
              <FieldGuide
                meta={FIELD_META.invention_type}
                error={fieldError("invention_type")}
              >
                {({ id, describedBy, invalid }) => (
                  <select
                    id={id}
                    value={inputs.invention_type ?? ""}
                    aria-describedby={describedBy}
                    aria-invalid={invalid || undefined}
                    onChange={(event) =>
                      setInputs((current) => ({
                        ...current,
                        invention_type: event.target.value
                          ? (event.target
                              .value as InventionInput["invention_type"])
                          : null,
                      }))
                    }
                  >
                    <option value="">발명 유형을 선택하세요</option>
                    {Object.entries(INVENTION_TYPE_LABELS).map(
                      ([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ),
                    )}
                  </select>
                )}
              </FieldGuide>
              {inputs.invention_type && (
                <p className="selection-explanation" role="status">
                  <strong>
                    {INVENTION_TYPE_LABELS[inputs.invention_type]}
                  </strong>
                  {INVENTION_TYPE_DESCRIPTIONS[inputs.invention_type]}
                </p>
              )}
            </>
          )}

          {step === 1 && (
            <>
              <StepHeading headingRef={stepHeadingRef}>핵심 발명</StepHeading>
              <p className="step-intro">
                아래 다섯 항목은 초안과 청구항의 직접 근거입니다. 효과보다
                구성과 관계를 우선해 구체적으로 작성하세요.
              </p>
              <Area
                meta={FIELD_META.technical_field}
                value={inputs.technical_field ?? ""}
                onChange={(value) => text("technical_field", value)}
                error={fieldError("technical_field")}
              />
              <Area
                meta={FIELD_META.invention_idea}
                value={inputs.invention_idea ?? ""}
                onChange={(value) => text("invention_idea", value)}
                error={fieldError("invention_idea")}
              />
              <Area
                meta={FIELD_META.problem}
                value={inputs.problem ?? ""}
                onChange={(value) => text("problem", value)}
                error={fieldError("problem")}
              />
              <Area
                meta={FIELD_META.solution}
                value={inputs.solution ?? ""}
                onChange={(value) => text("solution", value)}
                error={fieldError("solution")}
              />
              <Area
                meta={FIELD_META.inventive_features}
                value={featureDraft}
                onChange={updateFeatures}
                rows={6}
                maxLength={INPUT_LIMITS.text * INPUT_LIMITS.collection}
                error={featureError || fieldError("inventive_features")}
              />
            </>
          )}

          {step === 2 && (
            <>
              <StepHeading headingRef={stepHeadingRef}>구조·근거</StepHeading>
              <p
                className={
                  structureRequired ? "step-intro important" : "step-intro"
                }
              >
                {inputs.invention_type === null
                  ? "발명 유형을 선택하면 대표 구조의 필수 여부가 결정됩니다."
                  : structureRequired
                    ? "현재 유형은 검증된 대표 SMILES가 초안 생성에 필요합니다. 검증된 구조는 독립항 근거 골격의 구조 한정으로 포함됩니다. 편집기 또는 직접 입력을 사용하세요."
                    : "현재 유형에서 구조는 선택 입력입니다. 입력하면 로컬 검증 후 명세서의 제공 구조로만 표시되고 청구항 근거 골격에서는 제외됩니다."}
              </p>
              <div className="ketcher-section">
                <div className="field-label-row">
                  <strong>구조 편집기</strong>
                  <span className="requirement-badge optional">선택 도구</span>
                </div>
                <p className="field-description">
                  편집기에서 SMILES 가져오기를 실행하면 아래 대표 구조 SMILES를
                  바꿉니다.
                </p>
                <KetcherEditor
                  disabled={busy || structureReadPending}
                  onDirtyChange={handleStructureDirtyChange}
                  onPendingChange={setStructureReadPending}
                  onSmiles={(smiles) =>
                    setInputs((current) => ({
                      ...current,
                      structure: optional(smiles)
                        ? { smiles: smiles.trim() }
                        : null,
                    }))
                  }
                />
                {structureEditorDirty && (
                  <div className="pending-input-notice" role="status">
                    <span>
                      편집기 변경은 아직 대표 SMILES에 반영되지 않았습니다.
                    </span>
                    <button
                      type="button"
                      className="text-action"
                      onClick={() => setStructureEditorDirty(false)}
                    >
                      편집기 변경 무시하고 직접 입력 사용
                    </button>
                  </div>
                )}
              </div>
              <Field
                meta={FIELD_META.representative_smiles}
                requirement={structureRequirement}
                value={inputs.structure?.smiles ?? ""}
                onChange={(value) =>
                  setInputs((current) => ({
                    ...current,
                    structure: value === "" ? null : { smiles: value },
                  }))
                }
                maxLength={INPUT_LIMITS.smiles}
                spellCheck={false}
                error={fieldError("representative_smiles")}
              />
              <Area
                meta={FIELD_META.background}
                value={inputs.background ?? ""}
                onChange={(value) => text("background", value)}
                error={fieldError("background")}
              />
              <Area
                meta={FIELD_META.synthesis_route}
                value={inputs.synthesis_route ?? ""}
                onChange={(value) => text("synthesis_route", value)}
                rows={6}
                error={fieldError("synthesis_route")}
              />
            </>
          )}

          {step === 3 && (
            <>
              <StepHeading headingRef={stepHeadingRef}>효과·성능</StepHeading>
              <p className="step-intro important">
                예상과 측정 사실을 분리합니다. 확인하지 않은 수치, 실험 결과
                또는 비교 우위는 입력하지 마세요.
              </p>
              <Area
                meta={FIELD_META.expected_effects}
                value={inputs.expected_effects ?? ""}
                onChange={(value) => text("expected_effects", value)}
                error={fieldError("expected_effects")}
              />
              <fieldset className="performance-form">
                <legend>확인된 정량 성능 · 선택 입력</legend>
                <p className="performance-intro">
                  실제 측정·분석 기록에 있는 값만 한 항목씩 추가합니다. 값이
                  없으면 비워두며 PatentPilot이 수치를 만들지 않습니다.
                </p>
                <FieldGuide
                  meta={performanceMetricMeta}
                  requirement="선택 입력"
                >
                  {({ id, describedBy }) => (
                    <select
                      id={id}
                      value={performanceDraft.metric}
                      aria-describedby={describedBy}
                      onChange={(event) => {
                        const metric = event.target.value as PerformanceMetric;
                        setPerformanceDraft((current) => ({
                          ...current,
                          metric,
                          unit: metricUnits[metric][0] ?? "",
                        }));
                        setPerformanceError("");
                      }}
                    >
                      {(
                        [
                          "efficiency",
                          "color_coordinate_x",
                          "color_coordinate_y",
                          "driving_voltage",
                          "lifetime",
                          "yield",
                          "nmr",
                          "mass_spectrometry",
                        ] as PerformanceMetric[]
                      ).map((metric) => (
                        <option key={metric} value={metric}>
                          {PERFORMANCE_METRIC_LABELS[metric]}
                        </option>
                      ))}
                    </select>
                  )}
                </FieldGuide>
                {(performanceDraft.metric === "color_coordinate_x" ||
                  performanceDraft.metric === "color_coordinate_y") && (
                  <p className="selection-explanation">
                    색좌표 x와 y는 동일한 시료명과 측정 조건으로 각각 추가해야
                    안전 검증을 통과할 수 있습니다.
                  </p>
                )}
                <Field
                  meta={performanceValueMeta}
                  requirement="값 추가 시 필수"
                  value={performanceDraft.value}
                  onChange={(value) => {
                    setPerformanceDraft((current) => ({ ...current, value }));
                    setPerformanceError("");
                  }}
                  maxLength={80}
                  inputMode="decimal"
                  error={performanceError || undefined}
                />
                <div className="field-group">
                  <div className="field-label-row">
                    <label htmlFor="performance-unit">단위</label>
                    <span className="requirement-badge required">
                      값 추가 시 필수
                    </span>
                  </div>
                  <p
                    id="performance-unit-description"
                    className="field-description"
                  >
                    항목에 맞는 표준 단위를 선택하세요.
                  </p>
                  {metricUnits[performanceDraft.metric].length > 0 ? (
                    <select
                      id="performance-unit"
                      value={performanceDraft.unit}
                      aria-describedby="performance-unit-description"
                      onChange={(event) =>
                        setPerformanceDraft((current) => ({
                          ...current,
                          unit: event.target.value,
                        }))
                      }
                    >
                      {metricUnits[performanceDraft.metric].map((unit) => (
                        <option key={unit}>{unit}</option>
                      ))}
                    </select>
                  ) : (
                    <input
                      id="performance-unit"
                      value={performanceDraft.unit}
                      maxLength={INPUT_LIMITS.shortText}
                      aria-describedby="performance-unit-description"
                      onChange={(event) =>
                        setPerformanceDraft((current) => ({
                          ...current,
                          unit: event.target.value,
                        }))
                      }
                    />
                  )}
                </div>
                <Field
                  meta={sampleLabelMeta}
                  value={performanceDraft.sampleLabel}
                  onChange={(sampleLabel) =>
                    setPerformanceDraft((current) => ({
                      ...current,
                      sampleLabel,
                    }))
                  }
                  maxLength={INPUT_LIMITS.shortText}
                />
                <Area
                  meta={measurementConditionsMeta}
                  value={performanceDraft.conditions}
                  onChange={(conditions) =>
                    setPerformanceDraft((current) => ({
                      ...current,
                      conditions,
                    }))
                  }
                />
                <button
                  type="button"
                  className="secondary"
                  onClick={addPerformance}
                >
                  확인된 성능값 추가
                </button>
                {pendingPerformance && (
                  <button
                    type="button"
                    className="text-action"
                    onClick={() => {
                      setPerformanceDraft(initialPerformanceDraft());
                      setPerformanceError("");
                    }}
                  >
                    입력 중인 성능값 지우기
                  </button>
                )}
              </fieldset>
              {inputs.performance_data.length > 0 && (
                <section
                  className="performance-review"
                  aria-labelledby="performance-list-title"
                >
                  <h4 id="performance-list-title">추가된 성능값</h4>
                  <ul className="performance-list">
                    {inputs.performance_data.map((datum, index) => {
                      const summary = performanceText(datum);
                      return (
                        <li key={`${datum.metric}-${index}`}>
                          <span>{summary}</span>
                          <button
                            type="button"
                            className="secondary"
                            aria-label={`${summary} 삭제`}
                            onClick={() =>
                              setInputs((current) => ({
                                ...current,
                                performance_data:
                                  current.performance_data.filter(
                                    (_, itemIndex) => itemIndex !== index,
                                  ),
                              }))
                            }
                          >
                            삭제
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              )}
            </>
          )}

          {step === 4 && (
            <>
              <StepHeading headingRef={stepHeadingRef}>검토·생성</StepHeading>
              <p className="step-intro">
                저장 가능 여부와 초안 생성 가능 여부는 다릅니다. 전체 입력과
                red-team 위험을 확인한 뒤 현재 입력을 저장하세요.
              </p>

              <section
                className="completion-card"
                aria-labelledby="completion-title"
              >
                <div>
                  <p className="section-label">REQUIRED INPUT</p>
                  <h4 id="completion-title">필수 입력 완성도</h4>
                </div>
                <strong>
                  {completedRequired}/{completion.length} 완료
                </strong>
                <progress value={completedRequired} max={completion.length}>
                  {completedRequired}/{completion.length}
                </progress>
                {completedRequired < completion.length ? (
                  <ul className="completion-list">
                    {completion
                      .filter((item) => !item.complete)
                      .map((item) => (
                        <li key={item.key}>
                          <span>{item.label} — 입력 필요</span>
                          <button
                            type="button"
                            className="text-action"
                            onClick={() => focusField(item.key)}
                          >
                            입력하러 가기
                          </button>
                        </li>
                      ))}
                  </ul>
                ) : (
                  <p>현재 화면 기준 필수 입력이 모두 채워졌습니다.</p>
                )}
              </section>

              <div className="review-sections">
                {reviewSections.map((section) => (
                  <section className="review-section" key={section.title}>
                    <div className="review-section-heading">
                      <h4>{section.title}</h4>
                      <button
                        type="button"
                        className="text-action"
                        onClick={() => moveToStep(section.step)}
                      >
                        수정
                      </button>
                    </div>
                    <dl className="review-grid">
                      {section.items.map((item) => (
                        <div key={item.label}>
                          <dt>{item.label}</dt>
                          <dd className={item.value ? "" : "missing-value"}>
                            {item.value || "미입력"}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </section>
                ))}
              </div>

              <section
                className="validation-section"
                aria-labelledby="validation-title"
              >
                <p className="section-label">SERVER VALIDATION</p>
                <h4 id="validation-title">저장 snapshot 안전 검증</h4>
                {!saved && (
                  <p className="finding-box">
                    아직 저장하지 않았습니다. 임시 저장은 언제든 가능하며, 저장
                    후 초안 생성 blocker를 확인합니다.
                  </p>
                )}
                {saved && hasUnsavedChanges && (
                  <p className="finding-box">
                    입력이 변경되었습니다. 현재 내용을 저장해야 최신 입력으로
                    구조와 생성 조건을 검증할 수 있습니다.
                  </p>
                )}
                {saved &&
                  !hasUnsavedChanges &&
                  saved.readiness.can_generate && (
                    <p className="ready-box">
                      저장된 최신 입력이 초안 생성 필수 조건과 로컬 구조 검증을
                      통과했습니다.
                    </p>
                  )}
                {saved &&
                  !hasUnsavedChanges &&
                  !saved.readiness.can_generate && (
                    <div className="finding-box">
                      <strong>초안 생성을 차단하는 입력이 있습니다.</strong>
                      <ul className="finding-list">
                        {saved.readiness.findings.map((finding) => {
                          const meta = fieldMetadataFromPath(
                            finding.field_path,
                          );
                          return (
                            <li
                              key={`${finding.rule_id}-${finding.field_path}`}
                            >
                              <span>
                                <strong>{meta?.label ?? "입력"}</strong> —{" "}
                                {finding.safe_message}
                              </span>
                              {meta && (
                                <button
                                  type="button"
                                  className="text-action"
                                  onClick={() => focusField(meta.key)}
                                >
                                  {meta.label} 입력하러 가기
                                </button>
                              )}
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  )}
              </section>

              <section
                className="redteam-panel"
                aria-labelledby="redteam-title"
              >
                <p className="section-label">RED-TEAM REVIEW</p>
                <h4 id="redteam-title">초안 품질 위험 점검</h4>
                <p>
                  아래 항목은 법률 판단이 아닌 비차단 작성 위험입니다. 그대로
                  생성할 수 있지만 초안의 완성도와 검토 부담에 영향을 줍니다.
                </p>
                {qualityRisks.length > 0 ? (
                  <ul className="risk-list">
                    {qualityRisks.map((risk) => (
                      <li key={risk.id} className={`risk-${risk.severity}`}>
                        <div>
                          <strong>{risk.title}</strong>
                          <span>{risk.detail}</span>
                        </div>
                        <button
                          type="button"
                          className="text-action"
                          onClick={() => focusField(risk.fieldKey)}
                        >
                          관련 입력 확인
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="ready-box">
                    현재 규칙에서 추가 품질 위험을 찾지 못했습니다.
                  </p>
                )}
              </section>

              <div className="primary-actions">
                <button type="button" onClick={() => void persist()}>
                  {busy ? "저장 중…" : "현재 입력 로컬 저장"}
                </button>
                {saved?.readiness.can_generate && !hasUnsavedChanges && (
                  <button type="button" onClick={() => void generate()}>
                    {busy ? "처리 중…" : "근거 기반 초안 생성"}
                  </button>
                )}
              </div>

              {generation && (
                <section
                  className="draft-preview"
                  aria-labelledby="draft-preview-title"
                >
                  <h3 id="draft-preview-title">법률 검토 전 초안</h3>
                  <p className="help">
                    외부 선행기술 조사는 수행하지 않았으며 사용자 입력만
                    반영했습니다.
                  </p>
                  {generation.draft.blocks
                    .filter((block) => block.section !== "claims")
                    .map((block) => (
                      <article key={block.section}>
                        <h4>{sectionLabel(block.section)}</h4>
                        <p>{block.content}</p>
                      </article>
                    ))}
                  <article>
                    <h4>청구항 초안용 근거 골격(법률 문장화 전)</h4>
                    <p className="help">
                      아래 항목은 사용자 입력과 명세서 지원관계를 정리한 근거
                      골격이며, 출원용 청구항 문장이 아닙니다.
                    </p>
                    <ol>
                      {generation.draft.claims.map((claim) => (
                        <li key={claim.number}>
                          {claim.parent_number
                            ? `종속 근거 골격(상위 ${claim.parent_number}번 연결): `
                            : ""}
                          {claim.text}
                        </li>
                      ))}
                    </ol>
                  </article>
                  <button type="button" onClick={() => void exportDocx()}>
                    검증된 DOCX 생성
                  </button>
                </section>
              )}
              {artifact && (
                <p className="download-box">
                  <a href={artifact.download_path}>DOCX 다운로드</a>
                  <span>다운로드 후에도 전문가 검토가 필요합니다.</span>
                </p>
              )}
            </>
          )}
        </div>

        <div className="wizard-actions">
          <button
            type="button"
            className="secondary"
            disabled={step === 0}
            onClick={() => moveToStep(step - 1)}
          >
            이전
          </button>
          <span aria-live="polite">
            {step + 1}/{steps.length} · {steps[step]?.label}
          </span>
          <button
            type="button"
            disabled={step === steps.length - 1}
            onClick={() => moveToStep(step + 1)}
          >
            다음
          </button>
        </div>
      </fieldset>

      {notice && (
        <p
          className={`save-notice notice-${notice.kind}`}
          role={notice.kind === "error" ? "alert" : "status"}
        >
          {notice.message}
        </p>
      )}
      <p className="prior-art-notice">
        외부 선행기술 조사는 수행하지 않습니다. 입력 내용과 결과는 법률 검토 전
        초안입니다.
      </p>
    </section>
  );
}

function StepHeading({
  children,
  headingRef,
}: {
  children: ReactNode;
  headingRef: Ref<HTMLHeadingElement>;
}) {
  return (
    <h3 ref={headingRef} tabIndex={-1} className="step-heading">
      {children}
    </h3>
  );
}

function requirementText(meta: FieldMetadata): string {
  return {
    required: "초안 생성 필수",
    one_or_more: "1개 이상 필수",
    conditional: "유형별 필수",
    optional: "선택 입력",
  }[meta.requirement];
}

function FieldGuide({
  meta,
  requirement,
  error,
  children,
}: {
  meta: FieldMetadata;
  requirement?: string | undefined;
  error?: string | undefined;
  children: (context: {
    id: string;
    describedBy: string;
    invalid: boolean;
  }) => ReactNode;
}) {
  const descriptionId = `${meta.id}-description`;
  const exampleId = `${meta.id}-example`;
  const requirementId = `${meta.id}-requirement`;
  const cautionId = `${meta.id}-caution`;
  const errorId = `${meta.id}-error`;
  const describedBy = [
    descriptionId,
    requirementId,
    exampleId,
    meta.caution ? cautionId : null,
    error ? errorId : null,
  ]
    .filter(Boolean)
    .join(" ");
  const badge = requirement ?? requirementText(meta);
  const requiredBadge = !badge.includes("선택") && !badge.includes("결정");
  return (
    <div className={`field-group${error ? " field-invalid" : ""}`}>
      <div className="field-label-row">
        <label htmlFor={meta.id}>{meta.label}</label>
        <span
          id={requirementId}
          className={`requirement-badge ${requiredBadge ? "required" : "optional"}`}
        >
          {badge}
        </span>
      </div>
      <p id={descriptionId} className="field-description">
        {meta.description}
      </p>
      <p id={exampleId} className="field-example">
        <strong>합성 예시</strong> {meta.example}
      </p>
      {meta.caution && (
        <p id={cautionId} className="field-caution">
          {meta.caution}
        </p>
      )}
      {children({ id: meta.id, describedBy, invalid: Boolean(error) })}
      {error && (
        <p id={errorId} className="inline-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

function Field({
  meta,
  requirement,
  value,
  onChange,
  maxLength,
  error,
  inputMode,
  spellCheck,
}: {
  meta: FieldMetadata;
  requirement?: string | undefined;
  value: string;
  onChange: (value: string) => void;
  maxLength: number;
  error?: string | undefined;
  inputMode?: "decimal" | undefined;
  spellCheck?: boolean | undefined;
}) {
  return (
    <FieldGuide meta={meta} requirement={requirement} error={error}>
      {({ id, describedBy, invalid }) => (
        <>
          <input
            id={id}
            value={value}
            maxLength={maxLength}
            placeholder={meta.example}
            aria-describedby={describedBy}
            aria-invalid={invalid || undefined}
            inputMode={inputMode}
            spellCheck={spellCheck}
            onChange={(event) => onChange(event.target.value)}
          />
          <span className="character-count">
            {value.length}/{maxLength}자
          </span>
        </>
      )}
    </FieldGuide>
  );
}

function Area({
  meta,
  value,
  onChange,
  rows = 4,
  maxLength = INPUT_LIMITS.text,
  error,
}: {
  meta: FieldMetadata;
  value: string;
  onChange: (value: string) => void;
  rows?: number | undefined;
  maxLength?: number | undefined;
  error?: string | undefined;
}) {
  return (
    <FieldGuide meta={meta} error={error}>
      {({ id, describedBy, invalid }) => (
        <>
          <textarea
            id={id}
            value={value}
            maxLength={maxLength}
            rows={rows}
            placeholder={meta.example}
            aria-describedby={describedBy}
            aria-invalid={invalid || undefined}
            onChange={(event) => onChange(event.target.value)}
          />
          <span className="character-count">
            {value.length}/{maxLength}자
          </span>
        </>
      )}
    </FieldGuide>
  );
}

function sectionLabel(
  section: GenerationResult["draft"]["blocks"][number]["section"],
): string {
  return {
    invention_title: "발명의 명칭",
    technical_field: "기술분야",
    background: "배경기술",
    problem: "해결하려는 과제",
    solution: "과제의 해결수단",
    effects: "발명의 효과",
    examples: "실시예 초안",
    claims: "청구항 초안용 근거 골격(법률 문장화 전)",
  }[section];
}
