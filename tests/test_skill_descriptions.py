"""A skill's "when not to use" must survive the skill listing's cut (CLAUDE.md, Authoring
skills). Claude Code lists every skill as `name: description` and cuts each description at
about 200 characters, ending it with "…". An exclusion placed after the trigger phrases
was the part cut off, so the model saw when to fire and never when not to."""

import json
import re

import pytest
from conftest import ROOT

LISTING_CUT = 200
# An exclusion sentence: "Not for …." or "Skip …." A dot inside a word (".deb",
# "CONTEXT.md") does not end it.
EXCLUSION_RE = re.compile(r"(?:^|\. )(?:Not for|Not when|Skip) [^.]*(?:\.\w[^.]*)*\.")

SKILLS = sorted(ROOT.glob("plugins/*/skills/*/SKILL.md"))


def description(skill_md):
    """The frontmatter description as the listing shows it: one line, quotes undone."""
    lines = skill_md.read_text().split("\n")
    end = lines.index("---", 1)
    for i, line in enumerate(lines[1:end], start=1):
        if not line.startswith("description:"):
            continue
        value = line[len("description:") :].strip()
        if value in ("|", ">"):
            block = []
            for nxt in lines[i + 1 : end]:
                if nxt and not nxt.startswith(" "):
                    break
                block.append(nxt.strip())
            value = " ".join(b for b in block if b)
        elif value.startswith('"'):
            value = json.loads(value)
        return " ".join(value.split())
    raise AssertionError(f"{skill_md} has no description")


def test_description_parser_reads_every_skill():
    assert SKILLS
    for skill in SKILLS:
        assert description(skill)


@pytest.mark.parametrize(
    "skill",
    SKILLS,
    ids=[f"{s.parent.parent.parent.name}:{s.parent.name}" for s in SKILLS],
)
def test_exclusion_survives_the_listing_cut(skill):
    text = description(skill)
    match = EXCLUSION_RE.search(text)
    if match is None:
        pytest.skip("no exclusion sentence")
    assert match.end() <= LISTING_CUT, (
        f"the exclusion ends at character {match.end()}, past the listing's cut at "
        f"{LISTING_CUT}: move it up, right after the first 'Use when' sentence "
        f"(cut text: {text[LISTING_CUT:][:80]!r})"
    )


def test_exclusion_regex_reads_a_dotted_word_inside_the_sentence():
    text = "Use for X. Not for a .deb or CONTEXT.md file (other). Triggers on y."
    match = EXCLUSION_RE.search(text)
    assert match and text[: match.end()].endswith("(other).")
