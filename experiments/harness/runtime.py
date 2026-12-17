"""Fixed synthetic process and task-owned fabricated-file lifecycle.

This module performs no AI inference and accepts no image or command inputs.
"""

from dataclasses import dataclass
import math
import hashlib
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time


class RunnerError(ValueError):
    """Safe fixed reason code; never a child-output payload."""


class WorkspaceError(ValueError):
    """Safe fixed reason code for fabricated-file lifecycle failures."""


_RUN_LOCK = threading.Lock()
_RUN_BROKEN = False


def _reap(process):
    """Kill if necessary, then observe actual exit within a cleanup bound."""
    if process.poll() is None:
        process.kill()
    try:
        return process.wait(timeout=2.0)
    except subprocess.TimeoutExpired as exc:
        raise RunnerError("CHILD_EXIT_UNCONFIRMED") from exc


@dataclass(frozen=True)
class RunResult:
    status: str
    returncode: int
    child_exited: bool
    elapsed_s: float
    simulated: bool = True


class SyntheticWorkspace:
    """Fresh flat temporary directory for fabricated bytes; not secure storage."""

    MAX_BYTES = 32 * 1024 * 1024

    def __init__(self, *, max_bytes=MAX_BYTES):
        if type(max_bytes) is not int or not 0 < max_bytes <= self.MAX_BYTES:
            raise WorkspaceError("INVALID_BYTE_LIMIT")
        self._root = Path(tempfile.mkdtemp(prefix="saree-synthetic-"))
        self._identity = self._root.stat()
        self._limit = max_bytes
        self._records = {}
        self.current_bytes = 0
        self.peak_bytes = 0
        self._closed = False

    @property
    def root(self):
        return self._root

    def _check_root(self):
        if self._closed:
            raise WorkspaceError("WORKSPACE_CLOSED")
        try:
            info = self._root.lstat()
        except OSError as exc:
            raise WorkspaceError("ROOT_CHANGED") from exc
        if (stat.S_ISLNK(info.st_mode) or _is_reparse(info)
                or info.st_dev != self._identity.st_dev or info.st_ino != self._identity.st_ino):
            raise WorkspaceError("ROOT_CHANGED")

    @staticmethod
    def _identifier(value):
        if not (isinstance(value, str) and 1 <= len(value) <= 64
                and value[0].isalpha() and all(c.isascii() and (c.isalnum() or c in "_-") for c in value)):
            return False
        return value.upper().split(".", 1)[0] not in {
            "CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }

    def _record_path(self, record_id):
        if not self._identifier(record_id):
            raise WorkspaceError("INVALID_RECORD_ID")
        path = self._root / record_id
        if path.parent.resolve() != self._root.resolve():
            raise WorkspaceError("PATH_OUTSIDE_ROOT")
        return path

    def write(self, record_id, data: bytes, *, parents=()):
        self._check_root()
        if type(data) is not bytes or not data or type(parents) is not tuple:
            raise WorkspaceError("INVALID_RECORD")
        if not all(self._identifier(parent) and parent in self._records for parent in parents):
            raise WorkspaceError("UNKNOWN_PARENT")
        path = self._record_path(record_id)
        if record_id in self._records or path.exists():
            raise WorkspaceError("DUPLICATE_RECORD")
        if self.current_bytes + len(data) > self._limit:
            raise WorkspaceError("BYTE_LIMIT")
        digest = hashlib.sha256(data).hexdigest()
        try:
            with path.open("xb") as stream:
                stream.write(data)
        except OSError as exc:
            raise WorkspaceError("WRITE_FAILED") from exc
        self._records[record_id] = (digest, parents, len(data))
        self.current_bytes += len(data)
        self.peak_bytes = max(self.peak_bytes, self.current_bytes)
        return digest

    def verify(self, record_id, expected_hash):
        self._check_root()
        if record_id not in self._records:
            return False
        if not isinstance(expected_hash, str) or len(expected_hash) != 64:
            raise WorkspaceError("INVALID_DIGEST")
        path = self._record_path(record_id)
        self._check_regular(path)
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != expected_hash:
            raise WorkspaceError("HASH_MISMATCH")
        return True

    @staticmethod
    def _check_regular(path):
        try:
            info = path.lstat()
        except OSError as exc:
            raise WorkspaceError("RECORD_MISSING") from exc
        if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or _is_reparse(info) or info.st_nlink != 1):
            raise WorkspaceError("UNSAFE_FILE")

    def delete_lineage(self, record_id):
        self._check_root()
        if record_id not in self._records:
            raise WorkspaceError("UNKNOWN_RECORD")
        selected = {record_id}
        changed = True
        while changed:
            changed = False
            for child, (_, parents, _) in self._records.items():
                if child not in selected and selected.intersection(parents):
                    selected.add(child)
                    changed = True
        def depth(item):
            children = [child for child, (_, parents, _) in self._records.items() if item in parents]
            return 1 + max((depth(child) for child in children), default=0)

        # Delete leaf descendants first so a later filesystem error leaves
        # the stable root identifier available for a truthful retry.
        ordered = sorted(selected, key=lambda item: (depth(item), item))
        paths = [self._record_path(key) for key in ordered]
        for path in paths:
            self._check_regular(path)
        removed = []
        for key, path in zip(ordered, paths):
            try:
                path.unlink()
            except OSError as exc:
                raise WorkspaceError("DELETE_FAILED") from exc
            _, _, size = self._records.pop(key)
            self.current_bytes -= size
            removed.append(key)
        if any(path.exists() for path in paths):
            raise WorkspaceError("DELETE_UNVERIFIED")
        return tuple(removed)

    def delete_path(self, path):
        self._check_root()
        candidate = Path(path)
        if candidate.parent.resolve() != self._root.resolve() or candidate.name not in self._records:
            raise WorkspaceError("PATH_OUTSIDE_ROOT")
        return self.delete_lineage(candidate.name)

    def close(self):
        self._check_root()
        actual = {item.name for item in self._root.iterdir()}
        if actual != set(self._records):
            raise WorkspaceError("UNKNOWN_FILES_PRESENT")
        for record_id in self._records:
            self._check_regular(self._record_path(record_id))
        shutil.rmtree(self._root)
        if self._root.exists():
            raise WorkspaceError("CLEANUP_UNVERIFIED")
        self._records.clear()
        self.current_bytes = 0
        self._closed = True

    def __enter__(self):
        self._check_root()
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()


