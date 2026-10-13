"""Guard release metadata and the checked-in agent-skill archive."""

import re
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "galdr-skill" / "galdr"


def _quoted_field(text: str, field: str) -> str:
    match = re.search(rf'(?m)^{re.escape(field)}\s*[:=]\s*"([^"\n]+)"\s*$', text)
    assert match is not None, f"missing {field} field"
    return match.group(1)


def test_package_skill_and_lock_versions_match():
    project = (ROOT / "pyproject.toml").read_text().split("[project.urls]", 1)[0]
    skill = (SKILL_ROOT / "SKILL.md").read_text().split("---", 2)[1]
    lock = (ROOT / "uv.lock").read_text()
    self_package = lock.split('[[package]]\nname = "galdr"\n', 1)[1].split("[[package]]", 1)[0]

    expected = _quoted_field(project, "version")
    assert _quoted_field(skill, "version") == expected
    assert _quoted_field(self_package, "version") == expected
    assert distribution("galdr").version == expected


def test_package_skill_and_notice_use_mit():
    project = (ROOT / "pyproject.toml").read_text().split("[project.urls]", 1)[0]
    skill = (SKILL_ROOT / "SKILL.md").read_text().split("---", 2)[1]
    notice = (ROOT / "LICENSE").read_bytes()

    assert _quoted_field(project, "license") == "MIT"
    assert re.search(r"(?m)^license: MIT$", skill)
    assert notice.startswith(b"MIT License\n")
    assert (SKILL_ROOT / "LICENSE").read_bytes() == notice
    metadata = distribution("galdr").metadata
    assert "MIT" in {metadata.get("License-Expression"), metadata.get("License")}


def test_skill_bundle_matches_source_paths_and_bytes():
    source_files = {
        f"galdr/{path.relative_to(SKILL_ROOT).as_posix()}": path
        for path in SKILL_ROOT.rglob("*")
        if path.is_file()
    }
    assert "galdr/LICENSE" in source_files

    with ZipFile(ROOT / "galdr-skill" / "galdr.skill") as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
        assert len(names) == len(set(names))
        assert set(names) == set(source_files)
        for name, path in source_files.items():
            assert archive.read(name) == path.read_bytes(), name
