"""Stable application failures that never carry confidential values."""

from __future__ import annotations

from patentpilot.domain import ValidationFinding


class ApplicationError(RuntimeError):
    """Base class containing only allowlisted public metadata."""

    code = "APPLICATION_ERROR"
    safe_message = "요청을 처리할 수 없습니다."

    def __init__(self) -> None:
        super().__init__(self.code)


class CaseNotFoundError(ApplicationError):
    code = "CASE_NOT_FOUND"
    safe_message = "요청한 사건을 찾을 수 없습니다."


class GenerationRunNotFoundError(ApplicationError):
    code = "GENERATION_RUN_NOT_FOUND"
    safe_message = "요청한 생성 작업을 찾을 수 없습니다."


class ArtifactNotFoundError(ApplicationError):
    code = "ARTIFACT_NOT_FOUND"
    safe_message = "요청한 문서 산출물을 찾을 수 없습니다."


class CaseVersionConflictError(ApplicationError):
    code = "CASE_VERSION_CONFLICT"
    safe_message = "사건이 다른 요청에 의해 변경되었습니다. 최신 내용을 다시 확인해 주세요."


class GenerationAlreadyPendingError(ApplicationError):
    code = "GENERATION_ALREADY_PENDING"
    safe_message = "현재 입력에 대해 대기 중인 생성 작업이 이미 있습니다."


class GenerationNotReadyError(ApplicationError):
    code = "GENERATION_NOT_READY"
    safe_message = "초안 생성을 시작하기 전에 입력을 보완해야 합니다."

    def __init__(self, findings: tuple[ValidationFinding, ...]) -> None:
        super().__init__()
        self.findings = findings


class GenerationExecutionError(ApplicationError):
    code = "GENERATION_FAILED"
    safe_message = "입력 근거를 벗어나지 않는 초안을 만들 수 없어 생성을 중단했습니다."


class GenerationVersionUnsupportedError(ApplicationError):
    code = "GENERATION_VERSION_UNSUPPORTED"
    safe_message = "이 생성 작업의 고정 버전을 안전하게 재구성할 수 없습니다."


class ArtifactExportError(ApplicationError):
    code = "ARTIFACT_EXPORT_FAILED"
    safe_message = "검증된 DOCX 산출물을 만들 수 없어 내보내기를 중단했습니다."


class PersistenceFailureError(ApplicationError):
    code = "PERSISTENCE_FAILURE"
    safe_message = "로컬 저장소 요청을 완료하지 못했습니다."
