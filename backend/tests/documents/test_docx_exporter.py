from __future__ import annotations

import zipfile
from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID

import pytest
from docx import Document
from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.adapters.documents.docx_exporter import (
    SECTION_HEADINGS,
    DocxDocumentExporter,
    verify_docx_package,
)
from patentpilot.adapters.generation import (
    ConservativeClaimService,
    GroundedMockDraftProvider,
)
from patentpilot.domain import (
    DRAFT_REVIEW_WARNING,
    PRIOR_ART_NOTICE,
    DraftBundle,
    InputSnapshot,
    InventionType,
    RenderedPng,
    StructureInput,
    UserInventionInput,
    ValidStructureAssessment,
)
from patentpilot.ports.documents import DocumentExportError

CASE_ID = UUID("00000000-0000-0000-0000-000000000801")
SNAPSHOT_ID = UUID("00000000-0000-0000-0000-000000000802")
RUN_ID = UUID("00000000-0000-0000-0000-000000000803")


def snapshot(**changes: object) -> InputSnapshot:
    payload: dict[str, object] = {
        "invention_title": "합성 테스트 OLED 발명",
        "invention_type": InventionType.COMPOSITION,
        "technical_field": "합성 테스트 OLED 기술분야",
        "invention_idea": "합성 테스트 발명 아이디어",
        "problem": "합성 테스트 해결과제",
        "solution": "합성 테스트 해결수단",
        "inventive_features": ("합성 특징 A", "합성 특징 B"),
        "background": "사용자가 제공한 합성 배경",
        "synthesis_route": "사용자가 화합물 A를 합성하였다",
        "expected_effects": "사용자가 제공한 기대 효과",
    }
    payload.update(changes)
    return InputSnapshot.from_user_input(
        case_id=CASE_ID,
        case_version=1,
        snapshot_id=SNAPSHOT_ID,
        created_at=datetime(2099, 1, 1, tzinfo=UTC),
        user_input=UserInventionInput.model_validate(payload),
    )


def claimed_bundle(
    source: InputSnapshot, *, assessment: ValidStructureAssessment | None = None
) -> DraftBundle:
    base = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    return ConservativeClaimService().populate(
        source,
        base,
        structure_assessment=assessment,
        structure_assessment_resolver=(lambda _snapshot: assessment) if assessment else None,
    )


def test_docx_reopens_with_warning_sections_notices_and_numbered_claims() -> None:
    source = snapshot()
    content = DocxDocumentExporter().export(source, claimed_bundle(source))
    document = Document(BytesIO(content))
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert DRAFT_REVIEW_WARNING in text
    assert PRIOR_ART_NOTICE in text
    assert all(heading in text for heading in SECTION_HEADINGS.values())
    assert "사용자 제공 발명 아이디어\n합성 테스트 발명 아이디어" in text
    assert "사용자 기대 효과(실제 측정 결과 아님)\n사용자가 제공한 기대 효과" in text
    assert "사용자 제공 실시예 절차\n사용자가 화합물 A를 합성하였다" in text
    assert "청구항 초안용 근거 골격(법률 문장화 전)" in text
    assert "출원용 청구항 문장이 아닙니다" in text
    assert ("1. 독립항 근거 골격(법률 문장화 전) — 발명 유형: 조성물\n합성 테스트 해결수단") in text
    assert "2. 종속 근거 골격(상위 1번 연결): 합성 특징 A" in text
    assert document.core_properties.author == "PatentPilot"
    assert document.core_properties.title == "특허 명세서 초안"
    paragraph_texts = [paragraph.text for paragraph in document.paragraphs]
    warning_index = next(
        index for index, value in enumerate(paragraph_texts) if DRAFT_REVIEW_WARNING in value
    )
    notice_index = paragraph_texts.index(PRIOR_ART_NOTICE)
    first_section_index = paragraph_texts.index(SECTION_HEADINGS[next(iter(SECTION_HEADINGS))])
    assert warning_index < notice_index < first_section_index
    verify_docx_package(content, image_required=False)


def test_current_validated_user_structure_is_embedded_and_decodable() -> None:
    source = snapshot(
        invention_type=InventionType.NEW_COMPOUND,
        structure=StructureInput(smiles="CCO"),
    )
    chemistry = RdkitChemistryService()
    assessment = chemistry.assess(source)
    assert isinstance(assessment, ValidStructureAssessment)
    depiction = chemistry.depict_png(source, assessment)
    assert isinstance(depiction, RenderedPng)
    content = DocxDocumentExporter().export(
        source,
        claimed_bundle(source, assessment=assessment),
        depiction=depiction,
    )
    with zipfile.ZipFile(BytesIO(content)) as package:
        media = [name for name in package.namelist() if name.startswith("word/media/")]
        assert len(media) == 1
        assert package.read(media[0]) == depiction.png_bytes.get_secret_value()
    verify_docx_package(content, image_required=True)


