export interface RuntimeState {
  status: "ready";
  jurisdiction: "KR";
  document_language: "ko";
  ui_language: "ko";
  ai_provider: "mock" | "openai";
  external_ai_enabled: boolean;
  outbound_network_enabled: boolean;
  application_outbound_guard_enabled: true;
  prior_art_status: "not_searched";
}

const expectedKeys: ReadonlyArray<keyof RuntimeState> = [
  "status",
  "jurisdiction",
  "document_language",
  "ui_language",
  "ai_provider",
  "external_ai_enabled",
  "outbound_network_enabled",
  "application_outbound_guard_enabled",
  "prior_art_status",
];

export function isRuntimeState(value: unknown): value is RuntimeState {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  if (
    Object.keys(candidate).length !== expectedKeys.length ||
    expectedKeys.some((key) => !(key in candidate))
  ) {
    return false;
  }

  return (
    candidate.status === "ready" &&
    candidate.jurisdiction === "KR" &&
    candidate.document_language === "ko" &&
    candidate.ui_language === "ko" &&
    (candidate.ai_provider === "mock" || candidate.ai_provider === "openai") &&
    typeof candidate.external_ai_enabled === "boolean" &&
    typeof candidate.outbound_network_enabled === "boolean" &&
    candidate.application_outbound_guard_enabled === true &&
    candidate.prior_art_status === "not_searched"
  );
}

export async function fetchRuntimeState(
  signal?: AbortSignal,
): Promise<RuntimeState> {
  const requestOptions: RequestInit = {
    cache: "no-store",
    credentials: "same-origin",
    headers: { Accept: "application/json" },
  };
  if (signal !== undefined) {
    requestOptions.signal = signal;
  }
  const response = await fetch("/api/v1/runtime", requestOptions);

  if (!response.ok) {
    throw new Error("Runtime status request failed.");
  }

  const payload: unknown = await response.json();
  if (!isRuntimeState(payload)) {
    throw new Error("Runtime status response is invalid.");
  }
  return payload;
}
