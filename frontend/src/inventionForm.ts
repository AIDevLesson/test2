import type { InventionInput, InventionType, PerformanceMetric } from "./cases";

export const INPUT_LIMITS = {
  shortText: 500,
  text: 20_000,
  smiles: 10_000,
  collection: 100,
  decimalDigits: 40,
  decimalPlaces: 20,
} as const;

export type GuidedFieldKey =
  | "invention_title"
  | "invention_type"
  | "technical_field"
  | "invention_idea"
  | "problem"
  | "solution"
  | "inventive_features"
  | "representative_smiles"
  | "background"
  | "synthesis_route"
  | "expected_effects";

export interface FieldMetadata {
  key: GuidedFieldKey;
  id: string;
  step: number;
  label: string;
  requirement: "required" | "one_or_more" | "conditional" | "optional";
  description: string;
  example: string;
  caution?: string;
}

export interface RequiredFieldStatus {
  key: GuidedFieldKey;
  label: string;
  step: number;
  complete: boolean;
}

export interface QualityRisk {
  id: string;
  severity: "warning" | "notice";
  title: string;
  detail: string;
  step: number;
  fieldKey: GuidedFieldKey;
}

export const FIELD_META: Record<GuidedFieldKey, FieldMetadata> = {
  invention_title: {
    key: "invention_title",
    id: "invention-title",
    step: 0,
    label: "발명의 명칭",
    requirement: "optional",
    description:
      "작업 중 사용할 임시 제목입니다. 비워두면 발명 아이디어가 임시 제목으로 사용됩니다.",
    example: "헤테로고리 호스트 재료를 포함하는 유기발광소자",
  },
  invention_type: {
    key: "invention_type",
    id: "invention-type",
    step: 0,
    label: "발명 유형",
    requirement: "required",
    description:
      "이번 초안에서 가장 먼저 보호하려는 대상을 하나 선택하세요. 유형에 따라 대표 구조 필수 조건이 달라집니다.",
    example: "여러 재료의 조합이 핵심이면 ‘조성물’",
  },
  technical_field: {
    key: "technical_field",
    id: "technical-field",
    step: 1,
    label: "기술분야",
    requirement: "required",
    description:
      "발명이 속하는 OLED 기술 범위를 1~2문장으로 작성하세요. 해결수단이나 효과는 여기서 설명하지 않습니다.",
    example: "본 발명은 유기발광소자의 발광층용 호스트 재료에 관한 것이다.",
  },
  invention_idea: {
    key: "invention_idea",
    id: "invention-idea",
    step: 1,
    label: "발명 아이디어 요약",
    requirement: "required",
    description:
      "무엇을 새롭게 구성하거나 변경했는지 2~4문장으로 요약하세요. 확인하지 않은 효과나 선행기술 판단은 제외합니다.",
    example:
      "정공 수송성 제1 호스트와 전자 수송성 제2 호스트를 하나의 발광층에 함께 적용한다.",
  },
  problem: {
    key: "problem",
    id: "technical-problem",
    step: 1,
    label: "해결하려는 기술적 과제",
    requirement: "required",
    description:
      "기존 방식에서 해결하려는 한계 또는 기술적 문제만 작성하세요. 아직 확인하지 않은 원인이나 수치는 단정하지 않습니다.",
    example: "발광층 내 정공과 전자의 전달 균형을 조절할 필요가 있다.",
  },
  solution: {
    key: "solution",
    id: "core-solution",
    step: 1,
    label: "과제의 해결수단",
    requirement: "required",
    description:
      "독립항의 뼈대가 되도록 보호 대상, 필수 구성요소, 구성요소 사이의 관계를 빠짐없이 작성하세요.",
    example:
      "제1 전극, 제2 전극 및 두 전극 사이에 배치되고 제1 호스트·제2 호스트·발광 도펀트를 포함하는 발광층을 포함하는 유기발광소자",
    caution: "기대 효과, 희망사항 또는 확인되지 않은 성능 수치는 넣지 마세요.",
  },
  inventive_features: {
    key: "inventive_features",
    id: "inventive-features",
    step: 1,
    label: "핵심 발명 특징",
    requirement: "one_or_more",
    description:
      "종속항 근거로 남기고 싶은 추가 구성 또는 관계를 한 줄에 하나씩 작성하세요. 사건에는 100개까지 저장할 수 있지만 현재 청구항 근거 골격 생성은 29개까지 가능합니다.",
    example:
      "제1 호스트가 정공 수송 특성을 갖고 제2 호스트가 전자 수송 특성을 갖는 것",
    caution:
      "각 줄은 하나의 독립된 사실로 작성하고 ‘성능이 우수함’처럼 근거가 필요한 효과만 적지 마세요.",
  },
  representative_smiles: {
    key: "representative_smiles",
    id: "representative-smiles",
    step: 2,
    label: "대표 구조 SMILES",
    requirement: "conditional",
    description:
      "사용자가 제공하는 대표 분자구조를 SMILES로 입력하세요. 신규 화합물·치환기 범위에서는 검증된 구조가 독립항 근거 골격에 포함됩니다. 조성물·성능 개선에서는 명세서의 제공 구조로만 표시되고 청구항 근거 골격에서는 제외됩니다.",
    example: "합성 검증용 예시: CCO",
    caution:
      "SMILES 파싱 성공은 합성 가능성, 안정성, OLED 성능 또는 특허성을 보장하지 않습니다.",
  },
  background: {
    key: "background",
    id: "confirmed-background",
    step: 2,
    label: "확인한 배경기술",
    requirement: "optional",
    description:
      "직접 확인한 공개정보와 현재 기술의 한계를 작성하세요. PatentPilot은 외부 선행기술 검색을 수행하지 않습니다.",
    example:
      "단일 호스트 발광층에서는 전하 수송 균형을 별도로 조절하기 어렵다.",
    caution:
      "출처를 확인하지 않은 특허번호, 논문 또는 법률 판단은 입력하지 마세요.",
  },
  synthesis_route: {
    key: "synthesis_route",
    id: "performed-synthesis",
    step: 2,
    label: "실제로 수행·확인한 합성 또는 제조 절차",
    requirement: "optional",
    description:
      "실제로 수행했거나 기록으로 확인한 절차만 작성하세요. 이 내용은 실시예의 수행 사실 근거로 사용됩니다.",
    example: "확인된 출발물질, 반응 순서, 정제 방법과 조건을 기록",
    caution:
      "계획·추정 경로는 현재 입력하지 마세요. 계획 경로를 구분하는 기능은 후속 범위입니다.",
  },
  expected_effects: {
    key: "expected_effects",
    id: "expected-effects",
    step: 3,
    label: "예상 효과",
    requirement: "optional",
    description:
      "구성으로부터 기대하는 정성적 효과를 작성하세요. 실측하지 않았다면 ‘기대됨’ 또는 ‘예상됨’이라고 명시하세요.",
    example: "발광층 내 전하 전달 균형을 조절할 수 있을 것으로 예상됨",
    caution: "실제 수치와 측정 결과는 아래 ‘확인된 정량 성능’에만 입력하세요.",
  },
};

