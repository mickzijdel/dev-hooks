"""setup-worktree.sh (worktree-setup skill).

The native EnterWorktree tool switches the session into a fresh worktree but leaves it
unprovisioned: mise.toml untrusted, gitignored-but-needed files (Rails master.key, .env)
missing, and shebang scripts possibly non-executable. This script, run *inside* the new
worktree, fixes all of that. Exercised as a subprocess against a throwaway repo + worktree —
never by importing internals.
"""

import os
import shutil
import subprocess

import pytest
from conftest import DEV_HOOKS, init_git_repo, parse_kv

SETUP = DEV_HOOKS / "skills" / "worktree-setup" / "scripts" / "setup-worktree.sh"


def _make_source_repo(path):
    """A committed repo carrying a tracked shebang script plus a set of gitignored files
    (secrets to copy + heavy dirs to skip), then returns its `run` git helper."""
    run = init_git_repo(path)
    (path / ".gitignore").write_text(
        ".env\nconfig/master.key\nnode_modules/\n.venv/\n.worktrees/\n"
    )
    # Tracked shebang script — committed at 100644 so the worktree checkout can drop +x,
    # exactly the case the exec-bit pass re-applies.
    script = path / "bin" / "run.sh"
    script.parent.mkdir()
    script.write_text("#!/usr/bin/env bash\necho hi\n")
    run("add", ".gitignore", "bin/run.sh")
    run("update-index", "--chmod=-x", "bin/run.sh")
    run("commit", "-q", "-m", "init")

    # Gitignored-but-present working-tree files: secrets/config to copy …
    (path / ".env").write_text("SECRET=1\n")
    (path / "config").mkdir()
    (path / "config" / "master.key").write_text("deadbeef\n")
    # … and a heavy dependency dir to skip.
    (path / "node_modules").mkdir()
    (path / "node_modules" / "big.js").write_text("// huge\n")
    (path / ".venv").mkdir()
    (path / ".venv" / "pyvenv.cfg").write_text("home = /x\n")
    return run


def _add_worktree(src, wt_path):
    subprocess.run(
        ["git", "worktree", "add", "-q", "-b", "wt", str(wt_path), "HEAD"],
        cwd=str(src),
        check=True,
        capture_output=True,
        text=True,
    )


def run_setup(wt_path, *args):
    """Run setup-worktree.sh from inside the worktree and parse its key=value block."""
    r = subprocess.run(
        ["bash", str(SETUP), *args],
        cwd=str(wt_path),
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    return parse_kv(r.stdout), r.stdout


def test_copies_secrets_and_skips_heavy_dirs(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)

    out, stdout = run_setup(wt)

    # Secrets readable in the worktree …
    assert (wt / ".env").read_text() == "SECRET=1\n"
    assert (wt / "config" / "master.key").read_text() == "deadbeef\n"
    # … heavy dirs skipped, and each skip named with its reason.
    assert not (wt / "node_modules").exists()
    assert not (wt / ".venv").exists()
    assert int(out["linked"]) >= 2
    assert int(out["skipped_heavy"]) >= 2
    assert "# Skipped node_modules: heavy" in stdout


# ── secret handling: link, skip, owner-only ─────────────────────────────────────────


def _secrets_repo(tmp_path, ignore, files):
    """A source repo whose .gitignore adds `ignore` and whose working tree holds `files`."""
    src = tmp_path / "src"
    src.mkdir()
    run = _make_source_repo(src)
    with (src / ".gitignore").open("a") as f:
        f.write(ignore)
    run("commit", "-qam", "ignore more")
    for rel, body in files.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(body)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)
    return src, wt


def test_prod_env_files_are_skipped_by_default(tmp_path):
    """A symlink would still expose production credentials, so no link and no copy."""
    _, wt = _secrets_repo(
        tmp_path,
        ".env.prod*\n",
        {".env.prod": "P=1\n", ".env.prod.write": "W=1\n"},
    )

    out, stdout = run_setup(wt)

    assert not os.path.lexists(wt / ".env.prod")
    assert not os.path.lexists(wt / ".env.prod.write")
    assert int(out["skipped_secret"]) == 2
    assert "# Skipped .env.prod.write: production env file" in stdout


