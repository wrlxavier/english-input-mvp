import io
import zipfile

import pytest

from infrastructure.packaging import InMemoryZipPackager

pytestmark = pytest.mark.unit


def test_zip_packager_creates_in_memory_archive_with_nested_artifacts() -> None:
    packager = InMemoryZipPackager()
    files = {
        "audio.mp3": b"fake-mp3",
        "01_dictation_cloze.pdf": b"%PDF-cloze",
        "02_full_text_slash_reading.pdf": b"%PDF-full",
        "artifacts/prompt_options.json": b"{}",
        "artifacts/prompt.txt": b"prompt",
        "artifacts/material.json": b"{}",
        "artifacts/audio_parts/turn_01.mp3": b"part-1",
    }

    archive_bytes = packager.package(files)

    with zipfile.ZipFile(io.BytesIO(archive_bytes), mode="r") as archive:
        assert archive.namelist() == list(files.keys())
        for name, expected in files.items():
            assert archive.read(name) == expected


@pytest.mark.parametrize(
    "bad_name",
    [
        "",
        "  ",
        "/abs/file.pdf",
        "trailing/",
        "../escape.pdf",
        "artifacts/../escape.pdf",
        "artifacts//double.pdf",
        "win\\path.pdf",
        ".",
        "artifacts/./file.txt",
    ],
)
def test_zip_packager_rejects_unsafe_entry_names(bad_name: str) -> None:
    packager = InMemoryZipPackager()
    with pytest.raises(ValueError):
        packager.package({bad_name: b"data"})


def test_zip_packager_rejects_empty_mapping() -> None:
    packager = InMemoryZipPackager()
    with pytest.raises(ValueError, match="no files"):
        packager.package({})
