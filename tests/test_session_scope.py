"""The "this session's work" Stop reminders count only files this session's own write tools
touched.

Several Claude sessions share one checkout. Before this, git status, `git log --since` and
mtimes all counted every session's work, so a session that changed one config file was
told it added 443,598 lines and had to test 15 files another session wrote.
"""

import json
import os
import subprocess

import pytest
from conftest import HOOKS, init_git_repo, requires_jq, requires_python3

pytestmark = [requires_jq, requires_python3]

STARTED = "2024-01-01T00:00:00.000Z"
OTHER_FILES = [f"other/mod_{i}.js" for i in range(30)]
OTHER_COMMITTED = "other/committed.js"

# One hook per reminder; each fires on another session's files when they count as ours.
HOOK_NAMES = [
    "big-change-reminder.sh",
    "missing-test-reminder.sh",
    "debug-leftover-reminder.sh",
    "review-reminder.sh",
    "compress-comments-reminder.sh",
]


def _commit(repo, date, msg):
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", msg],
        cwd=repo,
        check=True,
        env={**os.environ, "GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": date},
    )


def _other_source(i):
    body = "".join(f"export const v{j} = {j}\n" for j in range(30))
    return f"// note a{i}\n// note b{i}\n// note c{i}\nconsole.log('x{i}')\n{body}"


