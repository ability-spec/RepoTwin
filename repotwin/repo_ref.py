"""Parse 'owner/repo' out of whatever the user pasted.

Accepts:  owner/repo
          https://github.com/owner/repo
          github.com/owner/repo/tree/main/src     (deep links)
          https://yourdomain.com/owner/repo/approach   (our own URLs)
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# GitHub owner: letters, digits, single hyphens, max 39 chars, cannot start with '-'.
_OWNER = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})"
# Repo name: letters, digits, '.', '_', '-', max 100 chars.
_REPO = r"[A-Za-z0-9._-]{1,100}"
_FULL = re.compile(rf"^(?P<owner>{_OWNER})/(?P<repo>{_REPO})$")


class InvalidRepoRef(ValueError):
    """The text does not contain a valid owner/repo."""


@dataclass(frozen=True)
class RepoRef:
    owner: str
    name: str

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    def __str__(self) -> str:
        return self.full_name


def parse_repo_ref(text: str) -> RepoRef:
    s = (text or "").strip()
    s = re.sub(r"^[a-z][a-z0-9+.-]*://", "", s, flags=re.IGNORECASE)
    s = s.split("?", 1)[0].split("#", 1)[0]
    parts = [p for p in s.split("/") if p]
    # Drop a leading host ("github.com", "www.github.com", "gittwin.dev", ...).
    # GitHub owners never contain dots, so a dot means it's a host.
    if parts and "." in parts[0]:
        parts = parts[1:]
    if len(parts) < 2:
        raise InvalidRepoRef(f"expected owner/repo, got {text!r}")
    owner, name = parts[0], parts[1]
    if name.endswith(".git"):
        name = name[: -len(".git")]
    if name in {".", ".."} or not _FULL.match(f"{owner}/{name}"):
        raise InvalidRepoRef(f"not a valid GitHub repo: {text!r}")
    return RepoRef(owner=owner, name=name)