def test_prod_env_files_are_linked_with_the_opt_in(tmp_path):
    src, wt = _secrets_repo(tmp_path, ".env.prod*\n", {".env.prod": "P=1\n"})

    out, _ = run_setup(wt, "--include-prod-env")

    assert os.readlink(wt / ".env.prod") == str((src / ".env.prod").resolve())
    assert out["skipped_secret"] == "0"


def test_secret_files_become_symlinks_not_copies(tmp_path):
    src, wt = _secrets_repo(
        tmp_path,
        ".env.local\n*.pem\ncredentials*.json\n",
        {
            ".env.local": "L=1\n",
            "certs/tls.pem": "PEM\n",
            "credentials-sa.json": "{}\n",
        },
    )

    out, _ = run_setup(wt)

    for rel in (
        ".env",
        ".env.local",
        "config/master.key",
        "certs/tls.pem",
        "credentials-sa.json",
    ):
        assert (wt / rel).is_symlink(), rel
        assert os.readlink(wt / rel) == str((src / rel).resolve()), rel
    assert int(out["linked"]) == 5


def test_backup_files_are_skipped(tmp_path):
    _, wt = _secrets_repo(
        tmp_path,
        "*.bak*\n",
        {".env.bak": "OLD=1\n", "config/database.yml.bak.2026": "old\n"},
    )

    out, stdout = run_setup(wt)

    assert not os.path.lexists(wt / ".env.bak")
    assert not os.path.lexists(wt / "config" / "database.yml.bak.2026")
    assert int(out["skipped_secret"]) == 2
    assert "# Skipped .env.bak: backup copy" in stdout


def test_copied_files_are_owner_only(tmp_path):
    """Files and whole dirs the script copies are mode 600 (700 if executable)."""
    src, wt = _secrets_repo(
        tmp_path,
        "notes.txt\nstorage/\n",
        {"notes.txt": "n\n", "storage/ab/blob": "b\n"},
    )
    for rel in ("notes.txt", "storage/ab/blob"):
        os.chmod(src / rel, 0o644)

    run_setup(wt)

    assert (wt / "notes.txt").stat().st_mode & 0o777 == 0o600
    assert (wt / "storage" / "ab" / "blob").stat().st_mode & 0o777 == 0o600


def test_rules_apply_inside_an_ignored_dir(tmp_path):
    """A wholly ignored dir is one `--directory` entry; its secrets still get the rules."""
    _, wt = _secrets_repo(
        tmp_path,
        "secrets/\n.env.d/\n.env.prod.d/\n",
        {
            "secrets/.env.production": "P=1\n",
            "secrets/app.key": "K\n",
            "secrets/app.key.bak": "OLD\n",
            "secrets/readme.txt": "r\n",
            # The dir name, not the file name, makes these env files.
            ".env.d/production.env": "P=1\n",
            ".env.prod.d/write.env": "W=1\n",
        },
    )

    out, _ = run_setup(wt)

    assert not os.path.lexists(wt / "secrets" / ".env.production")
    assert not os.path.lexists(wt / "secrets" / "app.key.bak")
    assert not os.path.lexists(wt / ".env.prod.d" / "write.env")
    assert (wt / "secrets" / "app.key").is_symlink()
    assert (wt / ".env.d" / "production.env").is_symlink()
    assert not (wt / "secrets" / "readme.txt").is_symlink()
    assert (wt / "secrets" / "readme.txt").stat().st_mode & 0o777 == 0o600
    assert int(out["skipped_secret"]) == 3


def test_a_symlink_to_a_prod_env_file_is_skipped(tmp_path):
    """A link named like a plain file still exposes the production file it points at."""
    src, wt = _secrets_repo(tmp_path, ".env.prod\napp.env\n", {".env.prod": "P=1\n"})
    os.symlink(".env.prod", src / "app.env")

    out, _ = run_setup(wt)

    assert not os.path.lexists(wt / "app.env")
    assert int(out["skipped_secret"]) == 2


