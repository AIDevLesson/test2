"""Bounded, validated Korean patent-draft DOCX export."""

from __future__ import annotations

import hashlib
import zipfile
from collections.abc import Callable
from io import BytesIO
from urllib.parse import unquote

from defusedxml import ElementTree as DefusedET  # type: ignore[import-untyped]
from docx import Document
from docx.document import Document as DocumentType
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.run import Run
from patentpilot.domain import (
    DRAFT_REVIEW_WARNING,
    PRIOR_ART_NOTICE,
    DraftBundle,
    DraftSection,
    InputSnapshot,
    RenderedPng,
    ValidationFinding,
    validate_anti_fabrication,
    validate_claim_support,
)
from patentpilot.domain.generation_versions import (
    CURRENT_GENERATION_VERSION_MANIFEST,
    LEGACY_GENERATION_VERSION_MANIFEST,
    GenerationVersionManifest,
)
from patentpilot.ports.documents import DocumentExportError
from PIL import Image

MAX_DOCX_BYTES = 20_000_000
MAX_ZIP_PARTS = 256
MAX_UNCOMPRESSED_BYTES = 50_000_000
MAX_XML_PART_BYTES = 5_000_000
MAX_COMPRESSION_RATIO = 200

SECTION_HEADINGS = {
    DraftSection.INVENTION_TITLE: "발명의 명칭",
    DraftSection.TECHNICAL_FIELD: "기술분야",
    DraftSection.BACKGROUND: "배경기술",
    DraftSection.PROBLEM: "해결하려는 과제",
    DraftSection.SOLUTION: "과제의 해결수단",
    DraftSection.EFFECTS: "발명의 효과",
    DraftSection.EXAMPLES: "실시예 초안",
    DraftSection.CLAIMS: "청구항 초안용 근거 골격(법률 문장화 전)",
}

ClaimSupportValidator = Callable[[InputSnapshot, DraftBundle], tuple[ValidationFinding, ...]]


def _relationship_target_is_safe(relationship_part: str, target: str) -> bool:
    """Return whether an internal OPC relationship stays inside the package."""
    decoded = unquote(unquote(target)).replace("\\", "/")
    if not decoded or decoded.startswith("/") or "\x00" in decoded:
        return False

    relationship_parts = relationship_part.split("/")
    try:
        rels_index = relationship_parts.index("_rels")
    except ValueError:
        return False

    resolved = relationship_parts[:rels_index]
    for part in decoded.split("/"):
        if part in {"", "."}:
            continue
        if part == "..":
            if not resolved:
                return False
            resolved.pop()
            continue
        resolved.append(part)
    return bool(resolved)


def _font(run: Run, *, size: float, bold: bool = False, color: str = "202830") -> None:
    font = run.font
    font.name = "Malgun Gothic"
    font.size = Pt(size)
    font.bold = bold
    font.color.rgb = RGBColor.from_string(color)
    fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    fonts.set(qn("w:eastAsia"), "맑은 고딕")
    fonts.set(qn("w:ascii"), "Arial")
    fonts.set(qn("w:hAnsi"), "Arial")


def _configure(document: DocumentType) -> None:
    section = document.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.right_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    normal = document.styles["Normal"]
    normal.font.name = "Malgun Gothic"
    normal.font.size = Pt(11)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "맑은 고딕")
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    tokens = {
        "Heading 1": (16, "2E5B78", 18, 10),
        "Heading 2": (13, "2E5B78", 14, 7),
        "Heading 3": (12, "1F455E", 10, 5),
    }
    for name, (size, color, before, after) in tokens.items():
        style = document.styles[name]
        style.font.name = "Malgun Gothic"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "맑은 고딕")
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _font(header.add_run("PatentPilot · 대한민국 · 한국어"), size=8.5, color="66757F")
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _font(footer.add_run("법률 검토 전 초안 · "), size=8.5, color="66757F")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)


