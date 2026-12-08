"""SKILL.md runbook loader and validator (DESIGN section 10)."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import yaml
from pydantic import BaseModel

from ..config import get_settings

_LOG = logging.getLogger("opsagent.agent.skills")

_REPO_ROOT = Path(__file__).resolve().parents[3]
_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_MAX_DESCRIPTION_CHARS = 1024


class SkillError(Exception):
    """Raised when a skill is unknown or invalid."""


class SkillMeta(BaseModel):
    name: str
    description: str
    path: Path


def _skills_root(skills_dir: str | Path | None) -> Path:
    if skills_dir is not None:
        return Path(skills_dir)
    configured = Path(get_settings().skills_dir)
    return configured if configured.is_absolute() else _REPO_ROOT / configured


def _read_skill(path: Path) -> tuple[dict, str]:
    """Split a SKILL.md into frontmatter data and body markdown."""
    lines = path.read_text(encoding="utf-8").splitlines()
    markers = [index for index, line in enumerate(lines) if line.strip() == "---"]
    if len(markers) < 2:
        raise SkillError(f"{path}: missing YAML frontmatter")
    start, end = markers[0], markers[1]
    frontmatter = "\n".join(lines[start + 1 : end])
    body = "\n".join(lines[end + 1 :])
    try:
        data = yaml.safe_load(frontmatter) or {}
    except yaml.YAMLError as exc:
        raise SkillError(f"{path}: invalid YAML frontmatter: {exc}") from exc
    if not isinstance(data, dict):
        raise SkillError(f"{path}: frontmatter must be a mapping")
    return data, body


def _validate(folder: str, data: dict) -> tuple[str, str]:
    name = data.get("name")
    description = data.get("description")
    if not isinstance(name, str) or _NAME_RE.fullmatch(name) is None:
        raise SkillError(f"invalid skill name: {name!r}")
    if name != folder:
        raise SkillError(f"skill name {name!r} does not match folder {folder!r}")
    if not isinstance(description, str) or not description.strip():
        raise SkillError("description is missing or empty")
    if len(description) > _MAX_DESCRIPTION_CHARS:
        raise SkillError("description is longer than 1024 characters")
    return name, description


def list_skills(skills_dir: str | Path | None = None) -> list[SkillMeta]:
    """List valid skills; invalid ones are skipped with a logged warning."""
    root = _skills_root(skills_dir)
    if not root.is_dir():
        _LOG.warning("skills directory not found: %s", root)
        return []

    metas: list[SkillMeta] = []
    for path in sorted(root.glob("*/SKILL.md")):
        folder = path.parent.name
        try:
            data, _ = _read_skill(path)
            name, description = _validate(folder, data)
        except SkillError as exc:
            _LOG.warning("skipping invalid skill %s: %s", path, exc)
            continue
        metas.append(SkillMeta(name=name, description=description, path=path))

    metas.sort(key=lambda meta: meta.name)
    return metas


def load_skill(name: str, skills_dir: str | Path | None = None) -> str:
    """Return a skill's markdown body (without frontmatter)."""
    if not name or "/" in name or "\\" in name or _NAME_RE.fullmatch(name) is None:
        raise SkillError(f"invalid skill name: {name!r}")

    path = _skills_root(skills_dir) / name / "SKILL.md"
    if not path.is_file():
        raise SkillError(f"unknown skill: {name}")

    data, body = _read_skill(path)
    _validate(name, data)
    return body.strip()