def test_isolation_does_not_write_through_a_linked_env(tmp_path):
    """WT_COMPOSE_ENV names a .env file setup links; the worktree's PORT must not reach the
    main checkout's file."""
    src, wt = _secrets_repo(
        tmp_path, ".devcontainer/.env\n", {".devcontainer/.env": "KEEP=1\n"}
    )
    (wt / ".worktree-isolate.conf").write_text(
        "WT_BASE_PORT=3000\nWT_COMPOSE_ENV=.devcontainer/.env\n"
    )

    out, _ = run_setup(wt)

    assert (src / ".devcontainer" / ".env").read_text() == "KEEP=1\n"
    wt_env = wt / ".devcontainer" / ".env"
    assert not wt_env.is_symlink()
    assert "KEEP=1" in wt_env.read_text()
    assert f"PORT={3000 + int(out['isolated'])}" in wt_env.read_text()


def test_rerun_replaces_an_old_copy_with_a_link(tmp_path):
    """Worktrees provisioned before this change hold real copies; a re-run swaps them."""
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)
    with (src / ".gitignore").open("a") as f:
        f.write(".env.prod\n*.bak*\n")
    (src / ".env.prod").write_text("P=1\n")
    (src / ".env.bak").write_text("OLD=1\n")
    # What the old copy-everything script left behind.
    for name in (".env", ".env.prod", ".env.bak"):
        (wt / name).write_text("copy\n")

    run_setup(wt)
    out, _ = run_setup(wt)

    assert (wt / ".env").is_symlink()
    assert (src / ".env").read_text() == "SECRET=1\n"
    assert not os.path.lexists(wt / ".env.prod")
    assert not os.path.lexists(wt / ".env.bak")
    assert int(out["skipped_secret"]) == 2


def test_rerun_without_the_opt_in_removes_prod_links(tmp_path):
    _, wt = _secrets_repo(tmp_path, ".env.prod\n", {".env.prod": "P=1\n"})

    run_setup(wt, "--include-prod-env")
    _, stdout = run_setup(wt)

    assert not os.path.lexists(wt / ".env.prod")
    assert "removed the earlier copy" in stdout


def test_does_not_copy_worktree_into_itself(tmp_path):
    """`.worktrees/` is gitignored, so a naive copy would recurse the worktree into itself."""
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)

    run_setup(wt)

    assert not (wt / ".worktrees").exists()


def test_reapplies_exec_bit_on_shebang_scripts(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)
    # Only a core.fileMode=false repo checks a script out without the bit it needs.
    subprocess.run(
        ["git", "config", "core.fileMode", "false"], cwd=str(src), check=True
    )
    os.chmod(wt / "bin" / "run.sh", 0o644)

    out, _ = run_setup(wt)

    assert os.access(wt / "bin" / "run.sh", os.X_OK)
    assert int(out["exec_fixed"]) >= 1


def test_leaves_modes_alone_when_git_tracks_them(tmp_path):
    """With core.fileMode=true the checkout already has the recorded modes; a chmod on a
    100644 shebang file would show it as modified (101 files in one real repo)."""
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)
    subprocess.run(["git", "config", "core.fileMode", "true"], cwd=str(src), check=True)

    out, _ = run_setup(wt)

    assert int(out["exec_fixed"]) == 0
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=str(wt),
        capture_output=True,
        text=True,
        check=True,
    )
    assert status.stdout == ""


def test_sets_baseref_to_head(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)

    run_setup(wt)

    baseref = subprocess.run(
        ["git", "config", "--get", "worktree.baseref"],
        cwd=str(src),
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert baseref == "head"


def test_resolves_source_and_worktree_paths(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)

    out, _ = run_setup(wt)

    assert os.path.realpath(out["worktree"]) == os.path.realpath(wt)
    assert os.path.realpath(out["source"]) == os.path.realpath(src)


def test_mise_trust_gated_on_mise_availability(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    (src / "mise.toml").write_text("[tools]\n")
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)

    out, _ = run_setup(wt)

    # The key is always emitted; its value reflects whether mise was found + ran.
    assert out["mise_trusted"] in {"0", "1"}
    if shutil.which("mise") is None:
        assert out["mise_trusted"] == "0"


def test_source_override_flag(tmp_path):
    """--source pins the copy origin instead of auto-detecting the main worktree."""
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)

    out, _ = run_setup(wt, "--source", str(src))
    assert os.path.realpath(out["source"]) == os.path.realpath(src)
    assert (wt / ".env").exists()


