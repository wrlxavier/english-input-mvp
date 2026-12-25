"""In-memory ZIP archive packager implementing BundlePackager."""

import io
import zipfile
from collections.abc import Mapping


def _validate_entry_name(name: str) -> str:
    """Allow safe relative POSIX paths and reject traversal or absolute paths."""
    if not name or name != name.strip():
        raise ValueError(f"Invalid archive entry name: {name!r}.")
    if name.startswith("/") or name.endswith("/") or "\\" in name:
        raise ValueError(
            f"Archive entry name must be a safe relative POSIX path: {name!r}."
        )
    parts = name.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError(
            f"Archive entry name contains disallowed path segments: {name!r}."
        )
    return name


class InMemoryZipPackager:
    """Create compressed ZIP archives entirely in memory using ``io.BytesIO``."""

    def package(self, files: Mapping[str, bytes]) -> bytes:
        """Package the given relative-path-to-bytes mapping into ZIP bytes."""
        if not files:
            raise ValueError("Cannot create a ZIP bundle with no files.")

        buffer = io.BytesIO()
        with zipfile.ZipFile(
            buffer,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
        ) as archive:
            for raw_name, payload in files.items():
                entry_name = _validate_entry_name(raw_name)
                archive.writestr(entry_name, payload)

        return buffer.getvalue()
