"""Dependency-free storage helpers used by the check-in automations.

Two kinds of local files are used:

* JSON Lines (``.jsonl``) for append-only audit data. Each line is one record
  and duplicate IDs are skipped.
* A single JSON object for the chat lookup table. Updates are written
  atomically so a crash never leaves a half-written file.

A small lock file protects concurrent writers (for example, several n8n
executions appending a response at the same time).
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

DEFAULT_LOCK_TIMEOUT = 10.0
DEFAULT_STALE_LOCK_SECONDS = 60.0
EMAIL_RE = re.compile(r"\b[^@\s]+@[^@\s]+\.[^@\s]+\b")
BEARER_RE = re.compile(r"\b(?:Bearer\s+)?[A-Za-z0-9_-]{30,}\b")


class StorageError(Exception):
    """A local data file could not be read or written safely."""


@contextmanager
def file_lock(
    lock_path: str | Path,
    timeout: float = DEFAULT_LOCK_TIMEOUT,
    stale_after: float = DEFAULT_STALE_LOCK_SECONDS,
) -> Iterator[None]:
    """Hold an exclusive lock for the duration of the ``with`` block.

    ``O_CREAT | O_EXCL`` works on Windows and POSIX. A lock older than
    ``stale_after`` seconds is assumed to be left over by a crashed process and
    removed, so one crash cannot block the daily run forever.
    """
    path = Path(lock_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    descriptor: int | None = None

    while True:
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(descriptor, f"{os.getpid()} {time.time()}".encode("ascii"))
            break
        except (FileExistsError, PermissionError):
            # On Windows a lock file that another process is deleting can raise
            # PermissionError instead of FileExistsError. Both mean "someone
            # else holds the lock", so retry rather than failing the run.
            try:
                age = time.time() - path.stat().st_mtime
                if age > stale_after:
                    try:
                        path.unlink(missing_ok=True)
                    except OSError:
                        # Another process is releasing or removing it; retry.
                        pass
                    continue
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise StorageError(f"Could not inspect lock {path}: {exc}") from exc

            if time.monotonic() - started >= timeout:
                raise StorageError(
                    f"Timed out after {timeout:g}s waiting for lock {path}. "
                    "Another check-in process may still be running."
                )
            time.sleep(0.05)

    try:
        yield
    finally:
        if descriptor is not None:
            os.close(descriptor)
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def ensure_parent(path: str | Path) -> Path:
    """Create the parent folder and return the path as a ``Path``."""
    result = Path(path)
    result.parent.mkdir(parents=True, exist_ok=True)
    return result


def read_json_object(path: str | Path, default: Any = None) -> Any:
    """Read one JSON value, returning ``default`` when the file is missing."""
    file_path = Path(path)
    if not file_path.exists():
        return default
    try:
        # utf-8-sig also accepts files written by Windows tools that add a BOM.
        with file_path.open("r", encoding="utf-8-sig") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise StorageError(f"Could not read JSON file {file_path}: {exc}") from exc


def atomic_write_json(path: str | Path, data: Any) -> None:
    """Write JSON to a temporary file, then replace the target in one step."""
    file_path = ensure_parent(path)
    temporary = file_path.with_name(
        f"{file_path.name}.tmp-{os.getpid()}-{uuid.uuid4().hex}"
    )
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, file_path)
    except OSError as exc:
        raise StorageError(f"Could not write JSON file {file_path}: {exc}") from exc
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def update_json(
    path: str | Path,
    updater: Callable[[Any], Any],
    default: Any = None,
) -> Any:
    """Read, update, and atomically write a JSON file under a lock.

    ``updater`` receives the current value (or ``default``) and must return the
    new value. Returning the same object is fine; it is written either way.
    """
    file_path = Path(path)
    lock_path = file_path.with_name(f"{file_path.name}.lock")
    with file_lock(lock_path):
        current = read_json_object(file_path, default=default)
        updated = updater(current)
        atomic_write_json(file_path, updated)
        return updated


def _iter_jsonl(path: Path) -> Iterator[tuple[int, dict[str, Any]]]:
    """Yield ``(line_number, record)``, skipping blank and corrupt lines."""
    if not path.exists():
        return
    with path.open("r", encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle, start=1):
            text = line.strip()
            if not text:
                continue
            try:
                value = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                yield line_number, value


@dataclass
class AppendResult:
    """What happened when records were appended to a JSON Lines file."""

    added: list[dict[str, Any]]
    duplicates: int = 0
    invalid: int = 0

    @property
    def added_count(self) -> int:
        return len(self.added)


class JsonlStore:
    """Append-only JSON Lines file with de-duplication by one ID field."""

    def __init__(self, path: str | Path, id_field: str) -> None:
        self.path = Path(path)
        self.id_field = id_field

    def read(self) -> list[dict[str, Any]]:
        """Return every readable record, oldest first."""
        return [record for _, record in _iter_jsonl(self.path)]

    def existing_ids(self) -> set[str]:
        return {
            str(record.get(self.id_field))
            for record in self.read()
            if record.get(self.id_field) not in (None, "")
        }

    def append(self, records: Iterable[dict[str, Any]]) -> AppendResult:
        """Append records whose ID has not been seen before.

        The lock is held while the existing IDs are read and the new lines are
        written, so two processes cannot both accept the same record.
        """
        incoming = list(records)
        if not incoming:
            return AppendResult(added=[])

        ensure_parent(self.path)
        lock_path = self.path.with_name(f"{self.path.name}.lock")
        added: list[dict[str, Any]] = []
        duplicates = 0
        invalid = 0

        with file_lock(lock_path):
            seen = self.existing_ids()
            for record in incoming:
                identifier = str(record.get(self.id_field) or "").strip()
                if not identifier:
                    invalid += 1
                    continue
                if identifier in seen:
                    duplicates += 1
                    continue
                seen.add(identifier)
                added.append(record)

            if added:
                try:
                    with self.path.open("a", encoding="utf-8", newline="\n") as handle:
                        for record in added:
                            handle.write(
                                json.dumps(record, ensure_ascii=False, sort_keys=True)
                            )
                            handle.write("\n")
                        handle.flush()
                        os.fsync(handle.fileno())
                except OSError as exc:
                    raise StorageError(
                        f"Could not append to {self.path}: {exc}"
                    ) from exc

        return AppendResult(added=added, duplicates=duplicates, invalid=invalid)


def redact_email(value: str) -> str:
    """Hide an email address for a console or log line."""
    if "@" not in value:
        return "***"
    local, domain = value.split("@", 1)
    return f"{local[:1] or ''}***@{domain}"


def redact_text(value: Any, limit: int = 500) -> str:
    """Trim text and remove email addresses and token-like strings."""
    text = str(value or "").replace("\r", " ").replace("\n", " ").strip()
    text = EMAIL_RE.sub("[email]", text)
    text = BEARER_RE.sub("[redacted]", text)
    if len(text) > limit:
        text = text[: limit - 1] + "\u2026"
    return text
