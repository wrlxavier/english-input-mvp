"""Port contract for packaging generated study assets into a ZIP archive."""

from collections.abc import Mapping
from typing import Protocol


class BundlePackager(Protocol):
    """Package named binary artifacts into a single archive byte payload."""

    def package(self, files: Mapping[str, bytes]) -> bytes:
        """Return archive bytes containing the provided filename-to-bytes map."""
