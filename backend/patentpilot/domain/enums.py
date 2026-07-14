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
    TECHNICAL_FIELD_LABEL = "technical-field-label-v1"
    BACKGROUND_LABEL = "background-label-v1"
    PROBLEM_LABEL = "problem-label-v1"
    INVENTION_IDEA_LABEL = "invention-idea-label-v1"
    SOLUTION_LABEL = "solution-label-v1"
    INVENTIVE_FEATURES_LABEL = "inventive-features-label-v1"
    REPRESENTATIVE_SMILES_LABEL = "representative-smiles-label-v1"
    EXPECTED_EFFECTS_LABEL = "expected-effects-label-v1"
    MEASURED_RESULTS_LABEL = "measured-results-label-v1"
    CONFIRMED_PROCEDURE_LABEL = "confirmed-procedure-label-v1"
    CLAIM_NEW_COMPOUND_SKELETON_LABEL = "claim-new-compound-skeleton-label-v1"
    CLAIM_SUBSTITUENT_SCOPE_SKELETON_LABEL = "claim-substituent-scope-skeleton-label-v1"
    CLAIM_COMPOSITION_SKELETON_LABEL = "claim-composition-skeleton-label-v1"
    CLAIM_PERFORMANCE_IMPROVEMENT_SKELETON_LABEL = "claim-performance-improvement-skeleton-label-v1"