export const INVENTION_TYPE_LABELS: Record<InventionType, string> = {
  new_compound: "신규 화합물",
  substituent_scope: "치환기 범위",
  composition: "조성물",
  performance_improvement: "성능 개선",
};

export const INVENTION_TYPE_DESCRIPTIONS: Record<InventionType, string> = {
  new_compound:
    "새로운 개별 화합물 자체가 핵심입니다. 검증된 대표 SMILES가 초안 생성에 필요합니다.",
  substituent_scope:
    "공통 골격과 치환기 범위가 핵심입니다. 검증된 대표 SMILES가 초안 생성에 필요합니다.",
  composition:
    "둘 이상의 재료 조합이나 함량·배치 관계가 핵심입니다. 구조 입력은 선택이지만 입력하면 유효해야 합니다.",
  performance_improvement:
    "구조 또는 소자 구성에 따른 확인된 성능 변화가 핵심입니다. 구조 입력은 선택이지만 입력하면 유효해야 합니다.",
};

export const PERFORMANCE_METRIC_LABELS: Record<PerformanceMetric, string> = {
  efficiency: "효율",
  color_coordinate_x: "색좌표 x",
  color_coordinate_y: "색좌표 y",
  driving_voltage: "구동전압",
  lifetime: "수명",
  yield: "수율",
  nmr: "NMR",
  mass_spectrometry: "질량분석",
  other: "기타(기존 입력)",
};

