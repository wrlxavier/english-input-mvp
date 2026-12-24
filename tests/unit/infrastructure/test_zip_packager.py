import io
import zipfile

import pytest

from infrastructure.packaging import InMemoryZipPackager

pytestmark = pytest.mark.unit


def test_zip_packager_creates_in_memory_archive_with_exact_entries() -> None:
    packager = InMemoryZipPackager()
    files = {
        "audio.mp3": b"fake-mp3",
        "01_dictation_cloze.pdf": b"%PDF-cloze",
        "02_full_text_slash_reading.pdf": b"%PDF-full",
    }

    archive_bytes = packager.package(files)

    with zipfile.ZipFile(io.BytesIO(archive_bytes), mode="r") as archive:
        assert archive.namelist() == [
            "audio.mp3",
            "01_dictation_cloze.pdf",
            "02_full_text_slash_reading.pdf",
        ]
        for name, expected in files.items():
            assert archive.read(name) == expected


@pytest.mark.parametrize(
    "bad_name",
    ["", "  ", "nested/file.pdf", "../escape.pdf", "win\\path.pdf", "."],
)
def test_zip_packager_rejects_unsafe_entry_names(bad_name: str) -> None:
    packager = InMemoryZipPackager()
    with pytest.raises(ValueError):
        packager.package({bad_name: b"data"})


def test_zip_packager_rejects_empty_mapping() -> None:
    packager = InMemoryZipPackager()
    with pytest.raises(ValueError, match="no files"):
        packager.package({})
