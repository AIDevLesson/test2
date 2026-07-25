export type InventionType =
  | "new_compound"
  | "substituent_scope"
  | "composition"
  | "performance_improvement";

export type PerformanceMetric =
  | "efficiency"
  | "color_coordinate_x"
  | "color_coordinate_y"
  | "driving_voltage"
  | "lifetime"
  | "yield"
  | "nmr"
  | "mass_spectrometry"
  | "other";

export interface PerformanceDatumInput {
  metric: PerformanceMetric;
  value: string;
  unit: string;
  sample_label?: string;
  measurement_conditions?: string;
}

export interface InventionInput {
  invention_title: string | null;
  invention_type: InventionType | null;
  technical_field: string | null;
  invention_idea: string | null;
  problem: string | null;
  solution: string | null;
  inventive_features: string[];
  structure: { smiles: string } | null;
  background: string | null;
  synthesis_route: string | null;
  expected_effects: string | null;
  performance_data: PerformanceDatumInput[];
}

export interface Finding {
  rule_id: string;
  severity: "critical" | "high" | "medium" | "low";
  field_path: string;
  code: string;
  safe_message: string;
  dispositions: ("user_confirmation_required" | "generation_blocked")[];
}

export interface CaseSummary {
  case_id: string;
  version: number;
  status: "draft" | "ready";
  invention_title: string | null;
  updated_at: string;
}

export interface CaseDetail {
  case: CaseSummary;
  latest_snapshot: {
    snapshot_id: string;
    case_version: number;
    inputs: InventionInput;
    created_at: string;
  };
  readiness: { can_generate: boolean; findings: Finding[] };
}

export interface DraftBlock {
  section:
    | "invention_title"
    | "technical_field"
    | "background"
    | "problem"
    | "solution"
    | "effects"
    | "examples"
    | "claims";
  content: string;
}

export interface DraftClaim {
  number: number;
  parent_number: number | null;
  text: string;
}

export interface GenerationResult {
  run_id: string;
  case_id: string;
  snapshot_id: string;
  case_version: number;
  provider: "mock";
  status: "validated" | "exported";
  created_at: string;
  updated_at: string;
  draft: {
    blocks: DraftBlock[];
    claims: DraftClaim[];
    review_required: true;
    prior_art_status: "not_searched";
  };
}

export interface DocxArtifact {
  artifact_id: string;
  run_id: string;
  status: "completed";
  sha256: string;
  download_path: string;
}

const requestOptions = {
  cache: "no-store" as const,
  credentials: "same-origin" as const,
  headers: { "Content-Type": "application/json" },
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isUuid(value: unknown): value is string {
  return (
    typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f-]{27}$/i.test(value)
  );
}

function hasExactKeys(value: Record<string, unknown>, keys: string[]): boolean {
  return Object.keys(value).sort().join(",") === [...keys].sort().join(",");
}

function isNullableString(value: unknown): value is string | null {
  return value === null || typeof value === "string";
}

function parseInputs(value: unknown): InventionInput {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "invention_title",
      "invention_type",
      "technical_field",
      "invention_idea",
      "problem",
      "solution",
      "inventive_features",
      "structure",
      "background",
      "synthesis_route",
      "expected_effects",
      "performance_data",
    ])
  )
    throw new Error("invalid_response");
  const textFields = [
    "invention_title",
    "technical_field",
    "invention_idea",
    "problem",
    "solution",
    "background",
    "synthesis_route",
    "expected_effects",
  ] as const;
  const inventionTypes = [
    "new_compound",
    "substituent_scope",
    "composition",
    "performance_improvement",
  ];
  if (
    !textFields.every((field) => isNullableString(value[field])) ||
    (value.invention_type !== null &&
      !inventionTypes.includes(String(value.invention_type))) ||
    !Array.isArray(value.inventive_features) ||
    !value.inventive_features.every((item) => typeof item === "string") ||
    !Array.isArray(value.performance_data)
  )
    throw new Error("invalid_response");
  if (
    value.structure !== null &&
    (!isRecord(value.structure) ||
      !hasExactKeys(value.structure, ["smiles"]) ||
      typeof value.structure.smiles !== "string")
  )
    throw new Error("invalid_response");
  const metrics = [
    "efficiency",
    "color_coordinate_x",
    "color_coordinate_y",
    "driving_voltage",
    "lifetime",
    "yield",
    "nmr",
    "mass_spectrometry",
    "other",
  ];
  for (const datum of value.performance_data) {
    if (!isRecord(datum)) throw new Error("invalid_response");
    const allowed = [
      "metric",
      "value",
      "unit",
      "sample_label",
      "measurement_conditions",
    ];
    if (
      Object.keys(datum).some((key) => !allowed.includes(key)) ||
      !metrics.includes(String(datum.metric)) ||
      (typeof datum.value !== "string" && typeof datum.value !== "number") ||
      typeof datum.unit !== "string" ||
      ("sample_label" in datum && !isNullableString(datum.sample_label)) ||
      ("measurement_conditions" in datum &&
        !isNullableString(datum.measurement_conditions))
    )
      throw new Error("invalid_response");
  }
  return value as unknown as InventionInput;
}

