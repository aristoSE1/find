"""Validate the Stage 1 repository contract without network access."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEARCH_DIR = ROOT / "brain" / "resources" / "research"
REQUIRED_PATHS = (
    ROOT / "AGENTS.md",
    ROOT / "README.md",
    ROOT / "brain" / "index.md",
    ROOT / "brain" / "log.md",
    ROOT / "brain" / "inbox",
    ROOT / "brain" / "projects",
    ROOT / "brain" / "areas",
    ROOT / "brain" / "resources",
    ROOT / "brain" / "archive",
    ROOT / "docs" / "development-plan.md",
    ROOT / "docs" / "adr" / "README.md",
    ROOT / "docs" / "traceability.md",
    ROOT / "docs" / "skill-evaluations.md",
    ROOT / "docs" / "skill-evaluations" / "stage-1-results.md",
    ROOT / ".agents" / "skills" / "brain-ingest" / "SKILL.md",
    ROOT / "output" / "documents" / "YouTube_Video_Intelligence_MCP_SRS.docx",
)
WIKILINK = re.compile(r"\[\[([^\]|#]+)")


def note_names() -> set[str]:
    return {path.stem for path in (ROOT / "brain").rglob("*.md")}


def validate_required_paths(errors: list[str]) -> None:
    for path in REQUIRED_PATHS:
        if not path.exists():
            errors.append(f"Missing required path: {path.relative_to(ROOT)}")


def validate_research(errors: list[str]) -> None:
    notes = sorted(RESEARCH_DIR.glob("*.md"))
    if len(notes) < 10:
        errors.append(f"Expected at least 10 research notes, found {len(notes)}")

    log = (ROOT / "brain" / "log.md").read_text(encoding="utf-8")
    for note in notes:
        content = note.read_text(encoding="utf-8")
        for marker in ("ingested_by: brain-ingest", "source:", "requirements:"):
            if marker not in content:
                errors.append(f"{note.relative_to(ROOT)} is missing {marker!r}")
        if f"[[{note.stem}]]" not in log:
            errors.append(f"brain/log.md does not record {note.stem!r}")


def validate_wikilinks(errors: list[str]) -> None:
    known = note_names()
    for path in (ROOT / "brain").rglob("*.md"):
        content = path.read_text(encoding="utf-8")
        for target in WIKILINK.findall(content):
            if target.strip() not in known:
                errors.append(
                    f"Broken wikilink in {path.relative_to(ROOT)}: [[{target.strip()}]]"
                )


def validate_skill(errors: list[str]) -> None:
    known = note_names()
    for name in ("brain-ingest", "brain-refine", "brain-query", "local-check", "video-to-playlist"):
        skill = ROOT / ".agents" / "skills" / name / "SKILL.md"
        if not skill.is_file():
            errors.append(f"Missing {name} skill")
            continue
        content = skill.read_text(encoding="utf-8-sig")
        if not content.startswith(f"---\nname: {name}\ndescription: "):
            errors.append(f"{name} has invalid frontmatter")
        if "## Failure behavior" not in content:
            errors.append(f"{name} must define failure behavior")
        links = WIKILINK.findall(content)
        if not links or any(target not in known for target in links):
            errors.append(f"{name} needs valid brain note references")


def main() -> int:
    errors: list[str] = []
    validate_required_paths(errors)
    validate_research(errors)
    validate_wikilinks(errors)
    validate_skill(errors)

    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1

    print("Stage 1 repository validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

