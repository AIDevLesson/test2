from __future__ import annotations

import hashlib
import zlib
from collections.abc import Callable
from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID

import pytest
from patentpilot.adapters.chemistry import RdkitChemistryService
from patentpilot.adapters.chemistry import rdkit_service as adapter_module
from patentpilot.domain.inputs import InputSnapshot, StructureInput, UserInventionInput
from patentpilot.domain.provenance import InputFieldReference
from patentpilot.domain.structures import (
    MAX_PNG_BYTES,
    DepictionFailure,
    DepictionFailureCode,
    RenderedPng,
    ValidStructureAssessment,
)
from PIL import Image

SnapshotFactory = Callable[..., InputSnapshot]


def _assessed(
    service: RdkitChemistryService,
    snapshot_factory: SnapshotFactory,
    smiles: str,
) -> tuple[InputSnapshot, ValidStructureAssessment]:
    snapshot = snapshot_factory(smiles)
    result = service.assess(snapshot)
    assert isinstance(result, ValidStructureAssessment)
    return snapshot, result


def _chunks(content: bytes) -> tuple[bytes, ...]:
    offset = 8
    chunks: list[bytes] = []
    while offset < len(content):
        length = int.from_bytes(content[offset : offset + 4], "big")
        chunk_type = content[offset + 4 : offset + 8]
        data_end = offset + 8 + length
        expected_crc = int.from_bytes(content[data_end : data_end + 4], "big")
        assert zlib.crc32(content[offset + 4 : data_end]) & 0xFFFFFFFF == expected_crc
        chunks.append(chunk_type)
        offset = data_end + 4
        if chunk_type == b"IEND":
            break
    assert offset == len(content)
    return tuple(chunks)


def _insert_chunk_before_iend(content: bytes, chunk_type: bytes, data: bytes) -> bytes:
    iend_offset = content.rfind(b"\x00\x00\x00\x00IEND")
    assert iend_offset > 0
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    chunk = len(data).to_bytes(4, "big") + chunk_type + data + crc.to_bytes(4, "big")
    return content[:iend_offset] + chunk + content[iend_offset:]


