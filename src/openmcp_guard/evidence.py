"""Bounded, append-only evidence for the bundled synthetic fixture.

This detects inconsistent evidence, not a malicious fixture that can forge it.
"""
import json
import os
import stat
from pathlib import Path

MAX_JOURNAL_BYTES = 256 * 1024

class EvidenceError(RuntimeError):
    """Evidence is missing, inconsistent, or outside the supported limits."""

def _unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise EvidenceError("duplicate evidence key")
        result[k] = v
    return result

class Journal:
    def __init__(self, path: Path):
        self.path = path
        self._previous = b""
        self._identity = None
        try:
            if self._read():
                raise EvidenceError("journal must initially be empty")
        except OSError as exc:
            raise EvidenceError("journal unavailable") from exc

    def _read(self) -> bytes:
        flags = (os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
                 | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
        fd = os.open(self.path, flags)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise EvidenceError("journal must be a regular file")
            identity = (info.st_dev, info.st_ino)
            if self._identity is None:
                self._identity = identity
            elif identity != self._identity:
                raise EvidenceError("journal was replaced")
            raw = stream.read(MAX_JOURNAL_BYTES + 1)
        if len(raw) > MAX_JOURNAL_BYTES:
            raise EvidenceError("journal exceeds size limit")
        return raw

    def observe(self, case_id: str, tool: str) -> int:
        raw = self._read()
        if not raw.startswith(self._previous):
            raise EvidenceError("journal was changed or truncated")
        delta = raw[len(self._previous):]
        if delta and not delta.endswith(b"\n"):
            raise EvidenceError("incomplete evidence record")
        count = 0
        for line in delta.splitlines():
            try:
                event = json.loads(line, object_pairs_hook=_unique_pairs)
            except (ValueError, UnicodeError, RecursionError) as exc:
                raise EvidenceError("invalid evidence record") from exc
            if (not isinstance(event, dict) or set(event) != {"case_id", "tool"}
                    or event["case_id"] != case_id or event["tool"] != tool):
                raise EvidenceError("unexpected execution evidence")
            count += 1
        self._previous = raw
        return count

    def verify_complete(self):
        if self._read() != self._previous:
            raise EvidenceError("unattributed execution after last observation")
