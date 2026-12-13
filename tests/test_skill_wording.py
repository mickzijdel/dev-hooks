"""Skills are written for the current model (CLAUDE.md, Authoring skills): plain wording, no
emphasis or reasoning scaffolds, which current models over-apply. GitHub's `> [!IMPORTANT]`
alert syntax in a reference about Markdown is content, not emphasis."""

import re

import pytest
from conftest import ROOT

EMPHASIS_RE = re.compile(
    r"(?<!\[!)\b(?:IMPORTANT|CRITICAL)\b|\bthink step by step\b|\bdouble-check your work\b"
    r"|\bbe extra careful\b",
    re.IGNORECASE,
)
CAPS_ONLY = {"important", "critical"}

DOCS = sorted(ROOT.glob("plugins/*/skills/**/*.md"))


def emphasis(text):
    found = []
    for m in EMPHASIS_RE.finditer(text):
        word = m.group(0)
        # "important" in lower case is an ordinary word; only the shouted form is emphasis.
        if word.lower() in CAPS_ONLY and not word.isupper():
            continue
        found.append(word)
    return found


@pytest.mark.parametrize("doc", DOCS, ids=[str(d.relative_to(ROOT)) for d in DOCS])
def test_skill_text_has_no_emphasis(doc):
    assert emphasis(doc.read_text()) == []


def test_emphasis_check_reads_shouting_and_scaffolds_only():
    assert emphasis("IMPORTANT: do it. Think step by step.") == [
        "IMPORTANT",
        "Think step by step",
    ]
    assert emphasis("an important detail; > [!IMPORTANT] alert") == []