function parseFindings(value: unknown): Finding[] {
  if (!Array.isArray(value)) throw new Error("invalid_response");
  return value.map((finding) => {
    if (
      !isRecord(finding) ||
      !hasExactKeys(finding, [
        "rule_id",
        "severity",
        "field_path",
        "code",
        "safe_message",
        "dispositions",
      ]) ||
      typeof finding.rule_id !== "string" ||
      !["critical", "high", "medium", "low"].includes(
        String(finding.severity),
      ) ||
      typeof finding.field_path !== "string" ||
      typeof finding.code !== "string" ||
      typeof finding.safe_message !== "string" ||
      !Array.isArray(finding.dispositions) ||
      !finding.dispositions.every(
        (item) =>
          item === "user_confirmation_required" ||
          item === "generation_blocked",
      )
    )
      throw new Error("invalid_response");
    return finding as unknown as Finding;
  });
}

function parseSummary(value: unknown): CaseSummary {
  if (!isRecord(value)) throw new Error("invalid_response");
  const keys = Object.keys(value).sort().join(",");
  if (
    keys !==
      "case_id,created_at,document_language,invention_title,jurisdiction,status,strategy,updated_at,version" ||
    !isUuid(value.case_id) ||
    !Number.isInteger(value.version) ||
    (value.status !== "draft" && value.status !== "ready") ||
    (value.invention_title !== null &&
      typeof value.invention_title !== "string") ||
    value.jurisdiction !== "KR" ||
    value.document_language !== "ko" ||
    value.strategy !== "registrability_first" ||
    typeof value.created_at !== "string" ||
    typeof value.updated_at !== "string"
  ) {
    throw new Error("invalid_response");
  }
  return value as unknown as CaseSummary;
}

function parseDetail(value: unknown): CaseDetail {
  if (
    !isRecord(value) ||
    Object.keys(value).sort().join(",") !== "case,latest_snapshot,readiness"
  ) {
    throw new Error("invalid_response");
  }
  const summary = parseSummary(value.case);
  const snapshot = value.latest_snapshot;
  const readiness = value.readiness;
  if (
    !isRecord(snapshot) ||
    Object.keys(snapshot).sort().join(",") !==
      "case_version,created_at,inputs,snapshot_id" ||
    !isUuid(snapshot.snapshot_id) ||
    snapshot.case_version !== summary.version ||
    typeof snapshot.created_at !== "string" ||
    !isRecord(snapshot.inputs) ||
    !isRecord(readiness) ||
    !hasExactKeys(readiness, ["can_generate", "findings"]) ||
    typeof readiness.can_generate !== "boolean" ||
    !Array.isArray(readiness.findings)
  ) {
    throw new Error("invalid_response");
  }
  return {
    case: summary,
    latest_snapshot: {
      snapshot_id: snapshot.snapshot_id,
      case_version: summary.version,
      inputs: parseInputs(snapshot.inputs),
      created_at: String(snapshot.created_at),
    },
    readiness: {
      can_generate: readiness.can_generate,
      findings: parseFindings(readiness.findings),
    },
  };
}

