"""Skills that talk with the person turn by turn must stay in the conversation.

Claude Code 2.1.337 added "Run in background" for a running skill; a skill whose
frontmatter sets `background: false` is kept out of it. A background run of an
interview would ask its questions to no one.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "plugins" / "thinking-tools" / "skills"
CONVERSATIONAL = (
    "grill",
    "brief-back",
    "wait-what",
    "thinking-toolbox",
    "improve-codebase-architecture",
)


def _frontmatter(skill: str) -> list[str]:
    text = (SKILLS / skill / "SKILL.md").read_text()
    return text.split("---\n", 2)[1].splitlines()


def test_conversational_skills_stay_in_the_conversation():
    missing = [s for s in CONVERSATIONAL if "background: false" not in _frontmatter(s)]
    assert not missing, f"add `background: false` to the frontmatter of: {missing}"