@pytest.mark.parametrize(
    "invention_type",
    [InventionType.COMPOSITION, InventionType.PERFORMANCE_IMPROVEMENT],
)
def test_optional_structure_is_embedded_in_specification_but_omitted_from_claims(
    invention_type: InventionType,
) -> None:
    source = snapshot(
        invention_type=invention_type,
        structure=StructureInput(smiles="CCO"),
    )
    chemistry = RdkitChemistryService()
    assessment = chemistry.assess(source)
    assert isinstance(assessment, ValidStructureAssessment)
    depiction = chemistry.depict_png(source, assessment)
    assert isinstance(depiction, RenderedPng)
    bundle = claimed_bundle(source, assessment=assessment)
    assert all("CCO" not in claim.text for claim in bundle.claims)

    content = DocxDocumentExporter().export(source, bundle, depiction=depiction)
    document = Document(BytesIO(content))
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    document_text = "\n".join(paragraphs)
    assert "사용자 제공 대표 구조 SMILES\nCCO" in document_text
    claim_heading = paragraphs.index("청구항 초안용 근거 골격(법률 문장화 전)")
    assert "CCO" not in "\n".join(paragraphs[claim_heading + 1 :])
    with zipfile.ZipFile(BytesIO(content)) as package:
        media = [name for name in package.namelist() if name.startswith("word/media/")]
        assert len(media) == 1
        assert package.read(media[0]) == depiction.png_bytes.get_secret_value()
    verify_docx_package(content, image_required=True)


def test_missing_or_stale_structure_depiction_blocks_export() -> None:
    source = snapshot(
        invention_type=InventionType.NEW_COMPOUND,
        structure=StructureInput(smiles="CCO"),
    )
    chemistry = RdkitChemistryService()
    assessment = chemistry.assess(source)
    assert isinstance(assessment, ValidStructureAssessment)
    bundle = claimed_bundle(source, assessment=assessment)
    with pytest.raises(DocumentExportError):
        DocxDocumentExporter().export(source, bundle)

    other = snapshot(structure=StructureInput(smiles="CCN"))
    other_assessment = chemistry.assess(other)
    assert isinstance(other_assessment, ValidStructureAssessment)
    stale = chemistry.depict_png(other, other_assessment)
    assert isinstance(stale, RenderedPng)
    with pytest.raises(DocumentExportError):
        DocxDocumentExporter().export(source, bundle, depiction=stale)


def _append_part(content: bytes, name: str, payload: bytes) -> bytes:
    output = BytesIO()
    with (
        zipfile.ZipFile(BytesIO(content)) as source,
        zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target,
    ):
        for info in source.infolist():
            target.writestr(info, source.read(info))
        target.writestr(name, payload)
    return output.getvalue()


def test_external_relationship_and_macro_parts_are_rejected() -> None:
    source = snapshot()
    content = DocxDocumentExporter().export(source, claimed_bundle(source))
    relationship = b"""<?xml version="1.0" encoding="UTF-8"?>
    <Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
      <Relationship Id="rId1" Type="x" Target="https://example.invalid/x" TargetMode="External"/>
    </Relationships>"""
    with pytest.raises(DocumentExportError):
        verify_docx_package(
            _append_part(content, "word/_rels/external.rels", relationship),
            image_required=False,
        )


@pytest.mark.parametrize("target", ["../outside.xml", "%2e%2e/outside.xml"])
def test_relationship_target_cannot_escape_package_root(target: str) -> None:
    source = snapshot()
    content = DocxDocumentExporter().export(source, claimed_bundle(source))
    relationship = f"""<?xml version="1.0" encoding="UTF-8"?>
    <Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
      <Relationship Id="rId1" Type="x" Target="{target}"/>
    </Relationships>""".encode()
    with pytest.raises(DocumentExportError):
        verify_docx_package(
            _append_part(content, "_rels/hostile.rels", relationship),
            image_required=False,
        )


def test_dtd_xml_part_is_rejected_before_parsing() -> None:
    source = snapshot()
    content = DocxDocumentExporter().export(source, claimed_bundle(source))
    hostile = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e "x">]><x>&e;</x>'
    with pytest.raises(DocumentExportError):
        verify_docx_package(
            _append_part(content, "word/hostile.xml", hostile),
            image_required=False,
        )
    with pytest.raises(DocumentExportError):
        verify_docx_package(
            _append_part(content, "word/vbaProject.bin", b"synthetic"),
            image_required=False,
        )


def test_unvalidated_bundle_does_not_export() -> None:
    source = snapshot()
    incomplete = GroundedMockDraftProvider().generate(source, run_id=RUN_ID)
    with pytest.raises(DocumentExportError):
        DocxDocumentExporter().export(source, incomplete)
