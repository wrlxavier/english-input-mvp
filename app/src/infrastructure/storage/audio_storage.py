"""Filesystem-backed audio storage adapter for optional session audio."""

from pathlib import Path
from typing import Final

from application.ports import StoredAudio
from domain import InvalidAudioExtensionError, SessionId
from infrastructure.storage._paths import atomic_write_bytes, resolve_session_dir

ALLOWED_AUDIO_EXTENSIONS: Final[tuple[str, ...]] = (".mp3", ".wav", ".m4a")
AUDIO_BASENAME: Final[str] = "audio"


def _validated_extension(filename: str) -> str:
    # Strip any directory components by inspecting only the suffix of the leaf name.
    leaf = Path(filename).name
    extension = Path(leaf).suffix.lower()
    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise InvalidAudioExtensionError(extension, ALLOWED_AUDIO_EXTENSIONS)
    return extension


class FileSystemAudioStorage:
    """Save optional session audio files as ``audio.<ext>`` inside session folders."""

    def __init__(self, study_data_dir: Path) -> None:
        """Initialize audio storage rooted at ``study_data_dir``."""
        self._study_data_dir = study_data_dir

    def save(self, session_id: SessionId, *, filename: str, content: bytes) -> str:
        """Atomically save audio bytes as ``audio.<ext>`` and return its filename."""
        extension = _validated_extension(filename)
        session_dir = resolve_session_dir(self._study_data_dir, session_id)
        stored_name = f"{AUDIO_BASENAME}{extension}"
        target_path = (session_dir / stored_name).resolve()
        if target_path.parent != session_dir.resolve():
            raise InvalidAudioExtensionError(extension, ALLOWED_AUDIO_EXTENSIONS)

        atomic_write_bytes(target_path, content)
        for other_ext in ALLOWED_AUDIO_EXTENSIONS:
            if other_ext != extension:
                (session_dir / f"{AUDIO_BASENAME}{other_ext}").unlink(missing_ok=True)
        return stored_name

    def exists(self, session_id: SessionId) -> bool:
        """Return whether an audio file exists for ``session_id``."""
        return self._find_audio_path(session_id) is not None

    def get(self, session_id: SessionId) -> StoredAudio | None:
        """Read the stored audio file for ``session_id``, or return None."""
        audio_path = self._find_audio_path(session_id)
        if audio_path is None:
            return None
        return StoredAudio(
            filename=audio_path.name,
            content=audio_path.read_bytes(),
        )

    def delete(self, session_id: SessionId) -> None:
        """Remove any stored audio file for ``session_id``."""
        session_dir = resolve_session_dir(self._study_data_dir, session_id)
        for ext in ALLOWED_AUDIO_EXTENSIONS:
            (session_dir / f"{AUDIO_BASENAME}{ext}").unlink(missing_ok=True)

    def _find_audio_path(self, session_id: SessionId) -> Path | None:
        session_dir = resolve_session_dir(self._study_data_dir, session_id)
        for ext in ALLOWED_AUDIO_EXTENSIONS:
            candidate = session_dir / f"{AUDIO_BASENAME}{ext}"
            if candidate.is_file():
                return candidate
        return None
