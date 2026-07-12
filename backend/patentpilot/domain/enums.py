"""Closed MVP domain enumerations."""

from enum import StrEnum


class Jurisdiction(StrEnum):
    KR = "KR"


class DocumentLanguage(StrEnum):
    KO = "ko"


class Strategy(StrEnum):
    REGISTRABILITY_FIRST = "registrability_first"


class ProviderKind(StrEnum):
    MOCK = "mock"


class InventionType(StrEnum):
    NEW_COMPOUND = "new_compound"
    SUBSTITUENT_SCOPE = "substituent_scope"
    COMPOSITION = "composition"
    PERFORMANCE_IMPROVEMENT = "performance_improvement"


class ProvenanceStatus(StrEnum):
    SOURCE_GROUNDED = "source_grounded"
    USER_CONFIRMED = "user_confirmed"
    MODEL_SUGGESTED = "model_suggested"
    MISSING_INPUT = "missing_input"
    NEEDS_REVIEW = "needs_review"


class Disposition(StrEnum):
    USER_CONFIRMATION_REQUIRED = "user_confirmation_required"
    GENERATION_BLOCKED = "generation_blocked"


class CaseStatus(StrEnum):
    DRAFT = "draft"
    READY = "ready"


class RunStatus(StrEnum):
    PENDING = "pending"
    GENERATED = "generated"
    VALIDATION_FAILED = "validation_failed"
    VALIDATED = "validated"
    EXPORT_FAILED = "export_failed"
    EXPORTED = "exported"


class StructureValidationStatus(StrEnum):
    NOT_VALIDATED = "not_validated"
    VALID = "valid"
    INVALID = "invalid"
    AMBIGUOUS = "ambiguous"


class DraftSection(StrEnum):
    INVENTION_TITLE = "invention_title"
    TECHNICAL_FIELD = "technical_field"
    BACKGROUND = "background"
    PROBLEM = "problem"
    SOLUTION = "solution"
    EFFECTS = "effects"
    EXAMPLES = "examples"
    CLAIMS = "claims"


class ClaimKind(StrEnum):
    INDEPENDENT = "independent"
    DEPENDENT = "dependent"


class FindingSeverity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class PriorArtStatus(StrEnum):
    NOT_SEARCHED = "not_searched"


class PerformanceMetric(StrEnum):
    EFFICIENCY = "efficiency"
    COLOR_COORDINATE_X = "color_coordinate_x"
    COLOR_COORDINATE_Y = "color_coordinate_y"
    DRIVING_VOLTAGE = "driving_voltage"
    LIFETIME = "lifetime"
    YIELD = "yield"
    NMR = "nmr"
    MASS_SPECTROMETRY = "mass_spectrometry"
    OTHER = "other"


class AssertionKind(StrEnum):
    FORMATTING = "formatting"
    PATENT_IDENTIFIER = "patent_identifier"
    QUANTITATIVE_RESULT = "quantitative_result"
    EXPERIMENTAL_FACT = "experimental_fact"
    MECHANISM = "mechanism"
    QUALITATIVE_PERFORMANCE = "qualitative_performance"
    CAUSAL = "causal"
    LEGAL = "legal"


class TemplateFragmentId(StrEnum):
    MISSING_INPUT = "missing-input-v1"
    PRIOR_ART_NOTICE = "prior-art-not-searched-v1"
    DRAFT_REVIEW_WARNING = "draft-review-warning-v1"
