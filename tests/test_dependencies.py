"""Production dependencies must be declared identically in both files (D18).

Vercel installs them from pyproject.toml; local setup uses requirements.txt.
"""

import pathlib
import tomllib

ROOT = pathlib.Path(__file__).parents[1]


def requirement_lines(path: pathlib.Path) -> list[str]:
    lines = []
    for raw in path.read_text("utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line and not line.startswith("-"):
            lines.append(line)
    return lines


def test_pyproject_declares_the_same_pinned_dependencies_as_requirements() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    declared = project["dependencies"]
    assert sorted(declared) == sorted(requirement_lines(ROOT / "requirements.txt"))


def test_production_dependencies_are_pinned() -> None:
    for line in requirement_lines(ROOT / "requirements.txt"):
        assert "==" in line, f"{line} is not pinned"


def test_dev_requirements_include_production_requirements() -> None:
    text = (ROOT / "requirements-dev.txt").read_text("utf-8")
    assert "-r requirements.txt" in text
