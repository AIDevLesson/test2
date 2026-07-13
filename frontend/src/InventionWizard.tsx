import { useEffect, useState } from "react";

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
import { KetcherEditor } from "./KetcherEditor";

const steps = ["발명 개요", "핵심 발명", "구조·합성", "효과·성능", "검토·저장"];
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

export function InventionWizard() {
  const [step, setStep] = useState(0);
  const [inputs, setInputs] = useState<InventionInput>(emptyInput);
  const [saved, setSaved] = useState<CaseDetail | null>(null);
  const [recent, setRecent] = useState<CaseSummary[]>([]);
  const [notice, setNotice] = useState("");
  const [generation, setGeneration] = useState<GenerationResult | null>(null);
  const [artifact, setArtifact] = useState<DocxArtifact | null>(null);
  const [busy, setBusy] = useState(false);
  const [performanceDraft, setPerformanceDraft] = useState({
    metric: "efficiency" as PerformanceMetric,
    value: "",
    unit: "%",
    sampleLabel: "",
    conditions: "",
  });

  useEffect(() => {
    const controller = new AbortController();
    void listCases(controller.signal)
      .then(setRecent)
      .catch(() => setRecent([]));
    return () => controller.abort();
  }, []);

  useEffect(() => {
    setGeneration(null);
    setArtifact(null);
  }, [inputs]);

  const hasUnsavedChanges =
    saved === null ||
    JSON.stringify(normalized(inputs)) !==
      JSON.stringify(saved.latest_snapshot.inputs);

  function text(name: keyof InventionInput, value: string) {
    setInputs((current) => ({
      ...current,
      [name]: value === "" ? null : value,
    }));
  }

  async function persist() {
    setBusy(true);
    setNotice("");
    try {
      const detail = await saveCase(
        normalized(inputs),
        saved
          ? { caseId: saved.case.case_id, version: saved.case.version }
          : undefined,
      );
      setSaved(detail);
      setGeneration(null);
      setArtifact(null);
      setInputs(detail.latest_snapshot.inputs);
      setNotice("로컬에 저장했습니다.");
      setRecent((items) => [
        detail.case,
        ...items.filter((item) => item.case_id !== detail.case.case_id),
      ]);
    } catch (error) {
      setNotice(
        error instanceof Error && error.message === "conflict"
          ? "다른 변경이 먼저 저장되었습니다. 사건을 다시 불러온 뒤 확인해 주세요."
          : "저장하지 못했습니다. 로컬 backend 상태를 확인해 주세요.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function resume(caseId: string) {
    if (!caseId) return;
    setBusy(true);
    try {
      const detail = await getCase(caseId);
      setSaved(detail);
      setGeneration(null);
      setArtifact(null);
      setInputs(detail.latest_snapshot.inputs);
      setStep(0);
      setNotice("저장된 사건을 불러왔습니다.");
    } catch {
      setNotice("사건을 불러오지 못했습니다.");
    } finally {
      setBusy(false);
    }
  }

  function addPerformance() {
    if (!performanceDraft.value.trim() || !performanceDraft.unit.trim()) {
      setNotice("성능값과 단위를 모두 입력해 주세요.");
      return;
    }
    setInputs((current) => ({
      ...current,
      performance_data: [
        ...current.performance_data,
        {
          metric: performanceDraft.metric,
          value: performanceDraft.value.trim(),
          unit: performanceDraft.unit.trim(),
          ...(optional(performanceDraft.sampleLabel)
            ? { sample_label: performanceDraft.sampleLabel.trim() }
            : {}),
          ...(optional(performanceDraft.conditions)
            ? { measurement_conditions: performanceDraft.conditions.trim() }
            : {}),
        },
      ],
    }));
    setPerformanceDraft({
      metric: "efficiency",
      value: "",
      unit: "%",
      sampleLabel: "",
      conditions: "",
    });
    setNotice("사용자가 입력한 성능값을 목록에 추가했습니다.");
  }

  async function generate() {
    if (!saved?.readiness.can_generate || hasUnsavedChanges) {
      setNotice("초안 생성 전에 필수 입력과 구조 검증 결과를 확인해 주세요.");
      return;
    }
    setBusy(true);
    setNotice("");
    try {
      const result = await generateDraft(
        saved.case.case_id,
        saved.case.version,
      );
      setGeneration(result);
      setArtifact(null);
      setNotice("입력 근거를 검증한 mock 초안을 만들었습니다.");
    } catch {
      setNotice("안전 검증을 통과한 초안을 만들지 못했습니다.");
    } finally {
      setBusy(false);
    }
  }

  async function exportDocx() {
    if (!generation) return;
    setBusy(true);
    setNotice("");
    try {
      const result = await createDocx(generation.run_id);
      setArtifact(result);
      setNotice("검증된 DOCX를 로컬에 생성했습니다.");
    } catch {
      setNotice("검증된 DOCX를 생성하지 못했습니다.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel wizard" aria-labelledby="wizard-title">
      <div className="panel-heading">
        <div>
          <p className="section-label">INVENTION WIZARD</p>
          <h2 id="wizard-title">발명정보 단계별 입력</h2>
        </div>
        <button
          type="button"
          className="secondary"
          disabled={busy}
          onClick={() => void persist()}
        >
          임시 저장
        </button>
      </div>
      <div className="resume-row">
        <label htmlFor="recent-case">저장된 사건 재개</label>
        <select
          id="recent-case"
          defaultValue=""
          disabled={busy}
          onChange={(event) => void resume(event.target.value)}
        >
          <option value="">사건을 선택하세요</option>
          {recent.map((item) => (
            <option key={item.case_id} value={item.case_id}>
              {item.invention_title ?? "제목 미입력"}
            </option>
          ))}
        </select>
      </div>
      <ol className="stepper" aria-label="입력 단계">
        {steps.map((label, index) => (
          <li
            key={label}
            className={index === step ? "active" : index < step ? "done" : ""}
          >
            <span>{index + 1}</span>
            {label}
          </li>
        ))}
      </ol>

      <div className="step-panel">
        {step === 0 && (
          <>
            <h3>발명 개요</h3>
            <p className="help">
              대한민국·한국어·등록 가능성 우선 전략으로 고정됩니다.
            </p>
            <Field
              label="발명의 명칭"
              value={inputs.invention_title ?? ""}
              onChange={(v) => text("invention_title", v)}
              maxLength={500}
            />
            <label>
              발명 유형
              <select
                value={inputs.invention_type ?? ""}
                onChange={(e) =>
                  setInputs((v) => ({
                    ...v,
                    invention_type: e.target.value
                      ? (e.target.value as InventionInput["invention_type"])
                      : null,
                  }))
                }
              >
                <option value="">선택하지 않음</option>
                <option value="new_compound">신규 화합물</option>
                <option value="substituent_scope">치환기 범위</option>
                <option value="composition">조성물</option>
                <option value="performance_improvement">성능 개선</option>
              </select>
            </label>
          </>
        )}
        {step === 1 && (
          <>
            <h3>핵심 발명</h3>
            <Area
              label="기술분야"
              value={inputs.technical_field ?? ""}
              onChange={(v) => text("technical_field", v)}
            />
            <Area
              label="발명 아이디어"
              value={inputs.invention_idea ?? ""}
              onChange={(v) => text("invention_idea", v)}
            />
            <Area
              label="해결하려는 과제"
              value={inputs.problem ?? ""}
              onChange={(v) => text("problem", v)}
            />
            <Area
              label="해결수단"
              value={inputs.solution ?? ""}
              onChange={(v) => text("solution", v)}
            />
            <Area
              label="발명의 특징 (한 줄에 하나)"
              value={inputs.inventive_features.join("\n")}
              onChange={(v) =>
                setInputs((c) => ({
                  ...c,
                  inventive_features: v
                    .split("\n")
                    .map((x) => x.trim())
                    .filter(Boolean),
                }))
              }
            />
          </>
        )}
        {step === 2 && (
          <>
            <h3>구조·합성</h3>
            <p className="help">
              구조는 선택사항입니다. 편집기 또는 SMILES 직접 입력 중 하나를
              사용할 수 있습니다.
            </p>
            <KetcherEditor
              onSmiles={(smiles) =>
                setInputs((c) => ({
                  ...c,
                  structure: optional(smiles)
                    ? { smiles: smiles.trim() }
                    : null,
                }))
              }
            />
            <Field
              label="대표 구조 SMILES"
              value={inputs.structure?.smiles ?? ""}
              onChange={(v) =>
                setInputs((c) => ({
                  ...c,
                  structure: v === "" ? null : { smiles: v },
                }))
              }
              maxLength={2048}
            />
            <Area
              label="배경기술 (사용자 제공 정보만)"
              value={inputs.background ?? ""}
              onChange={(v) => text("background", v)}
            />
            <Area
              label="합성 경로"
              value={inputs.synthesis_route ?? ""}
              onChange={(v) => text("synthesis_route", v)}
            />
          </>
        )}
        {step === 3 && (
          <>
            <h3>효과·성능</h3>
            <p className="help">
              실제로 확인한 정보만 입력하세요. 수치나 실험 결과를 자동 생성하지
              않습니다.
            </p>
            <Area
              label="기대 효과"
              value={inputs.expected_effects ?? ""}
              onChange={(v) => text("expected_effects", v)}
            />
            <fieldset className="performance-form">
              <legend>확인된 정량 성능 (선택)</legend>
              <label>
                항목
                <select
                  value={performanceDraft.metric}
                  onChange={(event) => {
                    const metric = event.target.value as PerformanceMetric;
                    setPerformanceDraft((current) => ({
                      ...current,
                      metric,
                      unit: metricUnits[metric][0] ?? "",
                    }));
                  }}
                >
                  <option value="efficiency">효율</option>
                  <option value="color_coordinate_x">색좌표 x</option>
                  <option value="color_coordinate_y">색좌표 y</option>
                  <option value="driving_voltage">구동전압</option>
                  <option value="lifetime">수명</option>
                  <option value="yield">수율</option>
                  <option value="nmr">NMR</option>
                  <option value="mass_spectrometry">질량분석</option>
                  <option value="other">기타</option>
                </select>
              </label>
              <Field
                label="사용자가 확인한 값"
                value={performanceDraft.value}
                onChange={(value) =>
                  setPerformanceDraft((current) => ({ ...current, value }))
                }
                maxLength={80}
              />
              {metricUnits[performanceDraft.metric].length > 0 ? (
                <label>
                  단위
                  <select
                    value={performanceDraft.unit}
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
                </label>
              ) : (
                <Field
                  label="단위"
                  value={performanceDraft.unit}
                  onChange={(unit) =>
                    setPerformanceDraft((current) => ({ ...current, unit }))
                  }
                  maxLength={500}
                />
              )}
              <Field
                label="시료 표기 (선택)"
                value={performanceDraft.sampleLabel}
                onChange={(sampleLabel) =>
                  setPerformanceDraft((current) => ({
                    ...current,
                    sampleLabel,
                  }))
                }
                maxLength={500}
              />
              <Area
                label="측정 조건 (선택)"
                value={performanceDraft.conditions}
                onChange={(conditions) =>
                  setPerformanceDraft((current) => ({ ...current, conditions }))
                }
              />
              <button
                type="button"
                className="secondary"
                onClick={addPerformance}
              >
                성능값 추가
              </button>
            </fieldset>
            {inputs.performance_data.length > 0 && (
              <ul className="performance-list">
                {inputs.performance_data.map((datum, index) => (
                  <li key={`${datum.metric}-${index}`}>
                    <span>
                      {datum.metric}: {datum.value} {datum.unit}
                    </span>
                    <button
                      type="button"
                      className="secondary"
                      onClick={() =>
                        setInputs((current) => ({
                          ...current,
                          performance_data: current.performance_data.filter(
                            (_, itemIndex) => itemIndex !== index,
                          ),
                        }))
                      }
                    >
                      삭제
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
        {step === 4 && (
          <>
            <h3>검토·저장</h3>
            <dl className="review-grid">
              <div>
                <dt>발명의 명칭</dt>
                <dd>{inputs.invention_title ?? "미입력"}</dd>
              </div>
              <div>
                <dt>발명 유형</dt>
                <dd>{inputs.invention_type ?? "미입력"}</dd>
              </div>
              <div>
                <dt>대표 구조</dt>
                <dd>{inputs.structure?.smiles ?? "미입력"}</dd>
              </div>
            </dl>
            {saved && (
              <div
                className={
                  saved.readiness.can_generate ? "ready-box" : "finding-box"
                }
              >
                <strong>
                  {saved.readiness.can_generate
                    ? "초안 생성 준비 완료"
                    : "추가 확인이 필요합니다"}
                </strong>
                <ul>
                  {saved.readiness.findings.map((finding) => (
                    <li key={`${finding.rule_id}-${finding.field_path}`}>
                      {finding.safe_message}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {saved?.readiness.can_generate && hasUnsavedChanges && (
              <p className="finding-box">
                입력이 변경되었습니다. 현재 내용을 저장한 뒤 초안을 생성해
                주세요.
              </p>
            )}
            <button
              type="button"
              disabled={busy}
              onClick={() => void persist()}
            >
              {busy ? "저장 중…" : "검토 내용 로컬 저장"}
            </button>
            {saved?.readiness.can_generate && !hasUnsavedChanges && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void generate()}
              >
                {busy ? "처리 중…" : "근거 기반 초안 생성"}
              </button>
            )}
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
                  <h4>청구항 초안</h4>
                  <ol>
                    {generation.draft.claims.map((claim) => (
                      <li key={claim.number}>
                        {claim.parent_number
                          ? `청구항 ${claim.parent_number}에 있어서, `
                          : ""}
                        {claim.text}
                      </li>
                    ))}
                  </ol>
                </article>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void exportDocx()}
                >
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
      {notice && (
        <p className="save-notice" role="status">
          {notice}
        </p>
      )}
      <div className="wizard-actions">
        <button
          type="button"
          className="secondary"
          disabled={step === 0}
          onClick={() => setStep((v) => v - 1)}
        >
          이전
        </button>
        <button
          type="button"
          disabled={step === steps.length - 1}
          onClick={() => setStep((v) => v + 1)}
        >
          다음
        </button>
      </div>
      <p className="prior-art-notice">
        외부 선행기술 조사는 수행하지 않습니다. 입력 내용과 결과는 법률 검토 전
        초안입니다.
      </p>
    </section>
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
    claims: "청구항 초안",
  }[section];
}

function Field({
  label,
  value,
  onChange,
  maxLength,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  maxLength: number;
}) {
  return (
    <label>
      {label}
      <input
        value={value}
        maxLength={maxLength}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}
function Area({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label>
      {label}
      <textarea
        value={value}
        maxLength={10000}
        rows={4}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}
