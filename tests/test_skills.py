"""Unit tests for the SKILL.md loader (no Cassandra)."""

from __future__ import annotations

from pathlib import Path

import pytest

from opsagent.agent.skills import SkillError, list_skills, load_skill


def _write_skill(
    base: Path,
    folder: str,
    *,
    name: str | None = None,
    description: str = "A useful runbook.",
    body: str = "# Body\n\nDo the thing.",
) -> Path:
    directory = base / folder
    directory.mkdir(parents=True, exist_ok=True)
    declared_name = folder if name is None else name
    path = directory / "SKILL.md"
    path.write_text(
        f"---\nname: {declared_name}\ndescription: {description}\n---\n{body}\n",
        encoding="utf-8",
    )
    return path


def test_lists_valid_skill(tmp_path: Path) -> None:
    _write_skill(tmp_path, "my-skill")
    metas = list_skills(tmp_path)
    assert [meta.name for meta in metas] == ["my-skill"]
    assert metas[0].description == "A useful runbook."
    assert metas[0].path == tmp_path / "my-skill" / "SKILL.md"


def test_skips_name_not_matching_folder(tmp_path: Path) -> None:
    _write_skill(tmp_path, "folder-a", name="other-name")
    assert list_skills(tmp_path) == []


def test_skips_bad_name(tmp_path: Path) -> None:
    _write_skill(tmp_path, "bad_name", name="bad_name")
    assert list_skills(tmp_path) == []


def test_skips_missing_description(tmp_path: Path) -> None:
    directory = tmp_path / "no-desc"
    directory.mkdir()
    (directory / "SKILL.md").write_text("---\nname: no-desc\n---\n# Body\n", encoding="utf-8")
    assert list_skills(tmp_path) == []


def test_body_excludes_frontmatter(tmp_path: Path) -> None:
    _write_skill(tmp_path, "my-skill", body="# High CPU\n\nDo x.")
    body = load_skill("my-skill", tmp_path)
    assert body.startswith("# High CPU")
    assert "---" not in body
    assert "name:" not in body
    assert "description:" not in body


def test_path_traversal_rejected(tmp_path: Path) -> None:
    _write_skill(tmp_path, "my-skill")
    for bad_name in ("../evil", "a/b", "..", "foo\\bar", "/etc/passwd"):
        with pytest.raises(SkillError):
            load_skill(bad_name, tmp_path)


def test_unknown_skill_raises(tmp_path: Path) -> None:
    with pytest.raises(SkillError):
        load_skill("does-not-exist", tmp_path)


def test_real_skills_folder_has_four_shipped_skills() -> None:
    names = {meta.name for meta in list_skills()}
    assert names == {
        "high-cpu-triage",
        "disk-full-cleanup",
        "service-down-recovery",
        "memory-leak-diagnosis",
    }
    assert all(meta.description for meta in list_skills())