def test_auto_invokes_isolation_when_configured(tmp_path):
    """A worktree carrying .worktree-isolate.conf gets an isolated port/DB in the same pass."""
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)
    (wt / ".worktree-isolate.conf").write_text("WT_BASE_PORT=3000\n")

    out, _ = run_setup(wt)

    # Branch 'wt' → first offset 1; the overlay is written.
    assert out["isolated"] == "1"
    assert 'PORT = "3001"' in (wt / "mise.local.toml").read_text()


def test_no_isolation_without_config(tmp_path):
    """Absent .worktree-isolate.conf ⇒ setup-worktree behaves exactly as before."""
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)

    out, _ = run_setup(wt)

    assert out["isolated"] == "no"
    assert not (wt / "mise.local.toml").exists()


def test_explicit_worktree_arg(tmp_path):
    """A positional worktree path lets the script run from anywhere, not just inside it."""
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)

    r = subprocess.run(
        ["bash", str(SETUP), str(wt)],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    out = parse_kv(r.stdout)
    assert os.path.realpath(out["worktree"]) == os.path.realpath(wt)
    assert (wt / ".env").exists()


# ── WT_POST_SETUP ────────────────────────────────────────────────────────────────────


def _post_setup_repo(tmp_path, conf_body):
    src = tmp_path / "src"
    src.mkdir()
    run = _make_source_repo(src)
    (src / ".worktree-isolate.conf").write_text(conf_body)
    run("add", ".worktree-isolate.conf")
    run("commit", "-q", "-m", "isolate conf")
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)
    return wt


def test_post_setup_runs_the_declared_command(tmp_path):
    wt = _post_setup_repo(
        tmp_path, 'WT_BASE_PORT=3000\nWT_POST_SETUP="touch seeded.txt"\n'
    )
    out, stdout = run_setup(wt)
    assert (wt / "seeded.txt").exists(), stdout
    assert out["post_setup"] == "ok"


def test_post_setup_reports_failure_without_aborting(tmp_path):
    """A failed seed must not fail provisioning — the worktree is still usable, and a
    silent failure here is exactly what produces a 'broken branch' an hour later."""
    wt = _post_setup_repo(tmp_path, 'WT_BASE_PORT=3000\nWT_POST_SETUP="exit 3"\n')
    out, stdout = run_setup(wt)
    assert out["post_setup"] == "failed"
    assert "WT_POST_SETUP" in stdout


def test_post_setup_absent_key_is_a_noop(tmp_path):
    wt = _post_setup_repo(tmp_path, "WT_BASE_PORT=3000\n")
    out, _ = run_setup(wt)
    assert out["post_setup"] == "none"


def test_post_setup_needs_the_isolate_conf(tmp_path):
    """No .worktree-isolate.conf ⇒ no command source ⇒ nothing runs."""
    src = tmp_path / "src"
    src.mkdir()
    _make_source_repo(src)
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)
    out, _ = run_setup(wt)
    assert out["post_setup"] == "none"


def test_post_setup_runs_inside_the_worktree(tmp_path):
    """cwd must be the worktree, not the main checkout — the whole point is seeding
    THIS worktree's databases."""
    wt = _post_setup_repo(
        tmp_path, 'WT_BASE_PORT=3000\nWT_POST_SETUP="pwd > where.txt"\n'
    )
    run_setup(wt)
    assert (wt / "where.txt").read_text().strip() == str(wt.resolve())