def _add_warning(document: DocumentType) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(10)
    paragraph.paragraph_format.space_after = Pt(14)
    paragraph.paragraph_format.left_indent = Inches(0.18)
    paragraph.paragraph_format.right_indent = Inches(0.18)
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), "FFF4D6")
    paragraph._p.get_or_add_pPr().append(shading)
    _font(
        paragraph.add_run(f"검토 필수  |  {DRAFT_REVIEW_WARNING}\n"),
        size=10.5,
        bold=True,
        color="7A5500",
    )
    _font(
        paragraph.add_run(
            "본 문서는 사용자 입력을 정리한 초안이며, 출원 또는 권리 판단 전에 변리사 등 전문가의 검토가 필요합니다."
        ),
        size=9.5,
        color="4E4A40",
    )


def _add_prior_art_notice(document: DocumentType) -> None:
    notice = document.add_paragraph()
    notice.paragraph_format.space_after = Pt(14)
    _font(notice.add_run(PRIOR_ART_NOTICE), size=9, bold=True, color="7A5500")


def _add_title(document: DocumentType) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(24)
    paragraph.paragraph_format.space_after = Pt(5)
    _font(paragraph.add_run("특허 명세서 초안"), size=24, bold=True, color="173A50")
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(16)
    _font(subtitle.add_run("대한민국 · 한국어 · 등록 가능성 우선"), size=10, color="66757F")


def _add_claims(document: DocumentType, bundle: DraftBundle) -> None:
    notice = document.add_paragraph()
    notice.paragraph_format.space_after = Pt(10)
    _font(
        notice.add_run(
            "아래 항목은 사용자 입력과 명세서 지원관계를 정리한 근거 골격이며, "
            "출원용 청구항 문장이 아닙니다."
        ),
        size=9,
        color="7A5500",
    )
    for claim in bundle.claims:
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.left_indent = Inches(0.12)
        paragraph.paragraph_format.first_line_indent = Inches(-0.12)
        paragraph.paragraph_format.space_after = Pt(8)
        if claim.parent_number is None:
            text = f"{claim.number}. {claim.text}"
        else:
            text = (
                f"{claim.number}. 종속 근거 골격(상위 {claim.parent_number}번 연결): {claim.text}"
            )
        _font(paragraph.add_run(text), size=10.5)


def _require_depiction(snapshot: InputSnapshot, depiction: RenderedPng | None) -> bytes | None:
    smiles = snapshot.inputs.representative_smiles.value
    if smiles is None:
        if depiction is not None:
            raise DocumentExportError()
        return None
    if depiction is None:
        raise DocumentExportError()
    depiction = RenderedPng.model_validate(depiction)
    try:
        reference = snapshot.representative_smiles_reference()
    except ValueError:
        raise DocumentExportError() from None
    if (
        reference is None
        or depiction.case_id != snapshot.case_id
        or depiction.snapshot_id != snapshot.snapshot_id
        or depiction.source_reference != reference
        or not snapshot.reference_is_current(reference)
    ):
        raise DocumentExportError()
    return depiction.png_bytes.get_secret_value()