def test_depiction_is_deterministic_bounded_rgb_png_without_metadata(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    snapshot, structure = _assessed(
        chemistry_service,
        chemistry_snapshot_factory,
        "c1ccc2[nH]c3ccccc3c2c1",
    )

    first = chemistry_service.depict_png(snapshot, structure)
    second = chemistry_service.depict_png(snapshot, structure)

    assert isinstance(first, RenderedPng)
    assert isinstance(second, RenderedPng)
    content = first.png_bytes.get_secret_value()
    assert content == second.png_bytes.get_secret_value()
    assert len(content) <= 1_048_576
    assert first.width == 600
    assert first.height == 400
    assert first.color_mode == "RGB"
    assert first.frame_count == 1
    assert hashlib.sha256(content).hexdigest() == first.png_sha256
    assert set(_chunks(content)) <= {b"IHDR", b"bKGD", b"IDAT", b"IEND"}
    assert not ({b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"iCCP"} & set(_chunks(content)))
    assert b"rdkitPKL" not in content
    assert "png_bytes" not in repr(first)

    with Image.open(BytesIO(content), formats=("PNG",)) as image:
        image.load()
        assert image.size == (600, 400)
        assert image.mode == "RGB"
        assert getattr(image, "n_frames", 1) == 1
        assert not getattr(image, "is_animated", False)


def test_canonical_aliases_have_identical_depictions(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    first_snapshot, first = _assessed(chemistry_service, chemistry_snapshot_factory, "OC")
    second_snapshot, second = _assessed(chemistry_service, chemistry_snapshot_factory, "CO")

    first_png = chemistry_service.depict_png(first_snapshot, first)
    second_png = chemistry_service.depict_png(second_snapshot, second)

    assert isinstance(first_png, RenderedPng)
    assert isinstance(second_png, RenderedPng)
    assert first_png.png_bytes.get_secret_value() == second_png.png_bytes.get_secret_value()


def test_png_validator_rejects_crc_metadata_trailing_and_truncated_content(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    snapshot, valid = _assessed(chemistry_service, chemistry_snapshot_factory, "CCO")
    rendered = chemistry_service.depict_png(snapshot, valid)
    assert isinstance(rendered, RenderedPng)
    content = rendered.png_bytes.get_secret_value()

    idat_offset = content.index(b"IDAT")
    crc_tampered = bytearray(content)
    crc_tampered[idat_offset + 4] ^= 1
    metadata_injected = _insert_chunk_before_iend(content, b"tEXt", b"note\x00blocked")

    for invalid in (
        bytes(crc_tampered),
        metadata_injected,
        content + b"trailing",
        content[:-1],
    ):
        with pytest.raises(adapter_module._PngValidationError):
            adapter_module._validate_png_chunks(invalid)

    with pytest.raises(adapter_module._PngBudgetExceeded):
        adapter_module._validate_png_chunks(b"X" * (MAX_PNG_BYTES + 1))


@pytest.mark.parametrize(
    ("mode", "size", "color"),
    (
        ("RGBA", (600, 400), (255, 255, 255, 255)),
        ("RGB", (599, 400), "white"),
        ("RGB", (600, 400), "white"),
    ),
)
def test_png_decoder_rejects_wrong_mode_size_and_blank_images(
    mode: str,
    size: tuple[int, int],
    color: str | tuple[int, int, int, int],
) -> None:
    buffer = BytesIO()
    Image.new(mode, size, color).save(buffer, format="PNG")

    with pytest.raises(adapter_module._PngValidationError):
        adapter_module._validate_png_decode(buffer.getvalue())


def test_constructed_identity_bypass_is_revalidated_before_drawing(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    snapshot, valid = _assessed(chemistry_service, chemistry_snapshot_factory, "CCO")
    tampered = ValidStructureAssessment.model_construct(
        **{
            **valid.__dict__,
            "canonical_isomeric_smiles": "CO",
        }
    )

    result = chemistry_service.depict_png(snapshot, tampered)

    assert isinstance(result, DepictionFailure)
    assert result.code is DepictionFailureCode.DEPICTION_IDENTITY_MISMATCH


def test_depiction_rejects_stale_snapshot_and_tampered_source_binding(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    snapshot, valid = _assessed(chemistry_service, chemistry_snapshot_factory, "CCO")
    other_snapshot = chemistry_snapshot_factory(
        "CCO",
        snapshot_id=UUID("00000000-0000-0000-0000-000000000499"),
    )
    wrong_hash_reference = InputFieldReference(
        case_id=valid.case_id,
        snapshot_id=valid.snapshot_id,
        field_path=valid.source_reference.field_path,
        value_sha256="0" * 64,
    )
    wrong_hash = ValidStructureAssessment.model_construct(
        **{
            **valid.__dict__,
            "source_reference": wrong_hash_reference,
        }
    )
    wrong_case = ValidStructureAssessment.model_construct(
        **{
            **valid.__dict__,
            "case_id": UUID("00000000-0000-0000-0000-000000000498"),
        }
    )

    for candidate_snapshot, candidate_structure in (
        (other_snapshot, valid),
        (snapshot, wrong_hash),
        (snapshot, wrong_case),
    ):
        result = chemistry_service.depict_png(candidate_snapshot, candidate_structure)
        assert isinstance(result, DepictionFailure)
        assert result.code is DepictionFailureCode.DEPICTION_IDENTITY_MISMATCH
        assert result.source_reference.case_id == candidate_snapshot.case_id
        assert result.source_reference.snapshot_id == candidate_snapshot.snapshot_id


def test_depiction_reassesses_raw_source_before_accepting_forged_canonical() -> None:
    service = RdkitChemistryService()
    bad_snapshot = InputSnapshot.from_user_input(
        case_id=UUID("00000000-0000-0000-0000-000000000401"),
        case_version=1,
        snapshot_id=UUID("00000000-0000-0000-0000-000000000402"),
        created_at=datetime(2099, 4, 1, tzinfo=UTC),
        user_input=UserInventionInput(structure=StructureInput(smiles="C1CC")),
    )
    good_snapshot = InputSnapshot.from_user_input(
        case_id=bad_snapshot.case_id,
        case_version=1,
        snapshot_id=bad_snapshot.snapshot_id,
        created_at=bad_snapshot.created_at,
        user_input=UserInventionInput(structure=StructureInput(smiles="CCO")),
    )
    good = service.assess(good_snapshot)
    assert isinstance(good, ValidStructureAssessment)
    bad_reference = bad_snapshot.representative_smiles_reference()
    assert bad_reference is not None
    forged = ValidStructureAssessment(
        **{
            **good.model_dump(mode="python"),
            "source_reference": bad_reference,
        }
    )

    result = service.depict_png(bad_snapshot, forged)

    assert isinstance(result, DepictionFailure)
    assert result.code is DepictionFailureCode.DEPICTION_IDENTITY_MISMATCH


def test_current_tool_version_is_part_of_depiction_identity(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
) -> None:
    snapshot, valid = _assessed(chemistry_service, chemistry_snapshot_factory, "CCO")
    different_tool = ValidStructureAssessment.model_construct(
        **{
            **valid.__dict__,
            "tool_version": "2026.03.2",
        }
    )

    result = chemistry_service.depict_png(snapshot, different_tool)

    assert isinstance(result, DepictionFailure)
    assert result.code is DepictionFailureCode.DEPICTION_IDENTITY_MISMATCH


def test_render_failure_returns_no_partial_png(
    chemistry_service: RdkitChemistryService,
    chemistry_snapshot_factory: SnapshotFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot, valid = _assessed(chemistry_service, chemistry_snapshot_factory, "CCO")

    def fail_render(_molecule: object) -> bytes:
        raise RuntimeError("synthetic depiction failure")

    monkeypatch.setattr(adapter_module, "_render_png", fail_render)
    result = chemistry_service.depict_png(snapshot, valid)

    assert isinstance(result, DepictionFailure)
    assert result.code is DepictionFailureCode.DEPICTION_FAILED
    assert not hasattr(result, "png_bytes")
