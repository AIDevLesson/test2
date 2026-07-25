import { useEffect, useState } from "react";

import { fetchRuntimeState, type RuntimeState } from "./runtime";
import { InventionWizard } from "./InventionWizard";

type RuntimeView =
  | { status: "loading" }
  | { status: "ready"; runtime: RuntimeState }
  | { status: "failed" };

const draftWarning =
  "본 서비스의 결과는 법률 검토 전 초안입니다. 특허 출원 또는 권리 판단 전에 변리사 등 관련 전문가의 기술·법률 검토가 필요합니다.";

export function App() {
  const [runtimeView, setRuntimeView] = useState<RuntimeView>({
    status: "loading",
  });

  useEffect(() => {
    const controller = new AbortController();
    void fetchRuntimeState(controller.signal)
      .then((runtime) => setRuntimeView({ status: "ready", runtime }))
      .catch(() => {
        if (!controller.signal.aborted) {
          setRuntimeView({ status: "failed" });
        }
      });
    return () => controller.abort();
  }, []);

  return (
    <div className="app-shell">
      <header className="hero">
        <div className="eyebrow">LOCAL · KR · MOCK ONLY</div>
        <h1>PatentPilot</h1>
        <p className="hero-copy">
          OLED 발명정보를 근거 중심의 한국어 특허 초안으로 정리하는 로컬 도구
        </p>
      </header>

      <main>
        <section className="warning" aria-labelledby="draft-warning-title">
          <div className="warning-mark" aria-hidden="true">
            검토
          </div>
          <div>
            <h2 id="draft-warning-title">전문가 검토가 필요한 초안</h2>
            <p>{draftWarning}</p>
          </div>
        </section>

        <section className="panel" aria-labelledby="runtime-title">
          <div className="panel-heading">
            <div>
              <p className="section-label">RUNTIME SAFETY</p>
              <h2 id="runtime-title">로컬 안전 상태</h2>
            </div>
            <RuntimeBadge view={runtimeView} />
          </div>
          <RuntimeDetails view={runtimeView} />
        </section>

        <section className="panel" aria-labelledby="workflow-title">
          <p className="section-label">MVP WORKFLOW</p>
          <h2 id="workflow-title">승인된 작업 흐름</h2>
          <ol className="workflow-grid">
            <li>
              <span>01</span>
              <strong>발명정보 입력</strong>
              <p>단계별 폼에서 기술분야, 과제, 해결수단과 구조를 기록합니다.</p>
            </li>
            <li>
              <span>02</span>
              <strong>근거 기반 초안</strong>
              <p>
                mock provider가 입력을 벗어나지 않는 문서 구조로 정리합니다.
              </p>
            </li>
            <li>
              <span>03</span>
              <strong>검증 후 DOCX</strong>
              <p>지원관계와 금지 사실을 검사한 초안만 문서로 내보냅니다.</p>
            </li>
          </ol>
        </section>

        <InventionWizard />

        <p className="prior-art-notice">
          외부 선행기술 조사는 수행하지 않습니다. 배경기술은 사용자가 입력한
          정보만 반영합니다.
        </p>
      </main>
    </div>
  );
}

function RuntimeBadge({ view }: { view: RuntimeView }) {
  const label =
    view.status === "loading"
      ? "확인 중"
      : view.status === "ready"
        ? "안전 설정 확인"
        : "확인 실패";
  return (
    <span className={`runtime-badge runtime-${view.status}`}>{label}</span>
  );
}

function RuntimeDetails({ view }: { view: RuntimeView }) {
  if (view.status === "loading") {
    return <p role="status">backend의 mock-only 설정을 확인하고 있습니다.</p>;
  }
  if (view.status === "failed") {
    return (
      <div className="runtime-failure" role="alert">
        <strong>안전 상태 확인 실패</strong>
        <p>
          backend 상태를 확인할 수 없어 mock 또는 외부 전송 차단 상태를 추정하지
          않습니다.
        </p>
      </div>
    );
  }

  const { runtime } = view;
  return (
    <dl className="runtime-grid">
      <div>
        <dt>관할·언어</dt>
        <dd>{runtime.jurisdiction} · 한국어</dd>
      </div>
      <div>
        <dt>AI provider</dt>
        <dd>{runtime.ai_provider}</dd>
      </div>
      <div>
        <dt>외부 AI</dt>
        <dd>차단</dd>
      </div>
      <div>
        <dt>외부 네트워크</dt>
        <dd>차단</dd>
      </div>
      <div>
        <dt>앱 연결 guard</dt>
        <dd>활성</dd>
      </div>
      <div>
        <dt>선행기술 조사</dt>
        <dd>미수행</dd>
      </div>
    </dl>
  );
}
