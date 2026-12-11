"""Tiny JSON-on-disk cache. Every GitHub and LLM response goes through it,
so repeated runs are fast and free."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any


class DiskCache:
    def __init__(self, root: Path | str, enabled: bool = True):
        self.root = Path(root)
        self.enabled = enabled

    def _path(self, namespace: str, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:40]
        return self.root / namespace / f"{digest}.json"

    def get(self, namespace: str, key: str, max_age: float | None = None) -> Any | None:
        """Return the cached value, or None if missing, unreadable or older than max_age seconds."""
        if not self.enabled:
            return None
        path = self._path(namespace, key)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict) or data.get("key") != key:
            return None  # hash collision or foreign file: treat as a miss
        if max_age is not None and time.time() - float(data.get("ts", 0)) > max_age:
            return None
        return data.get("value")

    def set(self, namespace: str, key: str, value: Any) -> None:
        if not self.enabled:
            return
        path = self._path(namespace, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"ts": time.time(), "key": key, "value": value}, ensure_ascii=False)
        # Write to a temp file and rename, so readers never see half a file.
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(payload)
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