def verify_docx_package(content: bytes, *, image_required: bool) -> None:
    if not content or len(content) > MAX_DOCX_BYTES:
        raise DocumentExportError()
    try:
        with zipfile.ZipFile(BytesIO(content)) as package:
            infos = package.infolist()
            if len(infos) > MAX_ZIP_PARTS or len({info.filename for info in infos}) != len(infos):
                raise DocumentExportError()
            total = 0
            media_parts = []
            for info in infos:
                name = info.filename
                if (
                    not name
                    or "\\" in name
                    or name.startswith("/")
                    or any(part in {"", ".", ".."} for part in name.split("/"))
                    or info.file_size < 0
                ):
                    raise DocumentExportError()
                total += info.file_size
                if total > MAX_UNCOMPRESSED_BYTES:
                    raise DocumentExportError()
                if (
                    info.compress_size
                    and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO
                ):
                    raise DocumentExportError()
                if any(
                    token in name.lower()
                    for token in ("vbaproject", "embeddings/", "externallinks/")
                ):
                    raise DocumentExportError()
                payload = package.read(info)
                if name.endswith((".xml", ".rels")):
                    if (
                        len(payload) > MAX_XML_PART_BYTES
                        or b"<!DOCTYPE" in payload.upper()
                        or b"<!ENTITY" in payload.upper()
                    ):
                        raise DocumentExportError()
                    root = DefusedET.fromstring(payload)
                    if name.endswith(".rels"):
                        for relationship in root:
                            target = relationship.attrib.get("Target", "")
                            if (
                                relationship.attrib.get("TargetMode", "").lower() == "external"
                                or "://" in target
                                or target.lower().startswith(("file:", "mailto:"))
                                or not _relationship_target_is_safe(name, target)
                            ):
                                raise DocumentExportError()
                if name.startswith("word/media/"):
                    media_parts.append(payload)
            required = {"[Content_Types].xml", "_rels/.rels", "word/document.xml"}
            if not required.issubset({info.filename for info in infos}):
                raise DocumentExportError()
            if image_required != bool(media_parts):
                raise DocumentExportError()
            for image_bytes in media_parts:
                with Image.open(BytesIO(image_bytes)) as image:
                    image.verify()
        reopened = Document(BytesIO(content))
        text = "\n".join(paragraph.text for paragraph in reopened.paragraphs)
        required_text = {
            DRAFT_REVIEW_WARNING,
            PRIOR_ART_NOTICE,
            *SECTION_HEADINGS.values(),
        }
        if not all(item in text for item in required_text):
            raise DocumentExportError()
    except DocumentExportError:
        raise
    except Exception:
        raise DocumentExportError() from None


class DocxDocumentExporter:
    def __init__(
        self,
        *,
        version_manifest: GenerationVersionManifest = CURRENT_GENERATION_VERSION_MANIFEST,
    ) -> None:
        self.version_manifest = version_manifest
        if version_manifest == CURRENT_GENERATION_VERSION_MANIFEST:
            claim_validator: ClaimSupportValidator = validate_claim_support
        elif version_manifest == LEGACY_GENERATION_VERSION_MANIFEST:
            from patentpilot.adapters.generation.legacy_claim_support import (
                validate_legacy_claim_support,
            )

            claim_validator = validate_legacy_claim_support
        else:
            raise ValueError("The DOCX exporter generation manifest is unsupported.")
        self._claim_validator = claim_validator

    def export(
        self,
        snapshot: InputSnapshot,
        bundle: DraftBundle,
        *,
        depiction: RenderedPng | None = None,
    ) -> bytes:
        snapshot = InputSnapshot.model_validate(snapshot)
        bundle = DraftBundle.model_validate(bundle)
        if self._claim_validator(snapshot, bundle) or validate_anti_fabrication(snapshot, bundle):
            raise DocumentExportError()
        image_bytes = _require_depiction(snapshot, depiction)
        try:
            document = Document()
            _configure(document)
            document.core_properties.author = "PatentPilot"
            document.core_properties.last_modified_by = "PatentPilot"
            document.core_properties.title = "특허 명세서 초안"
            document.core_properties.subject = DRAFT_REVIEW_WARNING
            _add_title(document)
            _add_warning(document)
            _add_prior_art_notice(document)

            blocks = {block.section: block for block in bundle.blocks}
            for section in DraftSection:
                document.add_heading(SECTION_HEADINGS[section], level=1)
                if section is DraftSection.CLAIMS:
                    _add_claims(document, bundle)
                    continue
                paragraph = document.add_paragraph(blocks[section].content)
                paragraph.paragraph_format.widow_control = True
                if section is DraftSection.EXAMPLES and image_bytes is not None:
                    label = document.add_paragraph()
                    label.paragraph_format.keep_with_next = True
                    _font(label.add_run("사용자 제공 대표 구조 (로컬 검증)"), size=9.5, bold=True)
                    picture = document.add_picture(BytesIO(image_bytes), width=Inches(4.8))
                    picture.alignment = WD_ALIGN_PARAGRAPH.CENTER

            output = BytesIO()
            document.save(output)
            content = output.getvalue()
            verify_docx_package(content, image_required=image_bytes is not None)
            return content
        except DocumentExportError:
            raise
        except Exception:
            raise DocumentExportError() from None


def docx_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