export function structureIsRequired(type: InventionType | null): boolean {
  return type === "new_compound" || type === "substituent_scope";
}

function hasText(value: string | null): boolean {
  return value !== null && value.trim().length > 0;
}

export function requiredFieldStatuses(
  inputs: InventionInput,
): RequiredFieldStatus[] {
  const statuses: RequiredFieldStatus[] = [
    {
      key: "invention_type",
      label: FIELD_META.invention_type.label,
      step: FIELD_META.invention_type.step,
      complete: inputs.invention_type !== null,
    },
    {
      key: "technical_field",
      label: FIELD_META.technical_field.label,
      step: FIELD_META.technical_field.step,
      complete: hasText(inputs.technical_field),
    },
    {
      key: "invention_idea",
      label: FIELD_META.invention_idea.label,
      step: FIELD_META.invention_idea.step,
      complete: hasText(inputs.invention_idea),
    },
    {
      key: "problem",
      label: FIELD_META.problem.label,
      step: FIELD_META.problem.step,
      complete: hasText(inputs.problem),
    },
    {
      key: "solution",
      label: FIELD_META.solution.label,
      step: FIELD_META.solution.step,
      complete: hasText(inputs.solution),
    },
    {
      key: "inventive_features",
      label: FIELD_META.inventive_features.label,
      step: FIELD_META.inventive_features.step,
      complete: inputs.inventive_features.some(
        (value) => value.trim().length > 0,
      ),
    },
  ];
  if (structureIsRequired(inputs.invention_type)) {
    statuses.push({
      key: "representative_smiles",
      label: FIELD_META.representative_smiles.label,
      step: FIELD_META.representative_smiles.step,
      complete: hasText(inputs.structure?.smiles ?? null),
    });
  }
  return statuses;
}

export function fieldMetadataFromPath(
  fieldPath: string,
): FieldMetadata | undefined {
  const finalSegment = fieldPath.split("/").filter(Boolean).at(-1);
  const normalized =
    finalSegment === "structure" ? "representative_smiles" : finalSegment;
  return normalized && normalized in FIELD_META
    ? FIELD_META[normalized as GuidedFieldKey]
    : undefined;
}

export function hasMeaningfulInput(inputs: InventionInput): boolean {
  return (
    inputs.invention_type !== null ||
    hasText(inputs.invention_title) ||
    hasText(inputs.technical_field) ||
    hasText(inputs.invention_idea) ||
    hasText(inputs.problem) ||
    hasText(inputs.solution) ||
    inputs.inventive_features.some((value) => value.trim().length > 0) ||
    hasText(inputs.structure?.smiles ?? null) ||
    hasText(inputs.background) ||
    hasText(inputs.synthesis_route) ||
    hasText(inputs.expected_effects) ||
    inputs.performance_data.length > 0
  );
}

export function isDecimalText(value: string): boolean {
  return /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(value.trim());
}

