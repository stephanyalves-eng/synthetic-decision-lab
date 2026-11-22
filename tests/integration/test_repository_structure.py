"""Repository contract: every project is scaffolded, specified and consistently named."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = [
    "01-sdl-risk",
    "02-sdl-flow",
    "03-sdl-control",
    "04-sdl-performance",
    "05-sdl-integrity",
    "06-sdl-quality",
    "07-sdl-inventory",
    "08-sdl-liquidity",
]
PROJECT_DIRS = [
    "data/raw",
    "data/staging",
    "data/curated",
    "data/ground_truth",
    "src/generation",
    "src/transformations",
    "src/analytics",
    "src/simulation",
    "sql",
    "notebooks",
    "powerbi/model",
    "powerbi/dax",
    "powerbi/powerquery",
    "powerbi/themes",
    "powerbi/report",
    "tests",
    "docs",
    "assets/dashboard-previews",
    "assets/diagrams",
    "assets/publication",
    "reports/quality",
    "reports/evaluation",
    "reports/executive",
]
PROJECT_FILES = ["README.md", "PROJECT_SPEC.md", "requirements.txt", "config.yaml"]
SPEC_SECTIONS = [
    "## Business objective",
    "## Synthetic data scope",
    "## Main entities",
    "## Key metrics",
    "## Analytical methods",
    "## Power BI pages",
    "## Acceptance criteria",
    "## Implementation backlog",
    "## Status",
]
ROOT_DOCS = [
    "README.md",
    "LICENSE",
    "pyproject.toml",
    ".gitignore",
    ".env.example",
    "Makefile",
    "CLAUDE.md",
    "DECISIONS.md",
    "CHANGELOG.md",
    "DATA_GOVERNANCE.md",
    "QUALITY_REPORT.md",
    "RELEASE_CHECKLIST.md",
    "docs/roadmap.md",
    "docs/backlog.md",
    ".github/workflows/ci.yml",
]


@pytest.mark.parametrize("name", ROOT_DOCS)
def test_root_documents_exist(name):
    assert (ROOT / name).is_file(), name


@pytest.mark.parametrize("project", PROJECTS)
def test_project_scaffold_complete(project):
    base = ROOT / "projects" / project
    for d in PROJECT_DIRS:
        assert (base / d).is_dir(), f"{project}/{d}"
    for f in PROJECT_FILES:
        assert (base / f).is_file(), f"{project}/{f}"
    for f in ["data_dictionary", "kpi_catalog", "assumptions", "architecture", "model_card"]:
        assert (base / "docs" / f"{f}.md").is_file(), f"{project}/docs/{f}.md"


@pytest.mark.parametrize("project", PROJECTS)
def test_project_spec_has_required_sections_and_status(project):
    text = (ROOT / "projects" / project / "PROJECT_SPEC.md").read_text(encoding="utf-8")
    for section in SPEC_SECTIONS:
        assert section in text, f"{project}: missing {section}"
    assert "Not started" in text  # no completion may be claimed in Phase 1


@pytest.mark.parametrize("project", PROJECTS)
def test_project_config_declares_project_and_inherits_base(project):
    import yaml

    cfg = yaml.safe_load((ROOT / "projects" / project / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["project"]["id"] == project
    assert cfg["project"]["inherits"] == "configs/base.yaml"
    assert cfg["entities_demo"], "demo-scale entity counts must be configured"


def test_no_legacy_brand_name_in_tracked_text():
    legacy = "OPERIS".lower()
    offenders = []
    for path in ROOT.rglob("*"):
        if (
            path.is_file()
            and ".venv" not in path.parts
            and ".git" not in path.parts
            and path.suffix in {".md", ".py", ".yaml", ".yml", ".toml", ".txt"}
            and legacy in path.read_text(encoding="utf-8", errors="ignore").lower()
        ):
            offenders.append(path.relative_to(ROOT).as_posix())
    allowed = {"DECISIONS.md", "CHANGELOG.md", "tests/integration/test_repository_structure.py"}
    assert not [o for o in offenders if o not in allowed], offenders
