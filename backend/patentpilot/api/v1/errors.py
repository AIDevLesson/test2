"""Sanitized HTTP errors for confidential local case data."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

from patentpilot.api.v1.schemas import (
    ApiErrorDetail,
    ApiErrorResponse,
    GenerationNotReadyErrorResponse,
    ValidationFindingResponse,
)
from patentpilot.application.errors import (
    ApplicationError,
    ArtifactNotFoundError,
    CaseNotFoundError,
    CaseVersionConflictError,
    GenerationAlreadyPendingError,
    GenerationExecutionError,
    GenerationNotReadyError,
    GenerationRunNotFoundError,
    GenerationVersionUnsupportedError,
)

_APPLICATION_STATUS = {
    CaseNotFoundError: 404,
    ArtifactNotFoundError: 404,
    GenerationRunNotFoundError: 404,
    CaseVersionConflictError: 409,
    GenerationAlreadyPendingError: 409,
    GenerationNotReadyError: 409,
    GenerationExecutionError: 409,
    GenerationVersionUnsupportedError: 409,
}

_HTTP_MESSAGES = {
    404: ("ROUTE_NOT_FOUND", "요청한 경로를 찾을 수 없습니다."),
    405: ("METHOD_NOT_ALLOWED", "허용되지 않은 요청 방식입니다."),
}


def safe_error_response(*, status_code: int, code: str, message: str) -> JSONResponse:
    payload = ApiErrorResponse(error=ApiErrorDetail(code=code, message=message))
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def request_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        del request, exc
        return safe_error_response(
            status_code=422,
            code="REQUEST_VALIDATION_FAILED",
            message="요청 형식이 올바르지 않습니다.",
        )

    @app.exception_handler(ApplicationError)
    async def application_error(request: Request, exc: ApplicationError) -> JSONResponse:
        del request
        status_code = next(
            (
                value
                for error_type, value in _APPLICATION_STATUS.items()
                if isinstance(exc, error_type)
            ),
            500,
        )
        detail = ApiErrorDetail(code=exc.code, message=exc.safe_message)
        if isinstance(exc, GenerationNotReadyError):
            payload: ApiErrorResponse | GenerationNotReadyErrorResponse = (
                GenerationNotReadyErrorResponse(
                    error=detail,
                    findings=tuple(
                        ValidationFindingResponse.model_validate(finding, from_attributes=True)
                        for finding in exc.findings
                    ),
                )
            )
        else:
            payload = ApiErrorResponse(error=detail)
        return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        del request
        code, message = _HTTP_MESSAGES.get(
            exc.status_code,
            ("HTTP_REQUEST_FAILED", "요청을 처리할 수 없습니다."),
        )
        return safe_error_response(status_code=exc.status_code, code=code, message=message)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        del request, exc
        return safe_error_response(
            status_code=500,
            code="INTERNAL_ERROR",
            message="내부 오류로 요청을 완료하지 못했습니다.",
        )
