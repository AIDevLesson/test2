import { useRef, useState } from "react";
import type { Ketcher, StructServiceProvider } from "ketcher-core";

export function KetcherEditor({
  onSmiles,
}: {
  onSmiles: (value: string) => void;
}) {
  const api = useRef<Ketcher | null>(null);
  const [error, setError] = useState("");

  async function loadEditor() {
    try {
      const [{ Editor }, standalone] = await Promise.all([
        import("ketcher-react"),
        import("ketcher-standalone"),
      ]);
      const Provider = (
        standalone as unknown as {
          StandaloneStructServiceProvider: new () => StructServiceProvider;
        }
      ).StandaloneStructServiceProvider;
      return { Editor, provider: new Provider() };
    } catch {
      setError(
        "구조 편집기를 불러올 수 없습니다. 아래 SMILES 직접 입력을 사용하세요.",
      );
      return null;
    }
  }

  const [module, setModule] =
    useState<Awaited<ReturnType<typeof loadEditor>>>(null);

  if (!module) {
    return (
      <div className="ketcher-placeholder">
        <button
          type="button"
          className="secondary"
          onClick={() => void loadEditor().then(setModule)}
        >
          로컬 구조 편집기 열기
        </button>
        {error && <p role="alert">{error}</p>}
      </div>
    );
  }

  const Editor = module.Editor;
  return (
    <div className="ketcher-wrap">
      <div className="ketcher-canvas">
        <Editor
          staticResourcesUrl="/"
          structServiceProvider={module.provider}
          onInit={(instance) => {
            api.current = instance;
          }}
          errorHandler={() =>
            setError(
              "구조 편집기 작업에 실패했습니다. SMILES 직접 입력을 사용하세요.",
            )
          }
          disableMacromoleculesEditor
        />
      </div>
      <button
        type="button"
        className="secondary"
        onClick={() => {
          void api.current
            ?.getSmiles()
            .then(onSmiles)
            .catch(() =>
              setError("SMILES를 가져오지 못했습니다. 직접 입력해 주세요."),
            );
        }}
      >
        편집기의 SMILES 가져오기
      </button>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
