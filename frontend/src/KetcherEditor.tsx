import { useEffect, useRef, useState } from "react";
import type { Ketcher, StructServiceProvider } from "ketcher-core";

export function KetcherEditor({
  onSmiles,
  onPendingChange,
  onDirtyChange,
  disabled = false,
}: {
  onSmiles: (value: string) => void;
  onPendingChange?: ((pending: boolean) => void) | undefined;
  onDirtyChange?: ((dirty: boolean) => void) | undefined;
  disabled?: boolean | undefined;
}) {
  const api = useRef<Ketcher | null>(null);
  const changeHandler = useRef<(() => void) | null>(null);
  const canvasRef = useRef<HTMLDivElement>(null);
  const revision = useRef(0);
  const [error, setError] = useState("");

  useEffect(() => {
    if (canvasRef.current) canvasRef.current.inert = disabled;
  }, [disabled]);

  useEffect(
    () => () => {
      if (api.current && changeHandler.current) {
        api.current.changeEvent.remove(changeHandler.current);
      }
    },
    [],
  );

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
          disabled={disabled}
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
      <div
        ref={canvasRef}
        className="ketcher-canvas"
        aria-disabled={disabled || undefined}
      >
        <Editor
          staticResourcesUrl="/"
          structServiceProvider={module.provider}
          onInit={(instance) => {
            if (api.current && changeHandler.current) {
              api.current.changeEvent.remove(changeHandler.current);
            }
            api.current = instance;
            const handler = () => {
              revision.current += 1;
              onDirtyChange?.(true);
            };
            changeHandler.current = handler;
            instance.changeEvent.add(handler);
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
        disabled={disabled}
        onClick={() => {
          if (!api.current) {
            setError(
              "구조 편집기가 준비되지 않았습니다. 잠시 후 다시 시도하세요.",
            );
            return;
          }
          const currentApi = api.current;
          const requestedRevision = revision.current;
          onPendingChange?.(true);
          void Promise.resolve()
            .then(() => currentApi.getSmiles())
            .then((smiles) => {
              if (revision.current !== requestedRevision) {
                setError(
                  "SMILES를 읽는 동안 구조가 변경되었습니다. 최신 구조를 확인한 뒤 다시 가져와 주세요.",
                );
                onDirtyChange?.(true);
                return;
              }
              setError("");
              onSmiles(smiles);
              onDirtyChange?.(false);
            })
            .catch(() =>
              setError("SMILES를 가져오지 못했습니다. 직접 입력해 주세요."),
            )
            .finally(() => onPendingChange?.(false));
        }}
      >
        {disabled ? "SMILES 가져오는 중…" : "편집기의 SMILES 가져오기"}
      </button>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