def test_post_setup_sees_the_worktrees_isolated_env(tmp_path):
    """A worktree's mise env follows the shell, not the command's cwd, so a seed run
    without `mise x` silently prepares the MAIN checkout's database under the
    worktree's name. Also pins that `mise trust` (which runs before isolation writes
    mise.local.toml) covers the later-written file."""
    if shutil.which("mise") is None:
        pytest.skip("mise not installed")
    src = tmp_path / "src"
    src.mkdir()
    run = _make_source_repo(src)
    (src / "mise.toml").write_text('[env]\nAPP = "demo"\n')
    (src / ".worktree-isolate.conf").write_text(
        "WT_BASE_PORT=3000\n"
        "WT_DB_SUFFIX_VAR=WORKTREE_DB_SUFFIX\n"
        'WT_POST_SETUP="echo $PORT/$WORKTREE_DB_SUFFIX/$APP > seed.log"\n'
    )
    run("add", "mise.toml", ".worktree-isolate.conf")
    run("commit", "-q", "-m", "mise + isolate conf")
    wt = src / ".worktrees" / "wt"
    _add_worktree(src, wt)

    out, stdout = run_setup(wt)

    assert out["post_setup"] == "ok", stdout
    port, suffix, app = (wt / "seed.log").read_text().strip().split("/")
    assert port == str(3000 + int(out["isolated"]))  # the worktree's port, not 3000
    assert suffix == "_wt"
    assert app == "demo"  # the repo's own mise.toml still applies


# ── mise config ceiling ──────────────────────────────────────────────────────────────

needs_mise = pytest.mark.skipif(
    shutil.which("mise") is None, reason="mise not installed"
)

# A lock entry for a tool the config no longer declares: mise prunes it on the next relock,
# so any relock of a lockfile shows up as a change to it.
STALE_LOCK = '[[tools.gone]]\nversion = "1.0.0"\nbackend = "aqua:example/gone"\n'


def _mise_lock_repo(tmp_path, wt_rel=".worktrees/wt"):
    src = tmp_path / "src"
    src.mkdir()
    run = _make_source_repo(src)
    (src / "mise.toml").write_text("[settings]\nlockfile = true\n")
    (src / "mise.lock").write_text(STALE_LOCK)
    run("add", "mise.toml", "mise.lock")
    run("commit", "-q", "-m", "mise")
    wt = src / wt_rel
    _add_worktree(src, wt)
    return src, wt


def _mise_install(cwd, tmp_path):
    """`mise install` with an empty global config (nothing to download) and both checkouts
    trusted, so the main checkout's config is loadable if mise looks for it."""
    empty = tmp_path / "global.toml"
    empty.touch()
    trusted = os.environ.get("MISE_TRUSTED_CONFIG_PATHS", "")
    env = {
        **os.environ,
        "MISE_GLOBAL_CONFIG_FILE": str(empty),
        "MISE_TRUSTED_CONFIG_PATHS": f"{trusted}:{tmp_path}",
    }
    r = subprocess.run(
        ["mise", "install"], cwd=cwd, env=env, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr


@needs_mise
def test_mise_in_the_worktree_leaves_the_main_lockfile_alone(tmp_path):
    """mise loads every config from the cwd upwards, so in <repo>/.worktrees/<name> it also
    loaded the main checkout's mise config and re-locked it: an agent's `mise install` in a
    worktree rewrote the main checkout's mise.lock."""
    src, wt = _mise_lock_repo(tmp_path)

    out, _ = run_setup(wt)
    _mise_install(wt, tmp_path)

    assert (src / "mise.lock").read_text() == STALE_LOCK
    assert out["mise_ceiling"] == str((src / ".worktrees" / ".miserc.toml").resolve())
    # Control: the run did relock, so a mise that never relocks can't pass this vacuously.
    assert "tools.gone" not in (wt / "mise.lock").read_text()
    # The ceiling sits below the main checkout, which still loads (and locks) its own config.
    _mise_install(src, tmp_path)
    assert "tools.gone" not in (src / "mise.lock").read_text()


@needs_mise
def test_no_mise_ceiling_outside_a_gitignored_worktrees_dir(tmp_path):
    """A worktree straight under the repo root would put the ceiling at the root, and hide
    the main checkout's own config from mise run in the main checkout."""
    src, wt = _mise_lock_repo(tmp_path, wt_rel="wt")

    out, _ = run_setup(wt)

    assert out["mise_ceiling"] == "no"
    assert not (src / ".miserc.toml").exists()


@needs_mise
def test_mise_ceiling_keeps_a_miserc_it_did_not_write(tmp_path):
    src, wt = _mise_lock_repo(tmp_path)
    own = src / ".worktrees" / ".miserc.toml"
    own.write_text('env = ["test"]\n')

    out, _ = run_setup(wt)

    assert out["mise_ceiling"] == "no"
    assert own.read_text() == 'env = ["test"]\n'
