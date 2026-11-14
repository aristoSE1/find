from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_para_directories_exist() -> None:
    for name in ("inbox", "projects", "areas", "resources", "archive"):
        assert (ROOT / "brain" / name).is_dir()


def test_stage_one_has_ten_research_notes() -> None:
    notes = list((ROOT / "brain" / "resources" / "research").glob("*.md"))
    assert len(notes) >= 10


def test_approved_srs_is_preserved() -> None:
    srs = ROOT / "output" / "documents" / "YouTube_Video_Intelligence_MCP_SRS.docx"
    assert srs.is_file()
    assert srs.stat().st_size > 0


def test_ci_uses_supported_secret_scan_actions_and_full_history() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "permissions:\n  contents: read\n  pull-requests: read" in workflow
    assert "actions/checkout@v6" in workflow
    assert "actions/setup-python@v6" in workflow
    assert "gitleaks/gitleaks-action@v3" in workflow
    assert "fetch-depth: 0" in workflow
    assert "workflow_dispatch:" in workflow