def _is_reparse(info):
    return bool(getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


class SyntheticRunner:
    """One fixed local child globally; no arbitrary command/code interface.

    Deadlines include measured process creation, but the OS process-creation
    call itself cannot be interrupted by this Python watchdog. Child exit is
    verified separately; this is not GPU/provider cancellation or an OS sandbox.
    """

    def run(self, mode="complete", *, deadline_s=2.0, cancel_event=None):
        global _RUN_BROKEN
        if mode not in ("complete", "fail", "wait"):
            raise RunnerError("UNSUPPORTED_SYNTHETIC_MODE")
        if (type(deadline_s) not in (int, float)
                or not math.isfinite(deadline_s) or not 0 < deadline_s <= 5):
            raise RunnerError("INVALID_DEADLINE")
        if cancel_event is not None and not isinstance(cancel_event, threading.Event):
            raise RunnerError("INVALID_CANCELLATION_EVENT")
        if not _RUN_LOCK.acquire(blocking=False):
            raise RunnerError("CHILD_ALREADY_RUNNING")
        if _RUN_BROKEN:
            _RUN_LOCK.release()
            raise RunnerError("PRIOR_CHILD_EXIT_UNCONFIRMED")
        start = time.monotonic()
        process = None
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
                 "--synthetic-child", mode],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, shell=False,
            )
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    status = "cancelled"
                    break
                if process.poll() is not None:
                    status = "completed" if process.returncode == 0 else "failed"
                    break
                remaining = deadline_s - (time.monotonic() - start)
                if remaining <= 0:
                    status = "timeout"
                    break
                try:
                    process.wait(timeout=min(remaining, 0.025))
                except subprocess.TimeoutExpired:
                    pass
            returncode = _reap(process)
            return RunResult(status, returncode, process.poll() is not None,
                             time.monotonic() - start)
        finally:
            try:
                if process is not None and process.poll() is None:
                    _reap(process)
            finally:
                if process is not None and process.poll() is None:
                    _RUN_BROKEN = True
                _RUN_LOCK.release()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--synthetic-child":
        if sys.argv[2] == "complete":
            raise SystemExit(0)
        if sys.argv[2] == "fail":
            raise SystemExit(7)
        if sys.argv[2] == "wait":
            time.sleep(10)
            raise SystemExit(0)
    raise SystemExit(2)
