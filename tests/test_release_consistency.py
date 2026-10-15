"""Guard release metadata and the checked-in agent-skill archive."""

import re
from hashlib import sha256
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "galdr-skill" / "galdr"


def _quoted_field(text: str, field: str) -> str:
    match = re.search(rf'(?m)^{re.escape(field)}\s*[:=]\s*"([^"\n]+)"\s*$', text)
    assert match is not None, f"missing {field} field"
    return match.group(1)


def test_cli_and_lock_versions_match_skill_packaging_revision_is_separate():
    project = (ROOT / "pyproject.toml").read_text().split("[project.urls]", 1)[0]
    skill = (SKILL_ROOT / "SKILL.md").read_text().split("---", 2)[1]
    lock = (ROOT / "uv.lock").read_text()
    self_package = lock.split('[[package]]\nname = "galdr"\n', 1)[1].split("[[package]]", 1)[0]

    expected = _quoted_field(project, "version")
    assert _quoted_field(skill, "version") == "0.7.3"
    assert expected == "0.7.2"
    assert _quoted_field(self_package, "version") == expected
    assert distribution("galdr").version == expected


def test_package_mit_and_skill_mit_zero_notices_are_separate():
    project = (ROOT / "pyproject.toml").read_text().split("[project.urls]", 1)[0]
    skill = (SKILL_ROOT / "SKILL.md").read_text().split("---", 2)[1]
    root_notice = (ROOT / "LICENSE").read_bytes()
    skill_notice = (SKILL_ROOT / "LICENSE.md").read_bytes()

    assert _quoted_field(project, "license") == "MIT"
    assert re.search(r"(?m)^license: MIT-0$", skill)
    assert root_notice.startswith(b"MIT License\n\nCopyright (c) 2025 Sellemain\n")
    assert b"The above copyright notice and this permission notice" in root_notice
    assert skill_notice.startswith(b"MIT No Attribution\n\nCopyright (c) 2025 Sellemain\n")
    assert b"The above copyright notice and this permission notice" not in skill_notice
    # SPDX MIT-0 text, with only its copyright placeholder filled in.
    assert (
        sha256(skill_notice).hexdigest()
        == "12fea5562af8803500b851069738254221e0c3ff4345d6292d357962892d91f4"
    )
    assert root_notice != skill_notice
    metadata = distribution("galdr").metadata
    assert "MIT" in {metadata.get("License-Expression"), metadata.get("License")}


def test_skill_bundle_matches_source_paths_and_bytes():
    source_files = {
        f"galdr/{path.relative_to(SKILL_ROOT).as_posix()}": path
        for path in SKILL_ROOT.rglob("*")
        if path.is_file()
    }
    assert set(source_files) == {
        "galdr/SKILL.md",
        "galdr/references/metrics.md",
        "galdr/LICENSE.md",
    }

    with ZipFile(ROOT / "galdr-skill" / "galdr.skill") as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
        assert len(names) == len(set(names))
        assert set(names) == set(source_files)
        for name, path in source_files.items():
            assert archive.read(name) == path.read_bytes(), name