def _shared_checkout(tmp_path):
    """A checkout where this session changed config.json and another session, in the same
    period, committed one source file and left 30 more uncommitted."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    (repo / "config.json").write_text('{"a": 1}\n')
    _commit(repo, "2023-01-01T00:00:00", "init")
    (repo / "other").mkdir()
    (repo / OTHER_COMMITTED).write_text(_other_source(99))
    _commit(repo, "2024-06-01T00:00:00", "another session's commit")
    for i, name in enumerate(OTHER_FILES):
        (repo / name).write_text(_other_source(i))
    (repo / "config.json").write_text('{"a": 2}\n')
    return repo


def _write_call(path):
    return json.dumps(
        {
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "Write",
                        "input": {"file_path": str(path), "content": "x"},
                    }
                ]
            }
        }
    )


def _payload(tmp_path, repo, written):
    transcript = tmp_path / "t.jsonl"
    lines = [json.dumps({"timestamp": STARTED})]
    lines += [_write_call(repo / rel) for rel in written]
    transcript.write_text("\n".join(lines) + "\n")
    return json.dumps({"transcript_path": str(transcript), "session_id": "s1"})


def _run(name, repo, stdin, tmp_path, **env):
    return subprocess.run(
        ["bash", str(HOOKS / name)],
        input=stdin,
        cwd=repo,
        capture_output=True,
        text=True,
        env={**os.environ, "TMPDIR": str(tmp_path), **env},
    )


def _blocked(r):
    assert r.returncode == 0, r.stderr
    return bool(r.stdout.strip()) and json.loads(r.stdout).get("decision") == "block"


def _tool_call(name, given, call_id="c"):
    block = {"type": "tool_use", "name": name, "id": call_id, "input": given}
    return json.dumps({"message": {"content": [block]}})


def _add_lines(stdin, lines):
    with open(json.loads(stdin)["transcript_path"], "a") as fh:
        fh.write("\n".join(lines) + "\n")
    return stdin


ALL_OTHER = [OTHER_COMMITTED, *OTHER_FILES]


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_files_a_bash_command_named_count(tmp_path, name):
    # sed -i, perl -pi, a formatter: no Write call, but this session's command names them
    repo = _shared_checkout(tmp_path)
    stdin = _payload(tmp_path, repo, ["config.json"])
    command = "sed -i '' 's/a/b/' " + " ".join(f"./{p}" for p in ALL_OTHER)
    _add_lines(stdin, [_tool_call("Bash", {"command": command})])
    assert _blocked(_run(name, repo, stdin, tmp_path))


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_files_a_scratch_script_named_count(tmp_path, name):
    # Mick's CLAUDE.md: multi-file edits go through a scratchpad script
    repo = _shared_checkout(tmp_path)
    stdin = _payload(tmp_path, repo, ["config.json"])
    script = tmp_path / "scratch" / "edit.py"
    body = "".join(f"edit({str(repo / p)!r})\n" for p in ALL_OTHER)
    _add_lines(
        stdin,
        [
            _tool_call("Write", {"file_path": str(script), "content": body}, "w1"),
            _tool_call("Bash", {"command": f"python3 {script}"}, "b1"),
        ],
    )
    assert _blocked(_run(name, repo, stdin, tmp_path))


def _failed_bash(command, call_id):
    result = {"type": "tool_result", "tool_use_id": call_id, "is_error": True}
    return [
        _tool_call("Bash", {"command": command}, call_id),
        json.dumps({"message": {"role": "user", "content": [result]}}),
    ]


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_a_failed_bash_command_claims_nothing(tmp_path, name):
    repo = _shared_checkout(tmp_path)
    stdin = _payload(tmp_path, repo, ["config.json"])
    _add_lines(stdin, _failed_bash("sed -i '' 's/a/b/' " + " ".join(ALL_OTHER), "b1"))
    assert not _blocked(_run(name, repo, stdin, tmp_path))


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_a_named_file_unchanged_since_the_start_does_not_count(tmp_path, name):
    # `cat other/mod_0.js` names a file another session changed before this one started
    repo = _shared_checkout(tmp_path)
    for rel in ALL_OTHER:
        os.utime(repo / rel, (1690000000, 1690000000))  # 2023-07, before STARTED
    stdin = _payload(tmp_path, repo, ["config.json"])
    _add_lines(stdin, [_tool_call("Bash", {"command": "cat " + " ".join(ALL_OTHER)})])
    assert not _blocked(_run(name, repo, stdin, tmp_path))


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_another_sessions_files_do_not_count(tmp_path, name):
    repo = _shared_checkout(tmp_path)
    r = _run(name, repo, _payload(tmp_path, repo, ["config.json"]), tmp_path)
    assert not _blocked(r), r.stdout


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_the_same_files_count_when_this_session_wrote_them(tmp_path, name):
    # The control for the test above: the checkout does trip every hook.
    repo = _shared_checkout(tmp_path)
    written = ["config.json", OTHER_COMMITTED, *OTHER_FILES]
    r = _run(name, repo, _payload(tmp_path, repo, written), tmp_path)
    assert _blocked(r), r.stdout + r.stderr


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_a_subagents_edits_count_through_the_facts(tmp_path, name):
    # A subagent's Write never reaches the parent transcript; the mod's facts record it.
    repo = _shared_checkout(tmp_path)
    facts = tmp_path / "facts.json"
    files = [str(repo / rel) for rel in [OTHER_COMMITTED, *OTHER_FILES]]
    facts.write_text(
        json.dumps({"repos": [{"root": str(repo), "files": files, "added": 0}]})
    )
    stdin = _payload(tmp_path, repo, ["config.json"])
    r = _run(name, repo, stdin, tmp_path, DEV_HOOKS_FACTS_FILE=str(facts))
    assert _blocked(r), r.stdout + r.stderr


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_facts_alone_are_a_record(tmp_path, name):
    repo = _shared_checkout(tmp_path)
    facts = tmp_path / "facts.json"
    files = [str(repo / rel) for rel in [OTHER_COMMITTED, *OTHER_FILES]]
    facts.write_text(json.dumps({"repos": [{"root": str(repo), "files": files}]}))
    stdin = json.dumps({"session_id": "s1"})
    r = _run(name, repo, stdin, tmp_path, DEV_HOOKS_FACTS_FILE=str(facts))
    assert _blocked(r), r.stdout + r.stderr


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_a_subagents_transcript_counts(tmp_path, name):
    # Claude Code writes a subagent's calls to <session>/subagents/*.jsonl, not the parent
    repo = _shared_checkout(tmp_path)
    stdin = _payload(tmp_path, repo, ["config.json"])
    sub = tmp_path / "t" / "subagents"
    sub.mkdir(parents=True)
    calls = [_write_call(repo / rel) for rel in [OTHER_COMMITTED, *OTHER_FILES]]
    (sub / "agent-1.jsonl").write_text("\n".join(calls) + "\n")
    assert _blocked(_run(name, repo, stdin, tmp_path))


def _failed_write(path, call_id):
    use = json.loads(_write_call(path))
    use["message"]["content"][0]["id"] = call_id
    result = {
        "message": {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": call_id, "is_error": True}
            ],
        }
    }
    return [json.dumps(use), json.dumps(result)]


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_a_failed_write_does_not_claim_the_file(tmp_path, name):
    # An Edit whose old_string missed changed nothing; the file stays the other session's
    repo = _shared_checkout(tmp_path)
    stdin = _payload(tmp_path, repo, ["config.json"])
    transcript = json.loads(stdin)["transcript_path"]
    lines = []
    for i, rel in enumerate([OTHER_COMMITTED, *OTHER_FILES]):
        lines += _failed_write(repo / rel, f"call-{i}")
    with open(transcript, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    assert not _blocked(_run(name, repo, stdin, tmp_path))


def test_new_directory_counts_from_a_subdirectory_cwd(tmp_path):
    # porcelain collapses sub/newdir/ and ls-files from sub/ prints newdir/a.py
    repo = tmp_path / "repo"
    (repo / "sub").mkdir(parents=True)
    init_git_repo(repo)
    (repo / "sub" / "keep.txt").write_text("x\n")
    _commit(repo, "2023-01-01T00:00:00", "init")
    (repo / "sub" / "newdir").mkdir()
    (repo / "sub" / "newdir" / "a.py").write_text("x = 1\n")
    stdin = _payload(tmp_path, repo, ["sub/newdir/a.py"])
    r = _run("review-reminder.sh", repo / "sub", stdin, tmp_path)
    assert _blocked(r), r.stdout + r.stderr


@pytest.mark.parametrize("name", ["review-reminder.sh", "missing-test-reminder.sh"])
def test_a_committed_non_ascii_name_counts(tmp_path, name):
    # git log C-quotes "café.py" unless core.quotePath is off
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    (repo / "seed.txt").write_text("x\n")
    _commit(repo, "2023-01-01T00:00:00", "init")
    (repo / "café.py").write_text("def f():\n    return 1\n")
    _commit(repo, "2024-06-01T00:00:00", "add")
    stdin = _payload(tmp_path, repo, ["café.py"])
    assert _blocked(_run(name, repo, stdin, tmp_path))


@pytest.mark.skipif(not os.path.exists("/usr/bin/python3"), reason="no system python3")
def test_session_start_parses_a_z_stamp_on_the_system_python(tmp_path):
    # macOS's python3 is 3.9, whose fromisoformat rejects a trailing Z
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        " from hook_helpers import session_start_epoch as e;"
        " print(e('2026-12-04T10:00:00.000Z'))"
    )
    out = subprocess.run(
        ["/usr/bin/python3", "-c", code, str(HOOKS / "lib")],
        capture_output=True,
        text=True,
    )
    assert out.stdout.strip().isdigit(), out.stdout + out.stderr


@pytest.mark.parametrize("name", HOOK_NAMES)
def test_silent_when_no_record_of_this_sessions_writes(tmp_path, name):
    # No transcript and no facts: the hook cannot tell its work from the checkout's.
    repo = _shared_checkout(tmp_path)
    r = _run(name, repo, json.dumps({"session_id": "s1"}), tmp_path)
    assert not _blocked(r), r.stdout