function parseGeneration(value: unknown): GenerationResult {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "run_id",
      "case_id",
      "snapshot_id",
      "case_version",
      "provider",
      "status",
      "created_at",
      "updated_at",
      "draft",
    ]) ||
    !isUuid(value.run_id) ||
    !isUuid(value.case_id) ||
    !isUuid(value.snapshot_id) ||
    !Number.isInteger(value.case_version) ||
    value.provider !== "mock" ||
    !["validated", "exported"].includes(String(value.status)) ||
    typeof value.created_at !== "string" ||
    typeof value.updated_at !== "string" ||
    !isRecord(value.draft) ||
    !hasExactKeys(value.draft, [
      "blocks",
      "claims",
      "review_required",
      "prior_art_status",
    ]) ||
    value.draft.review_required !== true ||
    value.draft.prior_art_status !== "not_searched" ||
    !Array.isArray(value.draft.blocks) ||
    !Array.isArray(value.draft.claims)
  )
    throw new Error("invalid_response");
  for (const block of value.draft.blocks) {
    if (
      !isRecord(block) ||
      !hasExactKeys(block, ["section", "content"]) ||
      ![
        "invention_title",
        "technical_field",
        "background",
        "problem",
        "solution",
        "effects",
        "examples",
        "claims",
      ].includes(String(block.section)) ||
      typeof block.content !== "string"
    )
      throw new Error("invalid_response");
  }
  for (const claim of value.draft.claims) {
    if (
      !isRecord(claim) ||
      !hasExactKeys(claim, ["number", "parent_number", "text"]) ||
      !Number.isInteger(claim.number) ||
      (claim.parent_number !== null &&
        !Number.isInteger(claim.parent_number)) ||
      typeof claim.text !== "string"
    )
      throw new Error("invalid_response");
  }
  return value as unknown as GenerationResult;
}

function parseArtifact(value: unknown): DocxArtifact {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "artifact_id",
      "run_id",
      "status",
      "sha256",
      "download_path",
    ]) ||
    !isUuid(value.artifact_id) ||
    !isUuid(value.run_id) ||
    value.status !== "completed" ||
    typeof value.sha256 !== "string" ||
    !/^[0-9a-f]{64}$/.test(value.sha256) ||
    value.download_path !== `/api/v1/artifacts/${value.artifact_id}/docx`
  )
    throw new Error("invalid_response");
  return value as unknown as DocxArtifact;
}

async function json(response: Response): Promise<unknown> {
  if (!response.ok) {
    const code =
      response.status === 409
        ? "conflict"
        : response.status === 400 || response.status === 422
          ? "invalid_input"
          : "request_failed";
    throw new Error(code);
  }
  return response.json() as Promise<unknown>;
}

export async function listCases(signal?: AbortSignal): Promise<CaseSummary[]> {
  const init: RequestInit = signal
    ? { ...requestOptions, signal }
    : requestOptions;
  const value = await json(
    await fetch("/api/v1/cases?offset=0&limit=20", init),
  );
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["items", "offset", "limit", "total"]) ||
    !Array.isArray(value.items) ||
    !Number.isInteger(value.offset) ||
    !Number.isInteger(value.limit) ||
    !Number.isInteger(value.total)
  ) {
    throw new Error("invalid_response");
  }
  return value.items.map(parseSummary);
}

export async function getCase(caseId: string): Promise<CaseDetail> {
  const detail = parseDetail(
    await json(await fetch(`/api/v1/cases/${caseId}`, requestOptions)),
  );
  if (detail.case.case_id !== caseId) throw new Error("invalid_response");
  return detail;
}

export async function saveCase(
  inputs: InventionInput,
  current?: { caseId: string; version: number },
): Promise<CaseDetail> {
  const endpoint = current
    ? `/api/v1/cases/${current.caseId}`
    : "/api/v1/cases";
  const body = current
    ? { expected_version: current.version, inputs }
    : { inputs };
  const detail = parseDetail(
    await json(
      await fetch(endpoint, {
        ...requestOptions,
        method: current ? "PATCH" : "POST",
        body: JSON.stringify(body),
      }),
    ),
  );
  if (
    current &&
    (detail.case.case_id !== current.caseId ||
      detail.case.version !== current.version + 1)
  ) {
    throw new Error("invalid_response");
  }
  return detail;
}

export async function generateDraft(
  caseId: string,
  expectedVersion: number,
  expectedSnapshotId: string,
): Promise<GenerationResult> {
  const result = parseGeneration(
    await json(
      await fetch(`/api/v1/cases/${caseId}/generations`, {
        ...requestOptions,
        method: "POST",
        body: JSON.stringify({ expected_version: expectedVersion }),
      }),
    ),
  );
  if (
    result.case_id !== caseId ||
    result.case_version !== expectedVersion ||
    result.snapshot_id !== expectedSnapshotId
  ) {
    throw new Error("invalid_response");
  }
  return result;
}

export async function createDocx(runId: string): Promise<DocxArtifact> {
  const artifact = parseArtifact(
    await json(
      await fetch(`/api/v1/generations/${runId}/artifacts/docx`, {
        ...requestOptions,
        method: "POST",
        body: "{}",
      }),
    ),
  );
  if (artifact.run_id !== runId) throw new Error("invalid_response");
  return artifact;
}