export function decimalContractError(value: string): string | undefined {
  const clean = value.trim();
  if (!isDecimalText(clean)) {
    return "설명이나 단위를 제외한 숫자 형식으로 입력해 주세요.";
  }
  const match = clean.match(/^[+-]?(\d*)(?:\.(\d*))?(?:[eE]([+-]?\d+))?$/);
  if (!match) return "숫자 형식을 확인해 주세요.";
  const integer = match[1] ?? "";
  const fraction = match[2] ?? "";
  const exponent = Number(match[3] ?? "0");
  if (!Number.isSafeInteger(exponent)) {
    return `전체 유효 숫자는 ${INPUT_LIMITS.decimalDigits}자리 이하여야 합니다.`;
  }
  const coefficientDigits =
    `${integer}${fraction}`.replace(/^0+/, "").length || 1;
  const totalDigits =
    coefficientDigits + Math.max(exponent - fraction.length, 0);
  const decimalPlaces = Math.max(fraction.length - exponent, 0);
  if (totalDigits > INPUT_LIMITS.decimalDigits) {
    return `전체 유효 숫자는 ${INPUT_LIMITS.decimalDigits}자리 이하여야 합니다.`;
  }
  if (decimalPlaces > INPUT_LIMITS.decimalPlaces) {
    return `소수점 이하는 ${INPUT_LIMITS.decimalPlaces}자리 이하여야 합니다.`;
  }
  return undefined;
}

export function buildQualityRisks(inputs: InventionInput): QualityRisk[] {
  const risks: QualityRisk[] = [];
  if (!hasText(inputs.invention_title)) {
    risks.push({
      id: "missing-title",
      severity: "warning",
      title: "발명의 명칭이 비어 있습니다.",
      detail: "현재 mock 초안은 발명 아이디어를 임시 제목으로 사용합니다.",
      step: 0,
      fieldKey: "invention_title",
    });
  }
  if (!hasText(inputs.background)) {
    risks.push({
      id: "missing-background",
      severity: "warning",
      title: "배경기술 근거가 비어 있습니다.",
      detail:
        "배경기술 절은 입력 필요로 남습니다. 외부 선행기술 조사는 별도로 수행되지 않습니다.",
      step: 2,
      fieldKey: "background",
    });
  }
  if (!hasText(inputs.synthesis_route)) {
    risks.push({
      id: "missing-synthesis",
      severity: "warning",
      title: "확인된 합성·제조 절차가 없습니다.",
      detail:
        "실시예 초안은 입력 필요로 남으며 계획 경로를 임의 생성하지 않습니다.",
      step: 2,
      fieldKey: "synthesis_route",
    });
  }
  if (
    !hasText(inputs.expected_effects) &&
    inputs.performance_data.length === 0
  ) {
    risks.push({
      id: "missing-effects",
      severity: "warning",
      title: "효과 근거가 비어 있습니다.",
      detail:
        "발명의 효과 절은 입력 필요로 남고 성능 우월성을 주장하지 않습니다.",
      step: 3,
      fieldKey: "expected_effects",
    });
  }

  const normalizedFeatures = inputs.inventive_features
    .map((feature) => feature.trim())
    .filter(Boolean);
  if (new Set(normalizedFeatures).size !== normalizedFeatures.length) {
    risks.push({
      id: "duplicate-features",
      severity: "warning",
      title: "중복된 핵심 발명 특징이 있습니다.",
      detail: "동일한 종속항 초안이 반복될 수 있으므로 각 줄을 구분해 주세요.",
      step: 1,
      fieldKey: "inventive_features",
    });
  }

  if (
    inputs.performance_data.some(
      (datum) => !datum.sample_label || !datum.measurement_conditions,
    )
  ) {
    risks.push({
      id: "performance-context",
      severity: "warning",
      title: "일부 성능값의 시료 또는 측정 조건이 비어 있습니다.",
      detail:
        "값 자체는 사용자 입력으로 유지되지만 비교·재현 맥락이 부족하므로 검토가 필요합니다.",
      step: 3,
      fieldKey: "expected_effects",
    });
  }
  if (inputs.performance_data.length === 0) {
    risks.push({
      id: "no-performance-data",
      severity: "notice",
      title: "확인된 정량 성능값이 없습니다.",
      detail: "효율·전압·수명 등의 수치를 초안에 생성하지 않습니다.",
      step: 3,
      fieldKey: "expected_effects",
    });
  }
  return risks;
}
