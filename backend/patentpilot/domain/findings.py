"""Safe validation finding contracts."""

from __future__ import annotations

from uuid import UUID

from pydantic import Field, field_validator, model_validator

from patentpilot.domain.base import MAX_IDENTIFIER_LENGTH, MAX_SHORT_TEXT_LENGTH, DomainModel
from patentpilot.domain.enums import Disposition, FindingSeverity

SAFE_MESSAGES = {
    "required_input_missing": "초안 생성에 필요한 입력이 누락되었습니다.",
    "inventive_feature_required": "초안 생성에는 하나 이상의 발명 특징이 필요합니다.",
    "structure_required": "이 발명 유형은 검증된 사용자 구조가 필요합니다.",
    "structure_validation_required": "제공된 구조의 로컬 검증이 완료되지 않았습니다.",
    "structure_invalid": "제공된 구조가 로컬 검증을 통과하지 못했습니다.",
    "structure_assessment_mismatch": "구조 검증 결과가 현재 입력 snapshot과 일치하지 않습니다.",
    "unsupported_patent_identifier": "사용자 입력에 근거가 없는 특허 식별자가 감지되었습니다.",
    "unsupported_quantitative_result": "사용자 입력 근거가 없는 수치 또는 분석 결과가 감지되었습니다.",
    "unsupported_performed_work": "수행 근거가 없는 실시 또는 측정 단정이 감지되었습니다.",
    "prior_art_claim_not_allowed": "선행기술 조사를 수행한 것처럼 표현할 수 없습니다.",
    "metadata_mismatch": "생성 결과 metadata가 현재 발명 입력과 일치하지 않습니다.",
    "unsupported_substantive_assertion": "입력 근거가 없는 실질 기술 또는 법률 주장이 감지되었습니다.",
    "validation_capacity_exceeded": "안전하게 검증할 수 있는 입력 복잡도 한도를 초과했습니다.",
    "claim_support_invalid": "청구항 한정의 입력 근거 또는 종속관계를 확인할 수 없습니다.",
    "generation_capacity_exceeded": (
        "입력량이 현재 초안 생성·검증 한도를 초과했습니다. 해당 입력을 나누거나 줄여 주세요."
    ),
    "uncertain_procedure_not_allowed": (
        "실제 수행이 확인되지 않은 계획·가능성 합성 절차는 실시예로 생성할 수 없습니다."
    ),
    "completed_result_in_expected_effect": (
        "완료된 실험·측정 결과는 예상 효과 입력에 둘 수 없습니다."
    ),
}


class ValidationFinding(DomainModel):
    case_id: UUID
    snapshot_id: UUID
    rule_id: str = Field(min_length=3, max_length=MAX_IDENTIFIER_LENGTH)
    severity: FindingSeverity
    field_path: str = Field(min_length=1, max_length=MAX_IDENTIFIER_LENGTH)
    code: str = Field(min_length=3, max_length=MAX_IDENTIFIER_LENGTH)
    safe_message: str = Field(min_length=1, max_length=MAX_SHORT_TEXT_LENGTH)
    dispositions: tuple[Disposition, ...] = ()

    @field_validator("dispositions")
    @classmethod
    def validate_unique_dispositions(
        cls, value: tuple[Disposition, ...]
    ) -> tuple[Disposition, ...]:
        if len(value) != len(set(value)):
            raise ValueError("Finding dispositions must be unique.")
        return value

    @model_validator(mode="after")
    def validate_blocking_severity(self) -> ValidationFinding:
        is_blocking = Disposition.GENERATION_BLOCKED in self.dispositions
        is_high = self.severity in {FindingSeverity.CRITICAL, FindingSeverity.HIGH}
        if is_high != is_blocking:
            raise ValueError("Critical and high findings must be generation blockers.")
        if self.safe_message not in SAFE_MESSAGES.values():
            raise ValueError("Finding messages must use the static safe-message allowlist.")
        return self


def blocking_finding(
    *,
    case_id: UUID,
    snapshot_id: UUID,
    rule_id: str,
    field_path: str,
    code: str,
    message_key: str,
) -> ValidationFinding:
    return ValidationFinding(
        case_id=case_id,
        snapshot_id=snapshot_id,
        rule_id=rule_id,
        severity=FindingSeverity.HIGH,
        field_path=field_path,
        code=code,
        safe_message=SAFE_MESSAGES[message_key],
        dispositions=(Disposition.GENERATION_BLOCKED,),
    )
