"""Tests for bootstrap.py — project name inference, the installer, setup_gitignore, manifest."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

# Add project root to path so we can import bootstrap
sys.path.insert(0, str(Path(__file__).parent.parent))

import bootstrap
from bootstrap import (
    infer_project_name,
    setup_gitignore,
    configure_beads_export,
    _from_package_json,
    _from_pyproject,
    _from_cargo,
    _from_go_mod,
    file_sha256,
    content_sha256,
    load_manifest,
    save_manifest,
    should_update_file,
    save_upgrade,
    cleanup_obsolete,
    run_bd_doctor,
    _auto_inject_legacy_files,
    _memory_dir_should_skip,
    _cleanup_empty_local_settings,
    _manifest_key,
    _has_existing_install,
    plugin_active_for,
    copy_settings_and_claude_md,
    copy_rules_and_skills,
    marked_span,
    unmarked_span,
    splice,
    update_claude_md,
    read_verbatim,
    write_verbatim,
    _hook_basename,
    _entry_key,
    canonical_hook_commands,
    migrate_hook_commands,
    migrate_local_settings_hooks,
    merge_hooks,
    TEMPLATES_DIR,
)


def _installer(project_dir, manifest=None, *, force=False, prompt=None,
               dry_run=False):
    """An Installer for a test that cares about one or two of its fields."""
    return bootstrap.Installer(project_dir, manifest, force=force,
                               prompt=prompt, dry_run=dry_run)


def _claude_md(tmp_path, manifest, *, asks=None, dry_run=False):
    """update_claude_md with the installer it now takes.

    asks=True gives it a prompt that questions the user, asks=False one that
    never does, and leaving asks out gives it no prompt at all.
    """
    prompt = None if asks is None else bootstrap.ConflictPrompt(interactive=asks)
    update_claude_md(_template_text(),
                     _installer(tmp_path, manifest, prompt=prompt, dry_run=dry_run))


# ============================================================================
# infer_project_name
# ============================================================================

class TestInferProjectName:
    def test_from_package_json(self, tmp_path):
        (tmp_path / "package.json").write_text(json.dumps({"name": "my-cool-app"}))
        assert infer_project_name(tmp_path) == "My Cool App"

    def test_from_package_json_with_scope(self, tmp_path):
        (tmp_path / "package.json").write_text(json.dumps({"name": "@org/my-package"}))
        assert infer_project_name(tmp_path) == "@Org/My Package"

    def test_from_package_json_underscores(self, tmp_path):
        (tmp_path / "package.json").write_text(json.dumps({"name": "my_cool_app"}))
        assert infer_project_name(tmp_path) == "My Cool App"

    def test_from_package_json_empty_name(self, tmp_path):
        (tmp_path / "package.json").write_text(json.dumps({"name": ""}))
        # Falls through to directory name
        result = infer_project_name(tmp_path)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_from_package_json_malformed(self, tmp_path):
        (tmp_path / "package.json").write_text("not json {{{")
        # Falls through to directory name
        result = infer_project_name(tmp_path)
        assert isinstance(result, str)

    def test_from_go_mod(self, tmp_path):
        (tmp_path / "go.mod").write_text("module github.com/user/my-project\n\ngo 1.21\n")
        assert infer_project_name(tmp_path) == "My Project"

    def test_from_go_mod_simple_module(self, tmp_path):
        (tmp_path / "go.mod").write_text("module myapp\n")
        assert infer_project_name(tmp_path) == "Myapp"

    def test_fallback_to_directory_name(self, tmp_path):
        result = infer_project_name(tmp_path)
        # tmp_path has a generated name, but it should be titlecased
        assert isinstance(result, str)
        assert len(result) > 0

    def test_directory_name_dashes_to_spaces(self, tmp_path):
        project_dir = tmp_path / "my-awesome-project"
        project_dir.mkdir()
        assert infer_project_name(project_dir) == "My Awesome Project"

    def test_directory_name_underscores_to_spaces(self, tmp_path):
        project_dir = tmp_path / "my_awesome_project"
        project_dir.mkdir()
        assert infer_project_name(project_dir) == "My Awesome Project"

    def test_priority_package_json_over_go_mod(self, tmp_path):
        (tmp_path / "package.json").write_text(json.dumps({"name": "node-app"}))
        (tmp_path / "go.mod").write_text("module github.com/user/go-app\n")
        assert infer_project_name(tmp_path) == "Node App"


class TestFromPackageJson:
    def test_returns_none_when_missing(self, tmp_path):
        assert _from_package_json(tmp_path) is None

    def test_returns_none_for_empty_json(self, tmp_path):
        (tmp_path / "package.json").write_text("{}")
        assert _from_package_json(tmp_path) is None


class TestFromPyproject:
    def test_returns_none_when_missing(self, tmp_path):
        assert _from_pyproject(tmp_path) is None

    @pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib requires Python 3.11+")
    def test_reads_project_name(self, tmp_path):
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "my-python-lib"\n'
        )
        assert _from_pyproject(tmp_path) == "My Python Lib"

    @pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib requires Python 3.11+")
    def test_reads_poetry_name(self, tmp_path):
        (tmp_path / "pyproject.toml").write_text(
            '[tool.poetry]\nname = "poetry-project"\n'
        )
        assert _from_pyproject(tmp_path) == "Poetry Project"


class TestFromCargo:
    def test_returns_none_when_missing(self, tmp_path):
        assert _from_cargo(tmp_path) is None

    @pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib requires Python 3.11+")
    def test_reads_package_name(self, tmp_path):
        (tmp_path / "Cargo.toml").write_text(
            '[package]\nname = "rust-cli"\nversion = "0.1.0"\n'
        )
        assert _from_cargo(tmp_path) == "Rust Cli"


class TestFromGoMod:
    def test_returns_none_when_missing(self, tmp_path):
        assert _from_go_mod(tmp_path) is None

    def test_extracts_last_segment(self, tmp_path):
        (tmp_path / "go.mod").write_text("module github.com/org/my-service\n")
        assert _from_go_mod(tmp_path) == "My Service"


# ============================================================================
# setup_gitignore
# ============================================================================

class TestSetupGitignore:
    def test_creates_gitignore_when_missing(self, tmp_path, capsys):
        setup_gitignore(_installer(tmp_path))

        gitignore = tmp_path / ".gitignore"
        assert gitignore.exists()
        content = gitignore.read_text()
        assert ".worktrees/" in content
        assert "/issues.jsonl" in content

    def test_does_not_ignore_whole_beads_dir(self, tmp_path, capsys):
        """The tracker travels with the repo — .beads/ must NOT be ignored
        (that would hide the canonical .beads/issues.jsonl)."""
        setup_gitignore(_installer(tmp_path))

        lines = (tmp_path / ".gitignore").read_text().splitlines()
        assert ".beads/" not in lines
        assert ".beads" not in lines

    def test_ignores_root_issues_jsonl(self, tmp_path, capsys):
        """A stray /issues.jsonl export at repo root must be ignored."""
        setup_gitignore(_installer(tmp_path))

        content = (tmp_path / ".gitignore").read_text()
        assert "/issues.jsonl" in content

    def test_appends_missing_entries(self, tmp_path, capsys):
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text("node_modules/\n.env\n")

        setup_gitignore(_installer(tmp_path))

        content = gitignore.read_text()
        assert "node_modules/" in content
        assert ".env" in content
        assert ".worktrees/" in content
        assert "/issues.jsonl" in content

    def test_skips_when_already_configured(self, tmp_path, capsys):
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text(
            "node_modules/\n.worktrees/\n.claude/.upgrades/\n/issues.jsonl\n"
        )

        setup_gitignore(_installer(tmp_path))

        content = gitignore.read_text()
        # Should not duplicate entries
        assert content.count(".worktrees/") == 1
        assert content.count("/issues.jsonl") == 1

    def test_anchored_entries_are_the_same_entries(self, tmp_path, capsys):
        """git reads '/x/', 'x/' and 'x' as covering the same path at the repo
        root, so a project that anchored its entries with a slash used to get a
        second copy of every one of them appended."""
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text(
            "\n".join(["/.worktrees/", "/.claude/.upgrades/", "issues.jsonl",
                       "/.claude/settings.local.json", ""])
        )

        setup_gitignore(_installer(tmp_path))

        content = gitignore.read_text()
        assert "# Beads orchestration" not in content
        assert content.count(".worktrees") == 1
        assert content.count(".claude/.upgrades") == 1
        assert content.count("issues.jsonl") == 1

    def test_a_comment_naming_an_entry_is_not_the_entry(self, tmp_path, capsys):
        """Stripping slashes must not turn '# .worktrees/ is deliberate' into
        the entry itself — that would leave the path unignored."""
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text("# .worktrees/ left out on purpose" + "\n")

        setup_gitignore(_installer(tmp_path))

        assert ".worktrees/" in gitignore.read_text().splitlines()

    def test_adds_newline_if_missing(self, tmp_path, capsys):
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text("node_modules/")  # no trailing newline

        setup_gitignore(_installer(tmp_path))

        content = gitignore.read_text()
        assert ".worktrees/" in content
        # Should have added a newline before the section
        assert "node_modules/\n" in content

    def test_idempotent_no_duplicates(self, tmp_path, capsys):
        """Running setup_gitignore twice must not duplicate any entry."""
        setup_gitignore(_installer(tmp_path))
        setup_gitignore(_installer(tmp_path))

        content = (tmp_path / ".gitignore").read_text()
        assert content.count(".worktrees/") == 1
        assert content.count("/issues.jsonl") == 1
        assert content.count(".claude/.upgrades/") == 1

    def test_detects_entries_without_trailing_slash(self, tmp_path, capsys):
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text(".worktrees\n.claude/.upgrades\n/issues.jsonl\n")

        setup_gitignore(_installer(tmp_path))

        content = gitignore.read_text()
        # Should detect ".worktrees" matches ".worktrees/" and not add duplicate
        assert content.count(".worktrees") == 1

    def test_adds_upgrades_entry_on_first_run(self, tmp_path, capsys):
        """setup_gitignore writes .claude/.upgrades/ when it's missing."""
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text("node_modules/\n")

        setup_gitignore(_installer(tmp_path))

        content = gitignore.read_text()
        assert ".claude/.upgrades/" in content

    def test_upgrades_entry_not_duplicated_on_rerun(self, tmp_path, capsys):
        """Running setup_gitignore twice must not duplicate .claude/.upgrades/."""
        setup_gitignore(_installer(tmp_path))
        setup_gitignore(_installer(tmp_path))

        content = (tmp_path / ".gitignore").read_text()
        assert content.count(".claude/.upgrades/") == 1

    def test_ignores_local_settings(self, tmp_path, capsys):
        """bootstrap writes .claude/settings.local.json itself (Claude Code adds
        the ignore entry only for a file it creates). Committed, its
        claudeMdExcludes for .worktrees reaches every worktree, and a session
        started inside one loads no rules."""
        gitignore = tmp_path / ".gitignore"
        gitignore.write_text("node_modules/\n")

        setup_gitignore(_installer(tmp_path))
        setup_gitignore(_installer(tmp_path))

        lines = gitignore.read_text().splitlines()
        assert lines.count(".claude/settings.local.json") == 1


# ============================================================================
# configure_beads_export
# ============================================================================

class TestConfigureBeadsExport:
    def test_runs_bd_config_set_git_add_false(self, tmp_path, monkeypatch, capsys):
        """Should call `bd config set export.git-add false` in the project dir."""
        calls = []

        class FakeResult:
            returncode = 0
            stdout = ""
            stderr = ""

        def fake_run(cmd, **kwargs):
            calls.append((cmd, kwargs.get("cwd")))
            return FakeResult()

        monkeypatch.setattr(bootstrap.subprocess, "run", fake_run)
        monkeypatch.setattr(bootstrap.shutil, "which", lambda _: "/usr/bin/bd")

        result = configure_beads_export(tmp_path)

        assert result is True
        assert calls == [
            (["bd", "config", "set", "export.git-add", "false"], tmp_path)
        ]

    def test_returns_false_when_bd_missing(self, tmp_path, monkeypatch, capsys):
        """If bd is not on PATH, do not crash — return False."""
        monkeypatch.setattr(bootstrap.shutil, "which", lambda _: None)

        result = configure_beads_export(tmp_path)

        assert result is False

    def test_does_not_raise_on_nonzero_exit(self, tmp_path, monkeypatch, capsys):
        """A failing bd config must not raise — log and return False."""
        class FakeResult:
            returncode = 1
            stdout = ""
            stderr = "boom"

        monkeypatch.setattr(bootstrap.subprocess, "run", lambda *a, **k: FakeResult())
        monkeypatch.setattr(bootstrap.shutil, "which", lambda _: "/usr/bin/bd")

        result = configure_beads_export(tmp_path)

        assert result is False

    def test_does_not_raise_on_timeout(self, tmp_path, monkeypatch, capsys):
        """A timeout must not raise — log and return False."""
        def fake_run(*a, **k):
            raise bootstrap.subprocess.TimeoutExpired(cmd="bd", timeout=15)

        monkeypatch.setattr(bootstrap.subprocess, "run", fake_run)
        monkeypatch.setattr(bootstrap.shutil, "which", lambda _: "/usr/bin/bd")

        result = configure_beads_export(tmp_path)

        assert result is False


# ============================================================================
# install_beads: consent, PATH, version, and a bd init that failed
# ============================================================================
# The step used to put a global program on the machine without asking, call it
# a success without checking the system could find it, and hand-make an empty
# .beads/ when `bd init` failed — a project that looks installed and answers
# every bd command with an error.


class _Machine:
    """A fake machine: which() answers per program, run() records commands.

    `bd` is absent until a package manager installs it, unless
    `installs_to_path=False` — that is the `go install` case, where the command
    succeeds and the binary still is not on this process's PATH.
    """

    MANAGERS = ("brew", "npm", "go")

    def __init__(self, bd_present=False, installs_to_path=True,
                 version_out="bd version 1.1.0 (abc123)", init_rc=0,
                 init_err="", managers=MANAGERS, init_creates_beads=True):
        self.calls = []
        self.bd_present = bd_present
        self.installs_to_path = installs_to_path
        self.version_out = version_out
        self.init_rc = init_rc
        self.init_err = init_err
        self.managers = managers
        self.init_creates_beads = init_creates_beads

    def which(self, name):
        if name == "bd":
            return "/usr/bin/bd" if self.bd_present else None
        return f"/usr/bin/{name}" if name in self.managers else None

    def run(self, cmd, **kwargs):
        cmd = list(cmd)
        if Path(cmd[0]).name == "bd":  # bd may run by the path which() found
            cmd[0] = "bd"
        self.calls.append(cmd)
        if cmd[0] in self.MANAGERS:
            self.bd_present = self.installs_to_path
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if cmd[:2] == ["bd", "version"]:
            return SimpleNamespace(returncode=0, stdout=self.version_out, stderr="")
        if cmd[:2] == ["bd", "init"]:
            if self.init_rc == 0 and self.init_creates_beads:
                Path(kwargs["cwd"], ".beads").mkdir(parents=True, exist_ok=True)
            return SimpleNamespace(returncode=self.init_rc, stdout="", stderr=self.init_err)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def install(self, monkeypatch, someone_is_here=False):
        monkeypatch.setattr(bootstrap.shutil, "which", self.which)
        monkeypatch.setattr(bootstrap.subprocess, "run", self.run)
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person",
                            lambda: someone_is_here)
        return self

    @property
    def manager_calls(self):
        return [c for c in self.calls if c[0] in self.MANAGERS]


class TestInstallBeadsAsksFirst:
    def test_nobody_to_ask_installs_nothing(self, tmp_path, monkeypatch, capsys):
        """A batch upgrade, CI, or an agent driving the CLI: no person, no
        global install. The command to run by hand is printed instead."""
        machine = _Machine().install(monkeypatch, someone_is_here=False)

        assert bootstrap.install_beads(tmp_path) is False
        assert machine.manager_calls == [], "installed something with nobody to ask"
        assert "--install-beads" in capsys.readouterr().out

    def test_the_flag_installs_without_asking(self, tmp_path, monkeypatch):
        machine = _Machine().install(monkeypatch, someone_is_here=False)

        assert bootstrap.install_beads(tmp_path, install_bd=True) is True
        assert machine.manager_calls, "the flag did not install anything"

    def test_a_no_at_the_prompt_installs_nothing(self, tmp_path, monkeypatch):
        machine = _Machine().install(monkeypatch, someone_is_here=True)
        monkeypatch.setattr("builtins.input", lambda _: "n")

        assert bootstrap.install_beads(tmp_path) is False
        assert machine.manager_calls == []

    def test_a_yes_at_the_prompt_installs(self, tmp_path, monkeypatch):
        machine = _Machine().install(monkeypatch, someone_is_here=True)
        monkeypatch.setattr("builtins.input", lambda _: "y")

        assert bootstrap.install_beads(tmp_path) is True
        assert machine.manager_calls

    def test_no_package_manager_at_all(self, tmp_path, monkeypatch, capsys):
        machine = _Machine(managers=()).install(monkeypatch, someone_is_here=True)

        assert bootstrap.install_beads(tmp_path) is False
        assert machine.manager_calls == []
        assert bootstrap.BD_DOCS_URL in capsys.readouterr().out


class TestInstallBeadsChecksItsWork:
    def test_installed_but_not_on_path_is_not_success(self, tmp_path, monkeypatch, capsys):
        """`go install` writes to a directory that is often outside PATH, and
        a PATH just extended is not this process's PATH."""
        _Machine(installs_to_path=False).install(monkeypatch)

        assert bootstrap.install_beads(tmp_path, install_bd=True) is False
        assert "PATH" in capsys.readouterr().out

    def test_failed_bd_init_leaves_no_half_made_beads(self, tmp_path, monkeypatch, capsys):
        _Machine(bd_present=True, init_rc=1,
                 init_err="dolt: connection refused").install(monkeypatch)

        assert bootstrap.install_beads(tmp_path) is False
        assert not (tmp_path / ".beads").exists(), "made a .beads that bd cannot use"
        assert "dolt: connection refused" in capsys.readouterr().out

    def test_old_bd_warns_and_keeps_going(self, tmp_path, monkeypatch, capsys):
        _Machine(bd_present=True,
                 version_out="bd version 0.9.0 (abc)").install(monkeypatch)

        assert bootstrap.install_beads(tmp_path) is True
        out = capsys.readouterr().out
        assert "0.9.0" in out and bootstrap.BD_MIN_VERSION in out

    def test_current_bd_says_nothing_about_versions(self, tmp_path, monkeypatch, capsys):
        _Machine(bd_present=True).install(monkeypatch)

        assert bootstrap.install_beads(tmp_path) is True
        assert "older than" not in capsys.readouterr().out

    def test_a_normal_run_still_initializes(self, tmp_path, monkeypatch):
        machine = _Machine(bd_present=True).install(monkeypatch)

        assert bootstrap.install_beads(tmp_path) is True
        assert ["bd", "init"] in machine.calls
        assert ["bd", "config", "set", "export.git-add", "false"] in machine.calls

    def test_bd_init_that_says_yes_and_makes_nothing_is_a_failure(
            self, tmp_path, monkeypatch, capsys):
        """`bd init` inside an existing beads repository exits 0 and
        initializes nothing here. Everything downstream expects .beads/ here."""
        _Machine(bd_present=True, init_creates_beads=False).install(monkeypatch)

        assert bootstrap.install_beads(tmp_path) is False
        assert "left no .beads/" in capsys.readouterr().out


class TestBdVersionReading:
    @pytest.mark.parametrize("text,expected", [
        ("bd version 1.1.0 (8e4e59d39: HEAD@8e4e59d39f34)", "1.1.0"),
        ("bd version 10.2.13", "10.2.13"),
        ("", None),
        ("bd version unknown", None),
    ])
    def test_parse(self, text, expected):
        assert bootstrap.parse_bd_version(text) == expected

    @pytest.mark.parametrize("current,expected", [
        ("1.0.9", True),
        ("0.9.0", True),
        ("1.1.0", False),
        ("1.1.1", False),
        ("2.0.0", False),
        (None, False),
        ("nonsense", False),
    ])
    def test_below_minimum(self, current, expected):
        assert bootstrap.version_below(current, "1.1.0") is expected


class TestMinimumVersionIsStatedOnce:
    def test_python_and_the_hook_agree(self):
        """The constant lives in two languages. Two copies drift silently, so
        the test is the thing that keeps them equal."""
        hook = (Path(__file__).parent.parent / "templates" / "hooks"
                / "hook-utils.cjs").read_text(encoding="utf-8")
        match = re.search(r"BD_MIN_VERSION\s*=\s*['\"]([\d.]+)['\"]", hook)

        assert match, "hook-utils.cjs no longer declares BD_MIN_VERSION"
        assert match.group(1) == bootstrap.BD_MIN_VERSION


# ============================================================================
# Templates directory
# ============================================================================

class TestTemplatesDir:
    def test_templates_dir_exists(self):
        assert TEMPLATES_DIR.exists(), f"Templates dir not found: {TEMPLATES_DIR}"

    def test_has_hooks(self):
        """The shared library plus at least one hook. The exact set is pinned
        against settings.json in TestHookCommandShape, so no count lives here."""
        hooks_dir = TEMPLATES_DIR / "hooks"
        assert hooks_dir.exists()
        assert (hooks_dir / "hook-utils.cjs").exists()
        assert {f.name for f in hooks_dir.glob("*.cjs")} - {"hook-utils.cjs"}

    def test_has_agents(self):
        agents_dir = TEMPLATES_DIR / "agents"
        assert agents_dir.exists()
        agents = list(agents_dir.glob("*.md"))
        assert len(agents) >= 2  # code-reviewer + merge-supervisor

    def test_has_settings_json(self):
        assert (TEMPLATES_DIR / "settings.json").exists()

    def test_has_claude_md(self):
        assert (TEMPLATES_DIR / "CLAUDE.md").exists()

    def test_has_beads_workflow_rule(self):
        assert (TEMPLATES_DIR / "trackers" / "beads" / "en" / "beads-workflow.md").exists()


# ============================================================================
# Manifest functions
# ============================================================================

class TestFileSha256:
    def test_returns_sha256_prefixed_hash(self, tmp_path):
        f = tmp_path / "test.txt"
        f.write_text("hello world")
        result = file_sha256(f)
        assert result.startswith("sha256:")
        assert len(result) == 7 + 64  # "sha256:" + 64 hex chars

    def test_same_content_same_hash(self, tmp_path):
        f1 = tmp_path / "a.txt"
        f2 = tmp_path / "b.txt"
        f1.write_text("identical")
        f2.write_text("identical")
        assert file_sha256(f1) == file_sha256(f2)

    def test_different_content_different_hash(self, tmp_path):
        f1 = tmp_path / "a.txt"
        f2 = tmp_path / "b.txt"
        f1.write_text("content A")
        f2.write_text("content B")
        assert file_sha256(f1) != file_sha256(f2)


class TestContentSha256:
    def test_matches_file_sha256(self, tmp_path):
        text = "hello world"
        f = tmp_path / "test.txt"
        f.write_text(text, encoding="utf-8")
        assert content_sha256(text) == file_sha256(f)


class TestLoadManifest:
    def test_returns_empty_when_no_manifest(self, tmp_path):
        m = load_manifest(tmp_path)
        assert m["version"] is None
        assert m["files"] == {}

    def test_reads_existing_manifest(self, tmp_path):
        manifest_dir = tmp_path / ".claude"
        manifest_dir.mkdir()
        data = {"version": "3.1.0", "installed_at": "2026-01-01", "files": {"a": "sha256:abc"}}
        (manifest_dir / ".manifest.json").write_text(json.dumps(data))
        m = load_manifest(tmp_path)
        assert m["version"] == "3.1.0"
        assert m["files"]["a"] == "sha256:abc"

    def test_returns_empty_on_corrupt_json(self, tmp_path):
        manifest_dir = tmp_path / ".claude"
        manifest_dir.mkdir()
        (manifest_dir / ".manifest.json").write_text("not json {{{")
        m = load_manifest(tmp_path)
        assert m["files"] == {}


class TestSaveManifest:
    def test_creates_manifest_file(self, tmp_path):
        data = {"version": "3.2.0", "installed_at": "now", "files": {"x": "sha256:123"}}
        save_manifest(tmp_path, data)
        path = tmp_path / ".claude" / ".manifest.json"
        assert path.exists()
        loaded = json.loads(path.read_text())
        assert loaded["version"] == "3.2.0"
        assert loaded["files"]["x"] == "sha256:123"

    def test_overwrites_existing_manifest(self, tmp_path):
        save_manifest(tmp_path, {"version": "1", "installed_at": "", "files": {}})
        save_manifest(tmp_path, {"version": "2", "installed_at": "", "files": {"a": "b"}})
        loaded = json.loads((tmp_path / ".claude" / ".manifest.json").read_text())
        assert loaded["version"] == "2"


class TestShouldUpdateFile:
    def test_new_file(self, tmp_path):
        f = tmp_path / "new.md"
        ok, reason = should_update_file(f, "rules/new.md", {"files": {}}, False)
        assert ok is True
        assert reason == "new"

    def test_unchanged_file(self, tmp_path):
        f = tmp_path / "rule.md"
        f.write_text("original content", encoding="utf-8")
        h = file_sha256(f)
        manifest = {"files": {"rules/rule.md": h}}
        ok, reason = should_update_file(f, "rules/rule.md", manifest, False)
        assert ok is True
        assert reason == "unchanged"

    def test_modified_file(self, tmp_path):
        f = tmp_path / "rule.md"
        f.write_text("original content", encoding="utf-8")
        h = file_sha256(f)
        manifest = {"files": {"rules/rule.md": h}}
        # User modifies the file
        f.write_text("user modified content", encoding="utf-8")
        ok, reason = should_update_file(f, "rules/rule.md", manifest, False)
        assert ok is False
        assert reason == "modified"

    def test_force_overrides_modified(self, tmp_path):
        f = tmp_path / "rule.md"
        f.write_text("user modified", encoding="utf-8")
        manifest = {"files": {"rules/rule.md": "sha256:old"}}
        ok, reason = should_update_file(f, "rules/rule.md", manifest, True)
        assert ok is True
        assert reason == "forced"

    def test_legacy_install_no_manifest_entry(self, tmp_path):
        f = tmp_path / "rule.md"
        f.write_text("some content", encoding="utf-8")
        manifest = {"files": {}}
        ok, reason = should_update_file(f, "rules/rule.md", manifest, False)
        assert ok is False
        assert reason == "no_manifest"

    def test_force_overrides_legacy(self, tmp_path):
        f = tmp_path / "rule.md"
        f.write_text("some content", encoding="utf-8")
        manifest = {"files": {}}
        ok, reason = should_update_file(f, "rules/rule.md", manifest, True)
        assert ok is True
        assert reason == "forced"


class TestSaveUpgrade:
    def test_saves_to_upgrades_dir(self, tmp_path):
        save_upgrade(tmp_path, "rules/beads-workflow.md", "new content")
        dest = tmp_path / ".claude" / ".upgrades" / "rules" / "beads-workflow.md"
        assert dest.exists()
        assert dest.read_text() == "new content"

    def test_creates_nested_dirs(self, tmp_path):
        save_upgrade(tmp_path, "agents/code-reviewer.md", "v2 content")
        dest = tmp_path / ".claude" / ".upgrades" / "agents" / "code-reviewer.md"
        assert dest.exists()


# ============================================================================
# cleanup_obsolete
# ============================================================================

class TestCleanupObsolete:
    def test_empty_lists_noop(self, tmp_path, monkeypatch):
        """Empty OBSOLETE_* lists → empty report, no backup dir, no changes."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        (tmp_path / "foo.txt").write_text("hello")
        manifest = {"files": {"foo.txt": "sha256:abc"}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert report["removed_files"] == []
        assert report["removed_dirs"] == []
        assert report["stripped_settings_hooks"] == []
        assert report["stripped_local_patterns"] == []
        assert report["backups"][0] is None
        assert not (tmp_path / ".claude" / ".upgrades").exists()
        # File untouched, manifest untouched
        assert (tmp_path / "foo.txt").exists()
        assert manifest["files"] == {"foo.txt": "sha256:abc"}

    def test_removes_manifest_file(self, tmp_path, monkeypatch):
        """File in OBSOLETE_FILES + manifest → removed and backed up."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", ["foo.txt"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        target = tmp_path / "foo.txt"
        target.write_text("obsolete content")
        manifest = {"files": {"foo.txt": "sha256:abc"}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert "foo.txt" in report["removed_files"]
        assert not target.exists()
        assert "foo.txt" not in manifest["files"]
        # Backup exists
        backup_root = Path(report["backups"][0])
        assert backup_root.exists()
        backup_file = backup_root / "obsolete" / "foo.txt"
        assert backup_file.exists()
        assert backup_file.read_text() == "obsolete content"

    def test_skips_non_manifest_file(self, tmp_path, monkeypatch):
        """A user file NOT listed in OBSOLETE_FILES and not in manifest → untouched.

        The safety guarantee is: files not enumerated in OBSOLETE_FILES are never
        inspected. Auto-inject only fires on OBSOLETE_FILES entries; paths outside
        that list remain fully protected regardless of manifest state.
        """
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", ["some/obsolete.txt"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        # This file is NOT in OBSOLETE_FILES — cleanup must not even look at it.
        target = tmp_path / "user.txt"
        target.write_text("user file, not ours")
        manifest = {"files": {}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert report["removed_files"] == []
        assert target.exists()
        assert target.read_text() == "user file, not ours"
        assert not (tmp_path / ".claude" / ".upgrades").exists()

    def test_dry_run(self, tmp_path, monkeypatch):
        """dry_run=True → report populated, disk unchanged."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", ["foo.txt"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", ["old_dir"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        (tmp_path / "foo.txt").write_text("obsolete")
        (tmp_path / "old_dir").mkdir()
        (tmp_path / "old_dir" / "nested.txt").write_text("data")
        manifest = {"files": {"foo.txt": "sha256:abc"}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=True)

        assert "foo.txt" in report["removed_files"]
        assert "old_dir" in report["removed_dirs"]
        assert report["backups"][0] is None
        # Nothing removed on disk
        assert (tmp_path / "foo.txt").exists()
        assert (tmp_path / "old_dir").exists()
        assert not (tmp_path / ".claude" / ".upgrades").exists()
        # Manifest unchanged
        assert manifest["files"] == {"foo.txt": "sha256:abc"}

    def test_strips_settings_hooks(self, tmp_path, monkeypatch):
        """Hook with matching command substring gets stripped, original backed up."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", ["memory-capture.cjs"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        settings = claude_dir / "settings.json"
        settings.write_text(json.dumps({
            "hooks": {
                "PostToolUse": [
                    {"matcher": "Bash", "hooks": [{"type": "command", "command": "node .claude/hooks/memory-capture.cjs"}]},
                    {"matcher": "Edit", "hooks": [{"type": "command", "command": "node .claude/hooks/keep.cjs"}]},
                ]
            }
        }))
        manifest = {"files": {}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert len(report["stripped_settings_hooks"]) == 1
        assert "memory-capture.cjs" in report["stripped_settings_hooks"][0]
        # Settings file updated
        updated = json.loads(settings.read_text())
        commands = [h["hooks"][0]["command"] for h in updated["hooks"]["PostToolUse"]]
        assert commands == ["node .claude/hooks/keep.cjs"]
        # Backup exists
        backup_root = Path(report["backups"][0])
        assert (backup_root / "obsolete" / "settings.json").exists()

    def test_strips_bd_prime_from_shared_settings(self, tmp_path, monkeypatch):
        """`bd prime` in .claude/settings.json goes too, other hooks stay.

        Uses the real OBSOLETE_SETTINGS_HOOKS list: several projects carry
        `bd prime` in settings.json, not only in settings.local.json.
        """
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])

        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        settings = claude_dir / "settings.json"
        settings.write_text(json.dumps({
            "hooks": {
                "SessionStart": [
                    {"hooks": [{"type": "command", "command": "bd prime"}]},
                    {"hooks": [{"type": "command", "command": "node .claude/hooks/session-start.cjs"}]},
                ],
                "PreCompact": [
                    {"hooks": [{"type": "command", "command": "bd prime"}]},
                ],
            }
        }))

        report = cleanup_obsolete(tmp_path, {"files": {}}, dry_run=False)

        assert len(report["stripped_settings_hooks"]) == 2
        updated = json.loads(settings.read_text())
        commands = [h["hooks"][0]["command"]
                    for entries in updated.get("hooks", {}).values()
                    for h in entries]
        assert commands == ["node .claude/hooks/session-start.cjs"]
        backup_root = Path(report["backups"][0])
        assert (backup_root / "obsolete" / "settings.json").exists()

    def _strip_session_start(self, tmp_path, monkeypatch, session_start):
        """Run cleanup on a settings.json with one SessionStart list."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        settings = claude_dir / "settings.json"
        settings.write_text(json.dumps({"hooks": {"SessionStart": session_start}}))
        report = cleanup_obsolete(tmp_path, {"files": {}}, dry_run=False)
        return report, json.loads(settings.read_text())

    def test_bd_prime_first_in_group_keeps_user_hook(self, tmp_path, monkeypatch):
        """A group with `bd prime` first loses only `bd prime`, not the user's hook."""
        report, updated = self._strip_session_start(tmp_path, monkeypatch, [
            {"hooks": [{"type": "command", "command": "bd prime"},
                       {"type": "command", "command": "node my-own.cjs"}]},
        ])
        assert report["stripped_settings_hooks"] == ["bd prime"]
        assert updated["hooks"]["SessionStart"] == [
            {"hooks": [{"type": "command", "command": "node my-own.cjs"}]},
        ]

    def test_bd_prime_second_in_group_is_removed(self, tmp_path, monkeypatch):
        """`bd prime` in second position goes, the first hook stays."""
        report, updated = self._strip_session_start(tmp_path, monkeypatch, [
            {"hooks": [{"type": "command", "command": "node a.cjs"},
                       {"type": "command", "command": "bd prime"}]},
        ])
        assert report["stripped_settings_hooks"] == ["bd prime"]
        assert updated["hooks"]["SessionStart"] == [
            {"hooks": [{"type": "command", "command": "node a.cjs"}]},
        ]

    def test_emptied_event_key_is_removed(self, tmp_path, monkeypatch):
        """An event left with no entries is dropped; the hooks object stays."""
        report, updated = self._strip_session_start(tmp_path, monkeypatch, [
            {"hooks": [{"type": "command", "command": "bd prime"}]},
        ])
        assert report["stripped_settings_hooks"] == ["bd prime"]
        assert updated["hooks"] == {}

    def test_removes_manifest_dir_with_nested_entries(self, tmp_path, monkeypatch):
        """Directory removal also strips matching manifest entries."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [".beads/memory"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        mem_dir = tmp_path / ".beads" / "memory"
        mem_dir.mkdir(parents=True)
        (mem_dir / "knowledge.jsonl").write_text("")
        (mem_dir / "recall.cjs").write_text("// old")
        manifest = {"files": {".beads/memory/recall.cjs": "sha256:x", "other.md": "sha256:y"}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert ".beads/memory" in report["removed_dirs"]
        assert not mem_dir.exists()
        assert ".beads/memory/recall.cjs" not in manifest["files"]
        assert "other.md" in manifest["files"]

    def test_rejects_relative_traversal(self, tmp_path, monkeypatch, capsys):
        """OBSOLETE_FILES entry with ../ → skipped, external file untouched, no backup."""
        # project_dir must be a subdir of tmp_path so `../escape.txt` lands in tmp_path
        project_dir = tmp_path / "proj"
        project_dir.mkdir()
        external = tmp_path / "escape.txt"
        external.write_text("external content — do not touch")

        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", ["../escape.txt"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        manifest = {"files": {"../escape.txt": "sha256:abc"}}

        try:
            report = cleanup_obsolete(project_dir, manifest, dry_run=False)

            assert report["removed_files"] == []
            # External file still exists, content unchanged
            assert external.exists()
            assert external.read_text() == "external content — do not touch"
            # Manifest entry not removed
            assert "../escape.txt" in manifest["files"]
            # No backup dir was created
            assert not (project_dir / ".claude" / ".upgrades").exists()
            # Warning printed
            out = capsys.readouterr().out
            assert "Skipping suspicious path" in out
        finally:
            if external.exists():
                external.unlink()

    def test_rejects_absolute_path_outside_project(self, tmp_path, monkeypatch, capsys):
        """OBSOLETE_FILES entry with absolute path outside project_dir → skipped."""
        project_dir = tmp_path / "proj"
        project_dir.mkdir()
        outside = tmp_path / "outside.txt"
        outside.write_text("outside content")

        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [str(outside)])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        manifest = {"files": {str(outside): "sha256:abc"}}

        try:
            report = cleanup_obsolete(project_dir, manifest, dry_run=False)

            assert report["removed_files"] == []
            assert outside.exists()
            assert outside.read_text() == "outside content"
            assert str(outside) in manifest["files"]
            assert not (project_dir / ".claude" / ".upgrades").exists()
            out = capsys.readouterr().out
            assert "Skipping suspicious path" in out
        finally:
            if outside.exists():
                outside.unlink()

    def test_rejects_traversal_for_dirs(self, tmp_path, monkeypatch, capsys):
        """OBSOLETE_DIRS entry with ../ → skipped, external dir untouched, no backup."""
        project_dir = tmp_path / "proj"
        project_dir.mkdir()
        external_dir = tmp_path / "escape_dir"
        external_dir.mkdir()
        (external_dir / "nested.txt").write_text("nested")

        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", ["../escape_dir"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        manifest = {"files": {}}

        try:
            report = cleanup_obsolete(project_dir, manifest, dry_run=False)

            assert report["removed_dirs"] == []
            # External dir + its contents untouched
            assert external_dir.exists()
            assert (external_dir / "nested.txt").exists()
            assert (external_dir / "nested.txt").read_text() == "nested"
            # No backup dir was created
            assert not (project_dir / ".claude" / ".upgrades").exists()
            out = capsys.readouterr().out
            assert "Skipping suspicious path" in out
        finally:
            if external_dir.exists():
                import shutil as _sh
                _sh.rmtree(external_dir)


    def test_clean_upgrade_leaves_no_empty_backup_folder(self, tmp_path, monkeypatch):
        """An upgrade with nothing to clean used to create an empty timestamped
        directory anyway, because the backup path was computed eagerly."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", ["nothing-matches-this"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])
        claude = tmp_path / ".claude"
        claude.mkdir()
        (claude / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": "node keep.cjs"}]}]}}),
            encoding="utf-8")

        report = cleanup_obsolete(tmp_path, {"files": {}}, dry_run=False)

        assert report["backups"] == [None]
        assert not (claude / ".upgrades").exists()

# ============================================================================
# bd-3 logic: legacy auto-inject, knowledge.jsonl guard, empty-settings cleanup
# ============================================================================

class TestBd3Logic:
    # --- _auto_inject_legacy_files --------------------------------------

    def test_auto_inject_legacy_files_adds_existing_unmanaged(self, tmp_path, monkeypatch):
        """File exists on disk, not in manifest → injected with sentinel hash.

        The injected key is .claude-relative, the same shape copy_hooks writes,
        so cleanup later removes the real entry instead of adding a second one.
        """
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [".claude/hooks/memory-capture.cjs"])
        target = tmp_path / ".claude" / "hooks" / "memory-capture.cjs"
        target.parent.mkdir(parents=True)
        target.write_text("// legacy")
        manifest = {"files": {}}

        injected = _auto_inject_legacy_files(tmp_path, manifest, dry_run=False)

        assert injected == [".claude/hooks/memory-capture.cjs"]
        assert manifest["files"]["hooks/memory-capture.cjs"] == "sha256:legacy-auto-injected"

    def test_auto_inject_legacy_files_skips_missing(self, tmp_path, monkeypatch):
        """Path not on disk → not injected."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [".claude/hooks/memory-capture.cjs"])
        manifest = {"files": {}}

        injected = _auto_inject_legacy_files(tmp_path, manifest, dry_run=False)

        assert injected == []
        assert manifest["files"] == {}

    def test_auto_inject_legacy_files_skips_already_in_manifest(self, tmp_path, monkeypatch):
        """Path already a manifest key → not touched."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [".claude/hooks/memory-capture.cjs"])
        target = tmp_path / ".claude" / "hooks" / "memory-capture.cjs"
        target.parent.mkdir(parents=True)
        target.write_text("// legacy")
        manifest = {"files": {".claude/hooks/memory-capture.cjs": "sha256:real-hash"}}

        injected = _auto_inject_legacy_files(tmp_path, manifest, dry_run=False)

        assert injected == []
        # Original hash preserved
        assert manifest["files"][".claude/hooks/memory-capture.cjs"] == "sha256:real-hash"

    def test_auto_inject_dry_run_does_not_mutate(self, tmp_path, monkeypatch):
        """dry_run=True → manifest unchanged, but result still reports what would be injected."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [".claude/hooks/memory-capture.cjs"])
        target = tmp_path / ".claude" / "hooks" / "memory-capture.cjs"
        target.parent.mkdir(parents=True)
        target.write_text("// legacy")
        manifest = {"files": {}}

        injected = _auto_inject_legacy_files(tmp_path, manifest, dry_run=True)

        assert injected == [".claude/hooks/memory-capture.cjs"]
        assert manifest["files"] == {}

    # --- _memory_dir_should_skip ----------------------------------------

    def test_memory_dir_skipped_if_knowledge_nonempty(self, tmp_path, monkeypatch):
        """Non-empty knowledge.jsonl → .beads/memory preserved, report.skipped_dirs populated."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [".beads/memory"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        mem_dir = tmp_path / ".beads" / "memory"
        mem_dir.mkdir(parents=True)
        (mem_dir / "knowledge.jsonl").write_text("data\n")
        manifest = {"files": {}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert mem_dir.exists()
        assert (mem_dir / "knowledge.jsonl").exists()
        assert report["removed_dirs"] == []
        assert len(report["skipped_dirs"]) == 1
        rel, reason = report["skipped_dirs"][0]
        assert rel == ".beads/memory"
        assert "knowledge.jsonl" in reason

    def test_memory_dir_removed_if_knowledge_empty(self, tmp_path, monkeypatch):
        """Empty (0-byte) knowledge.jsonl → dir removed normally."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [".beads/memory"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        mem_dir = tmp_path / ".beads" / "memory"
        mem_dir.mkdir(parents=True)
        (mem_dir / "knowledge.jsonl").write_text("")
        manifest = {"files": {}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert not mem_dir.exists()
        assert ".beads/memory" in report["removed_dirs"]
        assert report["skipped_dirs"] == []

    def test_memory_dir_removed_if_knowledge_missing(self, tmp_path, monkeypatch):
        """No knowledge.jsonl at all → dir removed normally."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [".beads/memory"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        mem_dir = tmp_path / ".beads" / "memory"
        mem_dir.mkdir(parents=True)
        (mem_dir / "filler.cjs").write_text("// other")
        manifest = {"files": {}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert not mem_dir.exists()
        assert ".beads/memory" in report["removed_dirs"]
        assert report["skipped_dirs"] == []

    # --- _cleanup_empty_local_settings ----------------------------------

    def test_cleanup_empty_local_settings_removes_file(self, tmp_path, monkeypatch):
        """settings.local.json with only empty hook lists → file deleted."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        settings = claude_dir / "settings.local.json"
        settings.write_text(json.dumps({"hooks": {"SessionStart": []}}))
        manifest = {"files": {}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert not settings.exists()
        assert report["removed_local_settings"] is True
        # Backup was made
        backup_root = Path(report["backups"][0])
        assert (backup_root / "obsolete" / ".claude" / "settings.local.json").exists()

    def test_cleanup_empty_local_settings_keeps_if_other_hooks(self, tmp_path, monkeypatch):
        """settings.local.json still has real hook entries → file kept."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        settings = claude_dir / "settings.local.json"
        settings.write_text(json.dumps({
            "hooks": {
                "SessionStart": [
                    {"matcher": "*", "hooks": [{"type": "command", "command": "echo hi"}]},
                ]
            }
        }))
        manifest = {"files": {}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert settings.exists()
        assert report["removed_local_settings"] is False

    def test_cleanup_empty_local_settings_dry_run(self, tmp_path, monkeypatch):
        """dry_run=True → report says True but file untouched."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])

        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        settings = claude_dir / "settings.local.json"
        settings.write_text(json.dumps({"hooks": {"SessionStart": []}}))
        manifest = {"files": {}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=True)

        assert settings.exists()
        assert report["removed_local_settings"] is True

    def test_cleanup_empty_local_settings_missing_file(self, tmp_path):
        """File absent → no-op, helper returns False."""
        result = _cleanup_empty_local_settings(
            tmp_path, lambda: tmp_path / ".bk", dry_run=False,
        )
        assert result is False


# ============================================================================
# main() flags: --upgrade, --all
# ============================================================================

class TestUpgradeFlag:
    def test_upgrade_flag_calls_cleanup(self, tmp_path, monkeypatch):
        """main() with --upgrade invokes cleanup_obsolete when manifest exists."""
        # Seed manifest so upgrade path runs
        save_manifest(tmp_path, {"version": "3.0.0", "installed_at": "t", "files": {}})

        calls = []

        def fake_cleanup(project_dir, manifest, dry_run):
            calls.append({"project_dir": project_dir, "dry_run": dry_run})
            return {
                "removed_files": [], "removed_dirs": [],
                "stripped_settings_hooks": [], "stripped_local_patterns": [],
                "backups": [None],
            }

        # Stub out heavy steps so test stays fast & offline
        monkeypatch.setattr(bootstrap, "cleanup_obsolete", fake_cleanup)
        monkeypatch.setattr(bootstrap, "install_beads", lambda pd, *a, **kw: True)
        monkeypatch.setattr(bootstrap, "copy_agents", lambda *a, **kw: [])
        monkeypatch.setattr(bootstrap, "copy_hooks", lambda *a, **kw: None)
        monkeypatch.setattr(bootstrap, "copy_rules_and_skills", lambda *a, **kw: [])
        monkeypatch.setattr(bootstrap, "copy_settings_and_claude_md", lambda *a, **kw: None)
        monkeypatch.setattr(bootstrap, "setup_gitignore", lambda *a, **kw: None)
        monkeypatch.setattr(bootstrap, "run_bd_doctor", lambda *a, **kw: None)

        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--project-dir", str(tmp_path), "--upgrade"])
        with pytest.raises(SystemExit) as exc:
            bootstrap.main()
        assert exc.value.code == 0
        assert len(calls) == 1
        assert calls[0]["dry_run"] is False

    def test_upgrade_runs_cleanup_without_manifest(self, tmp_path, monkeypatch):
        """--upgrade must still run cleanup_obsolete for legacy installs (no
        manifest). _auto_inject_legacy_files handles the no-manifest case;
        skipping cleanup would leave pre-manifest OBSOLETE_* files on disk."""
        calls = []

        def fake_cleanup(*args, **kw):
            calls.append(args)
            return {
                "removed_files": [], "removed_dirs": [],
                "stripped_settings_hooks": [], "stripped_local_patterns": [],
                "backups": [None],
            }

        monkeypatch.setattr(bootstrap, "cleanup_obsolete", fake_cleanup)
        monkeypatch.setattr(bootstrap, "install_beads", lambda pd, *a, **kw: True)
        monkeypatch.setattr(bootstrap, "copy_agents", lambda *a, **kw: [])
        monkeypatch.setattr(bootstrap, "copy_hooks", lambda *a, **kw: None)
        monkeypatch.setattr(bootstrap, "copy_rules_and_skills", lambda *a, **kw: [])
        monkeypatch.setattr(bootstrap, "copy_settings_and_claude_md", lambda *a, **kw: None)
        monkeypatch.setattr(bootstrap, "setup_gitignore", lambda *a, **kw: None)
        monkeypatch.setattr(bootstrap, "run_bd_doctor", lambda *a, **kw: None)

        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--project-dir", str(tmp_path), "--upgrade"])
        with pytest.raises(SystemExit) as exc:
            bootstrap.main()
        assert exc.value.code == 0
        assert len(calls) == 1


class TestAllFlag:
    def test_iterates_subdirs_with_beads(self, tmp_path, monkeypatch):
        """--all <parent> processes direct subdirs containing .beads/, skips others."""
        parent = tmp_path / "workspace"
        parent.mkdir()
        good1 = parent / "proj_a"
        good1.mkdir()
        (good1 / ".beads").mkdir()
        good2 = parent / "proj_b"
        good2.mkdir()
        (good2 / ".beads").mkdir()
        bad = parent / "proj_c"
        bad.mkdir()  # no .beads/
        # file (not a directory) — must not break iteration
        (parent / "stray.txt").write_text("")

        processed: list = []

        def fake_bootstrap_project(**kwargs):
            processed.append(kwargs["project_dir"])
            return 0

        monkeypatch.setattr(bootstrap, "bootstrap_project", fake_bootstrap_project)

        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--all", str(parent)])
        with pytest.raises(SystemExit) as exc:
            bootstrap.main()
        assert exc.value.code == 0
        names = sorted(p.name for p in processed)
        assert names == ["proj_a", "proj_b"]

    def test_missing_parent_dir_fails_cleanly(self, tmp_path, monkeypatch):
        """--all with a non-existent parent returns exit 1."""
        missing = tmp_path / "does_not_exist"
        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--all", str(missing)])
        with pytest.raises(SystemExit) as exc:
            bootstrap.main()
        assert exc.value.code == 1


class TestBdDoctorSoftFailure:
    def test_missing_bd_is_soft_failure(self, tmp_path, monkeypatch, capsys):
        """bd not on PATH → prints warning, does not raise."""
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: None)
        # Must not raise
        run_bd_doctor(tmp_path)
        out = capsys.readouterr().out
        assert "bd doctor unavailable" in out

    def test_nonzero_exit_is_soft_failure(self, tmp_path, monkeypatch, capsys):
        """bd doctor returning non-zero → prints warning, does not raise."""
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "/usr/bin/bd")

        class FakeResult:
            returncode = 2
            stdout = ""
            stderr = "no dolt server\n"

        monkeypatch.setattr(
            bootstrap.subprocess, "run",
            lambda *a, **kw: FakeResult(),
        )
        run_bd_doctor(tmp_path)
        out = capsys.readouterr().out
        assert "bd doctor unavailable" in out

    def test_timeout_is_soft_failure(self, tmp_path, monkeypatch, capsys):
        """bd doctor timeout → prints warning, does not raise."""
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "/usr/bin/bd")

        def fake_run(*a, **kw):
            raise bootstrap.subprocess.TimeoutExpired(cmd="bd", timeout=15)

        monkeypatch.setattr(bootstrap.subprocess, "run", fake_run)
        run_bd_doctor(tmp_path)
        out = capsys.readouterr().out
        assert "bd doctor unavailable" in out

    def test_success_prints_first_lines(self, tmp_path, monkeypatch, capsys):
        """Successful bd doctor → first 20 lines of stdout printed under header."""
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "/usr/bin/bd")

        class FakeResult:
            returncode = 0
            stdout = "\n".join(f"line {i}" for i in range(30))
            stderr = ""

        monkeypatch.setattr(
            bootstrap.subprocess, "run",
            lambda *a, **kw: FakeResult(),
        )
        run_bd_doctor(tmp_path)
        out = capsys.readouterr().out
        assert "bd doctor:" in out
        assert "line 0" in out
        assert "line 19" in out
        assert "line 20" not in out  # Truncated at 20

# ============================================================================
# Hook command paths (CLAUDE_PROJECT_DIR resolution)
# ============================================================================
# A hook process inherits the cwd of the last Bash tool call, so a relative
# command path breaks as soon as the agent works in a subdirectory or a
# worktree — and Claude Code reports that failure as non-blocking, i.e. the
# tool call proceeds with the hook silently absent. These tests pin the fix
# from both ends: the shape of the command we write, and the rewrite of stale
# commands on upgrade.

OLD_COMMAND_FORMS = [
    "node .claude/hooks/bash-guard.cjs",
    "node ./.claude/hooks/bash-guard.cjs",
    'node "$CLAUDE_PROJECT_DIR/.claude/hooks/bash-guard.cjs"',
    "node C:/repos/demo/.claude/hooks/bash-guard.cjs",
]


def _template_hooks():
    return json.loads(
        (TEMPLATES_DIR / "settings.json").read_text(encoding="utf-8")
    )["hooks"]


class TestHookCommandShape:
    def test_no_command_uses_a_relative_path(self):
        """Relative command paths are the bug — none may survive in the template."""
        for event, entries in _template_hooks().items():
            for entry in entries:
                cmd = entry["hooks"][0]["command"]
                assert "CLAUDE_PROJECT_DIR" in cmd, f"{event}: {cmd}"
                assert not cmd.startswith("node .claude"), f"{event}: {cmd}"
                assert not cmd.startswith("node ./"), f"{event}: {cmd}"

    def test_no_command_relies_on_shell_variable_expansion(self):
        """`$CLAUDE_PROJECT_DIR` is expanded by the shell, and hook commands run
        under PowerShell when Git Bash is absent — there it collapses to an
        empty string. The variable must be read inside Node instead."""
        for entries in _template_hooks().values():
            for entry in entries:
                cmd = entry["hooks"][0]["command"]
                assert "$CLAUDE_PROJECT_DIR" not in cmd
                assert "process.env.CLAUDE_PROJECT_DIR" in cmd

    def test_no_command_contains_a_raw_newline(self):
        """A newline inside the JS string literal turns the command into a
        syntax error — easy to introduce when escaping the JSON by hand."""
        for entries in _template_hooks().values():
            for entry in entries:
                assert chr(10) not in entry["hooks"][0]["command"]

    def test_canonical_map_covers_every_shipped_hook(self):
        """Every hook file we install needs a command. Some files in there are
        not hooks: hook-utils is the shared library, the tracker-*.cjs files
        are the trackers' adapters the hooks load, and update-check is the
        helper session-start spawns so a network call can be given a hard time
        limit of its own."""
        helpers = {"hook-utils.cjs", "update-check.cjs"}
        shipped = {
            f.name for f in (TEMPLATES_DIR / "hooks").glob("*.cjs")
            if f.name not in helpers and not f.name.startswith("tracker-")
        }
        assert shipped == set(canonical_hook_commands())

    @pytest.mark.parametrize("cmd", OLD_COMMAND_FORMS)
    def test_hook_basename_recognises_old_forms(self, cmd):
        assert _hook_basename(cmd) == "bash-guard.cjs"

    def test_hook_basename_ignores_foreign_commands(self):
        assert _hook_basename("./scripts/my-own-hook.sh") == ""
        assert _hook_basename("") == ""

    def test_entry_key_separates_matchers(self):
        """Edit and Write carry the same command — keying on the command alone
        would drop one of the two entries."""
        spec = {"hooks": [{"type": "command", "command": "node x.cjs"}]}
        assert _entry_key(dict(spec, matcher="Edit")) != _entry_key(dict(spec, matcher="Write"))


class TestHookPathMigration:
    @pytest.mark.parametrize("cmd", OLD_COMMAND_FORMS)
    def test_rewrites_every_old_form(self, cmd):
        hooks = {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": cmd}]},
        ]}
        canonical = canonical_hook_commands()

        migrated = migrate_hook_commands(hooks, canonical)

        assert migrated == [(cmd, canonical["bash-guard.cjs"])]
        assert hooks["PreToolUse"][0]["hooks"][0]["command"] == canonical["bash-guard.cjs"]

    def test_leaves_a_user_hook_that_shares_our_file_name(self):
        """A user's own scripts/session-start.cjs is not ours to repoint —
        matching on the file name alone would hijack it."""
        own = "node scripts/session-start.cjs"
        hooks = {"SessionStart": [{"hooks": [
            {"type": "command", "command": own}]}]}

        assert migrate_hook_commands(hooks, canonical_hook_commands()) == []
        assert hooks["SessionStart"][0]["hooks"][0]["command"] == own

    def test_keeps_malformed_entries_instead_of_collapsing_them(self):
        existing = {"hooks": {"PreToolUse": ["broken-one", "broken-two"]}}
        merge_hooks(existing, _template_hooks())
        assert "broken-one" in existing["hooks"]["PreToolUse"]
        assert "broken-two" in existing["hooks"]["PreToolUse"]

    def test_leaves_a_user_own_hook_untouched(self):
        own = "node scripts/my-own-hook.cjs"
        hooks = {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": own}]},
        ]}

        assert migrate_hook_commands(hooks, canonical_hook_commands()) == []
        assert hooks["PreToolUse"][0]["hooks"][0]["command"] == own

    def test_rewrites_our_hook_under_an_unexpected_event(self):
        """An older install may have put our hook on a different event."""
        hooks = {"PostToolUse": [
            {"matcher": "Bash", "hooks": [
                {"type": "command", "command": "node .claude/hooks/session-start.cjs"}]},
        ]}

        migrated = migrate_hook_commands(hooks, canonical_hook_commands())

        assert len(migrated) == 1
        assert "CLAUDE_PROJECT_DIR" in hooks["PostToolUse"][0]["hooks"][0]["command"]

    def test_already_canonical_is_not_reported(self):
        canonical = canonical_hook_commands()
        hooks = {"PreToolUse": [
            {"matcher": "Bash", "hooks": [
                {"type": "command", "command": canonical["bash-guard.cjs"]}]},
        ]}
        assert migrate_hook_commands(hooks, canonical) == []

    def test_tolerates_malformed_entries(self):
        hooks = {"PreToolUse": ["not-a-dict", {}, {"hooks": []}], "Bogus": "not-a-list"}
        assert migrate_hook_commands(hooks, canonical_hook_commands()) == []


class TestMergeHooks:
    def test_upgrade_rewrites_instead_of_duplicating(self):
        """The upgrade trap: deduplicating by command string alone keeps the old
        relative entry and appends the new one, so the broken hook keeps firing
        next to the fixed one."""
        existing = {"hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
                            "command": "node .claude/hooks/bash-guard.cjs"}]}],
            "SessionStart": [{"hooks": [{"type": "command",
                              "command": "node .claude/hooks/session-start.cjs"}]}],
            "SubagentStop": [{"hooks": [{"type": "command",
                              "command": "node .claude/hooks/validate-completion.cjs"}]}],
        }}

        migrated = merge_hooks(existing, _template_hooks())

        assert len(migrated) == 3
        for event, entries in existing["hooks"].items():
            assert len(entries) == 1, f"{event} gained a duplicate entry"
            assert "CLAUDE_PROJECT_DIR" in entries[0]["hooks"][0]["command"]

    def test_keeps_one_command_registered_under_two_matchers(self):
        """Deduplicating on the command alone would drop one of the two."""
        spec = [{"type": "command", "command": "node scripts/mine.cjs"}]
        existing = {"hooks": {"PreToolUse": [
            {"matcher": "Edit", "hooks": spec},
            {"matcher": "Write", "hooks": spec},
        ]}}

        merge_hooks(existing, _template_hooks())

        matchers = [e.get("matcher") for e in existing["hooks"]["PreToolUse"]]
        assert matchers.count("Edit") == 1
        assert matchers.count("Write") == 1

    def test_merge_is_idempotent(self):
        template = _template_hooks()
        existing = {"hooks": {}}
        merge_hooks(existing, template)
        first = json.dumps(existing, sort_keys=True)

        merge_hooks(existing, template)

        assert json.dumps(existing, sort_keys=True) == first

    def test_preserves_foreign_hooks_and_other_settings(self):
        own = {"matcher": "Bash", "hooks": [{"type": "command", "command": "./my.sh"}]}
        existing = {"permissions": {"allow": ["Bash(ls)"]},
                    "hooks": {"PreToolUse": [own]}}

        merge_hooks(existing, _template_hooks())

        assert own in existing["hooks"]["PreToolUse"]
        assert existing["permissions"] == {"allow": ["Bash(ls)"]}

    def test_collapses_pre_existing_duplicates(self):
        dup = {"matcher": "Bash", "hooks": [{"type": "command",
               "command": "node .claude/hooks/bash-guard.cjs"}]}
        existing = {"hooks": {"PreToolUse": [dict(dup), dict(dup)]}}

        merge_hooks(existing, _template_hooks())

        bash_entries = [e for e in existing["hooks"]["PreToolUse"]
                        if e.get("matcher") == "Bash"]
        assert len(bash_entries) == 1

    def test_repairs_non_dict_hooks_section(self):
        existing = {"hooks": "broken"}
        merge_hooks(existing, _template_hooks())
        assert isinstance(existing["hooks"], dict)
        assert "PreToolUse" in existing["hooks"]


class TestMigrateLocalSettings:
    def test_rewrites_local_settings_and_keeps_the_rest(self, tmp_path):
        claude = tmp_path / ".claude"
        claude.mkdir()
        local = claude / "settings.local.json"
        local.write_text(json.dumps({
            "permissions": {"allow": ["Bash(ls)"]},
            "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
                {"type": "command", "command": "node .claude/hooks/bash-guard.cjs"}]}]},
        }), encoding="utf-8")

        migrated = migrate_local_settings_hooks(tmp_path)

        assert len(migrated) == 1
        data = json.loads(local.read_text(encoding="utf-8"))
        assert "CLAUDE_PROJECT_DIR" in data["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        assert data["permissions"] == {"allow": ["Bash(ls)"]}

    def test_no_file_is_not_an_error(self, tmp_path):
        assert migrate_local_settings_hooks(tmp_path) == []

    def test_unreadable_file_is_not_an_error(self, tmp_path):
        claude = tmp_path / ".claude"
        claude.mkdir()
        (claude / "settings.local.json").write_text("{ not json", encoding="utf-8")
        assert migrate_local_settings_hooks(tmp_path) == []


class TestWrapperRunsFromAnyCwd:
    """The command string executed by the real platform shell.

    This is the test that would have caught the original bug: it runs the
    command from a subdirectory, which is exactly where the relative path
    failed while reporting success to the user.
    """

    def _probe_command(self, hook_name="probe.cjs"):
        canonical = canonical_hook_commands()["bash-guard.cjs"]
        return canonical.rsplit(" ", 1)[0] + " " + hook_name

    def _make_project(self, tmp_path):
        hooks = tmp_path / ".claude" / "hooks"
        hooks.mkdir(parents=True)
        (hooks / "probe.cjs").write_text(
            "process.stdout.write('PROBE_OK ' + process.cwd());", encoding="utf-8"
        )
        subdir = tmp_path / "packages" / "db"
        subdir.mkdir(parents=True)
        return subdir

    @pytest.mark.parametrize("where", ["root", "subdir"])
    def test_hook_is_found_from_root_and_from_subdirectory(self, tmp_path, where):
        if not shutil.which("node"):
            pytest.skip("node not available")
        subdir = self._make_project(tmp_path)
        cwd = tmp_path if where == "root" else subdir

        result = subprocess.run(
            self._probe_command(), cwd=cwd, shell=True,
            env=dict(os.environ, CLAUDE_PROJECT_DIR=str(tmp_path)),
            capture_output=True, text=True, timeout=60,
        )

        assert result.returncode == 0, result.stderr
        assert "PROBE_OK" in result.stdout, result.stderr

    def test_missing_hook_file_fails_open_with_one_line(self, tmp_path):
        """A stale entry must not print a Node stack trace: exit 0, and name the
        file that is missing."""
        if not shutil.which("node"):
            pytest.skip("node not available")
        subdir = self._make_project(tmp_path)

        result = subprocess.run(
            self._probe_command("not-installed.cjs"), cwd=subdir, shell=True,
            env=dict(os.environ, CLAUDE_PROJECT_DIR=str(tmp_path)),
            capture_output=True, text=True, timeout=60,
        )

        assert result.returncode == 0
        assert "hook not found" in result.stderr
        assert "Cannot find module" not in result.stderr


# ============================================================================
# Rule sets (en / ru)
# ============================================================================
# Rules are loaded into every session as project instructions, so drift between
# the two sets is invisible until someone reads the wrong language — and size
# is a permanent context cost paid by every user.

RULES_EN = TEMPLATES_DIR / "rules"
RULES_RU = TEMPLATES_DIR / "rules-ru"
# The tracker's own rule lives with the tracker, not with the shared rules.
# Its files may be pieces of a common template, so a test reads the document
# as bootstrap assembles it, never the tracker's file by its path.
def _tracker_doc(tracker, part, lang):
    """The text bootstrap installs for a tracker's rule, executor or CLAUDE.md
    section (part), before render() fills the tracker's settings in."""
    entry = bootstrap.TRACKERS[tracker]
    doc = {"rule": entry.rule_doc, "executor": entry.executor_doc,
           "claude_md_section": entry.claude_md_doc}[part]
    return bootstrap.tracker_text(entry, getattr(entry, part), doc, lang)

# validate-completion.cjs matches these literally in a subagent's final report.
# A translation that localises them would block every completed task.
REPORT_MARKERS = ["BEAD {BEAD_ID} COMPLETE", "Worktree:", "Checklist:"]


def _cyrillic(text):
    return [c for c in text if "Ѐ" <= c <= "ӿ"]


class TestRuleSets:
    def test_both_sets_hold_the_same_files(self):
        assert {f.name for f in RULES_EN.glob("*.md")} == {f.name for f in RULES_RU.glob("*.md")}

    def test_english_set_is_in_english(self):
        """communication-style once shipped an English rule demanding Russian
        prose, so English installs told the agent to answer in Russian."""
        for rule in RULES_EN.glob("*.md"):
            found = _cyrillic(rule.read_text(encoding="utf-8"))
            assert not found, f"{rule.name}: {len(found)} Cyrillic characters"

    def test_russian_set_is_in_russian(self):
        for rule in RULES_RU.glob("*.md"):
            assert _cyrillic(rule.read_text(encoding="utf-8")), f"{rule.name} is not translated"

    @pytest.mark.parametrize("lang", ["en", "ru"])
    def test_executor_keeps_the_report_format(self, lang):
        """bootstrap installs the translated executor.md when one exists, so
        every translation must keep the strings the hook matches."""
        text = _tracker_doc("beads", "executor", lang)
        for marker in REPORT_MARKERS:
            assert marker in text, f"{lang} executor.md lost '{marker}'"

    @pytest.mark.parametrize("tracker", ["beads", "youtrack"])
    @pytest.mark.parametrize("lang", ["en", "ru"])
    def test_the_executor_part_is_not_in_the_workflow_rule(self, tracker, lang):
        """The workflow rule loads into every session, the orchestrator's too;
        the completion report and the executor's steps only in executor.md."""
        entry = bootstrap.TRACKERS[tracker]
        rule = _tracker_doc(tracker, "rule", lang)
        assert "COMPLETE" not in rule and "Checklist:" not in rule
        assert "`.claude/executor.md`" in rule
        assert bootstrap.tracker_template(entry, entry.executor, lang).parent.name == lang
        assert "docs/worklog/" in _tracker_doc(tracker, "executor", lang)

    @pytest.mark.parametrize("rules_dir", [RULES_EN, RULES_RU], ids=["en", "ru"])
    def test_every_rule_states_when_it_fires(self, rules_dir):
        """Rules are trigger-based: a rule with no trigger is a reference
        document, and reference documents belong in docs/, not in context."""
        for rule in rules_dir.glob("*.md"):
            text = (rule.read_text(encoding="utf-8")).lower()
            assert any(w in text for w in ("trigger", "триггер", "when", "когда")), rule.name

    def test_pre_code_workflow_defers_to_the_tracker_rule(self):
        """The gates end at the plan; sizing and task creation live in the
        tracker's workflow rule, whichever tracker the project uses.
        Restating them there would be a second copy."""
        for rules_dir in (RULES_EN, RULES_RU):
            text = (rules_dir / "pre-code-workflow.md").read_text(encoding="utf-8")
            assert "`.claude/rules/`" in text
            assert ">3 files" not in text and ">50 lines" not in text

    def test_implementation_standard_defers_to_pre_code_workflow(self):
        """The 'process with user' section moved out; a pointer stays behind."""
        for rules_dir in (RULES_EN, RULES_RU):
            text = (rules_dir / "implementation-standard.md").read_text(encoding="utf-8")
            assert "pre-code-workflow.md" in text

    def test_rule_set_stays_within_its_context_budget(self):
        """A ceiling, not a target: rules are paid for on every single session,
        so growth has to be a deliberate decision, not a drift."""
        for lang, rules_dir in (("en", RULES_EN), ("ru", RULES_RU)):
            total = sum(len(f.read_text(encoding="utf-8")) for f in rules_dir.glob("*.md"))
            total += len(bootstrap._lf(_tracker_doc("beads", "rule", lang)))
            assert total < 20000, f"{rules_dir.name}: {total} characters"


# ============================================================================
# Upgrading an existing installation
# ============================================================================
# Measured against a synthetic v3.5.0 project: the gaps below all produced a
# half-migrated state that looked like a successful upgrade.


def _stub_heavy_steps(monkeypatch):
    """Everything that talks to the network, bd, or git."""
    _stub_external(monkeypatch)
    monkeypatch.setattr(bootstrap, "copy_agents", lambda *a, **kw: [])
    monkeypatch.setattr(bootstrap, "copy_hooks", lambda *a, **kw: None)
    monkeypatch.setattr(bootstrap, "copy_rules_and_skills", lambda *a, **kw: [])
    monkeypatch.setattr(bootstrap, "copy_settings_and_claude_md", lambda *a, **kw: None)
    monkeypatch.setattr(bootstrap, "setup_gitignore", lambda *a, **kw: None)


class TestManifestKey:
    def test_strips_the_claude_prefix(self):
        """OBSOLETE_FILES are project-relative, manifest keys are .claude-relative."""
        assert _manifest_key(".claude/hooks/x.cjs") == "hooks/x.cjs"

    def test_leaves_other_paths_alone(self):
        assert _manifest_key(".beads/memory/recall.cjs") == ".beads/memory/recall.cjs"

    def test_cleanup_removes_the_manifest_entry_it_installed(self, tmp_path, monkeypatch):
        """Deleting the file but keeping its key left dead entries forever."""
        monkeypatch.setattr(bootstrap, "OBSOLETE_FILES", [".claude/hooks/gone.cjs"])
        monkeypatch.setattr(bootstrap, "OBSOLETE_DIRS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_SETTINGS_HOOKS", [])
        monkeypatch.setattr(bootstrap, "OBSOLETE_LOCAL_SETTINGS_PATTERNS", [])
        hooks = tmp_path / ".claude" / "hooks"
        hooks.mkdir(parents=True)
        (hooks / "gone.cjs").write_text("// old hook", encoding="utf-8")
        manifest = {"files": {"hooks/gone.cjs": "sha256:abc"}}

        report = cleanup_obsolete(tmp_path, manifest, dry_run=False)

        assert report["removed_files"] == [".claude/hooks/gone.cjs"]
        assert not (hooks / "gone.cjs").exists()
        assert manifest["files"] == {}


class TestExistingInstallDetection:
    def test_manifest_marks_an_install(self, tmp_path):
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / ".manifest.json").write_text("{}", encoding="utf-8")
        assert _has_existing_install(tmp_path)

    def test_hooks_directory_marks_a_pre_manifest_install(self, tmp_path):
        hooks = tmp_path / ".claude" / "hooks"
        hooks.mkdir(parents=True)
        (hooks / "bash-guard.cjs").write_text("//", encoding="utf-8")
        assert _has_existing_install(tmp_path)

    def test_empty_directory_is_a_fresh_project(self, tmp_path):
        assert not _has_existing_install(tmp_path)

    def test_init_on_an_existing_install_runs_cleanup(self, tmp_path, monkeypatch):
        """`npx claude-protocol init` passes no --upgrade. Without this, the
        project keeps hooks this version no longer ships, next to the new
        ones."""
        save_manifest(tmp_path, {"version": "3.5.0", "files": {}})
        calls = []
        monkeypatch.setattr(bootstrap, "cleanup_obsolete",
                            lambda *a, **kw: calls.append(a) or {
                                "removed_files": [], "removed_dirs": [],
                                "stripped_settings_hooks": [],
                                "stripped_local_patterns": [], "backups": [None]})
        _stub_heavy_steps(monkeypatch)

        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--project-dir", str(tmp_path)])
        with pytest.raises(SystemExit) as exc:
            bootstrap.main()

        assert exc.value.code == 0
        assert len(calls) == 1, "cleanup did not run on an existing install"

    def test_fresh_project_does_not_run_cleanup(self, tmp_path, monkeypatch):
        calls = []
        monkeypatch.setattr(bootstrap, "cleanup_obsolete", lambda *a, **kw: calls.append(a))
        _stub_heavy_steps(monkeypatch)

        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--project-dir", str(tmp_path)])
        with pytest.raises(SystemExit):
            bootstrap.main()

        assert calls == []


class TestLanguageIsRemembered:
    def _run(self, tmp_path, monkeypatch, argv):
        seen = {}

        def record_lang(with_rules, lang, installer, **kwargs):
            seen.setdefault("lang", lang)

        _stub_heavy_steps(monkeypatch)
        monkeypatch.setattr(bootstrap, "copy_rules_and_skills", record_lang)
        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--project-dir", str(tmp_path)] + argv)
        with pytest.raises(SystemExit):
            bootstrap.main()
        return seen.get("lang")

    def test_install_records_the_language(self, tmp_path, monkeypatch):
        self._run(tmp_path, monkeypatch, ["--lang", "ru"])
        assert load_manifest(tmp_path)["lang"] == "ru"

    def test_upgrade_without_lang_keeps_the_installed_one(self, tmp_path, monkeypatch):
        """A Russian project used to flip back to English on every upgrade."""
        save_manifest(tmp_path, {"version": "3.5.0", "files": {}, "lang": "ru"})
        assert self._run(tmp_path, monkeypatch, []) == "ru"

    def test_explicit_lang_wins_over_the_manifest(self, tmp_path, monkeypatch):
        save_manifest(tmp_path, {"version": "3.5.0", "files": {}, "lang": "ru"})
        assert self._run(tmp_path, monkeypatch, ["--lang", "en"]) == "en"

    def test_fresh_project_defaults_to_english(self, tmp_path, monkeypatch):
        assert self._run(tmp_path, monkeypatch, []) == "en"


class TestSettingsAndClaudeMdSafety:
    def test_settings_json_is_backed_up_before_the_merge(self, tmp_path):
        """The merge is the only write into a file the user owns."""
        claude = tmp_path / ".claude"
        claude.mkdir()
        original = json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [
                {"type": "command", "command": "node .claude/hooks/bash-guard.cjs"}]}]}},
            indent=2)
        (claude / "settings.json").write_text(original, encoding="utf-8")

        copy_settings_and_claude_md("Demo", _installer(tmp_path))

        backup = claude / ".upgrades" / "settings.json.before-merge"
        assert backup.exists()
        assert backup.read_text(encoding="utf-8") == original
        assert "CLAUDE_PROJECT_DIR" in (claude / "settings.json").read_text(encoding="utf-8")

    def test_an_unparseable_settings_json_is_kept_before_replacing_it(self, tmp_path):
        """Merging is impossible, replacing is fine — losing it silently is not."""
        claude = tmp_path / ".claude"
        claude.mkdir()
        broken = b'{"hooks": {  <- someone was editing this\r\n'
        (claude / "settings.json").write_bytes(broken)

        copy_settings_and_claude_md("Demo", _installer(tmp_path))

        assert "CLAUDE_PROJECT_DIR" in read_verbatim(claude / "settings.json")
        kept = claude / ".upgrades" / "settings.json.before-merge"
        assert kept.exists(), "the file we could not parse was replaced with no copy"
        assert kept.read_bytes() == broken, "the copy is not byte-for-byte"

    def test_existing_claude_md_is_kept_and_template_offered(self, tmp_path):
        """A CLAUDE.md a human has edited is never rewritten — but the current
        template has to reach them somehow."""
        mine = "# My project\n\n## Workflow\n\nbeads all the way\n"
        (tmp_path / "CLAUDE.md").write_text(mine, encoding="utf-8")
        (tmp_path / ".claude").mkdir()

        copy_settings_and_claude_md("Demo", _installer(tmp_path))

        assert (tmp_path / "CLAUDE.md").read_text(encoding="utf-8") == mine
        offered = tmp_path / ".claude" / ".upgrades" / "CLAUDE.md"
        assert offered.exists()
        assert "Demo" in offered.read_text(encoding="utf-8")


# ============================================================================
# What happens to a file the user edited
# ============================================================================
# Silently keeping it and dropping ours in .upgrades/ turned every upgrade into
# homework. Now it is a question — but only where someone can answer it.


def _stub_external(monkeypatch):
    """bd and bd doctor — everything that leaves the process."""
    monkeypatch.setattr(bootstrap, "install_beads", lambda pd, *a, **kw: True)
    monkeypatch.setattr(bootstrap, "run_bd_doctor", lambda *a, **kw: None)


def _snapshot(root):
    """Every file under root, by path, as bytes."""
    return {str(f.relative_to(root)): f.read_bytes()
            for f in root.rglob('*') if f.is_file()}


def _explode(_):
    """input() for a run where nobody should be asked anything."""
    raise AssertionError("asked a question that nobody should have been asked")


def _copy_rules(tmp_path, manifest, *, force=False, prompt=None, dry_run=False):
    """copy_rules_and_skills, and the installer it takes, in one call."""
    installer = _installer(tmp_path, manifest, force=force, prompt=prompt,
                           dry_run=dry_run)
    copy_rules_and_skills(True, "en", installer)
    return installer.skipped


def _modified_rule(tmp_path, name="implementation-standard.md", text="mine\n"):
    """A project with one rule the user has edited (hash no longer matches)."""
    rules = tmp_path / ".claude" / "rules"
    rules.mkdir(parents=True)
    (rules / name).write_text(text, encoding="utf-8")
    return {"files": {f"rules/{name}": "sha256:something-else"}}


class TestConflictPromptDecides:
    def test_keeps_yours_by_default_on_empty_answer(self, tmp_path, monkeypatch):
        prompt = bootstrap.ConflictPrompt(interactive=True)
        monkeypatch.setattr("builtins.input", lambda _: "")
        target = tmp_path / "f.md"
        target.write_text("mine", encoding="utf-8")

        assert prompt.ask("rules/x.md", target, "ours") == bootstrap.ConflictPrompt.KEEP

    def test_takes_ours_on_t(self, tmp_path, monkeypatch):
        prompt = bootstrap.ConflictPrompt(interactive=True)
        monkeypatch.setattr("builtins.input", lambda _: "t")
        target = tmp_path / "f.md"
        target.write_text("mine", encoding="utf-8")

        assert prompt.ask("rules/x.md", target, "ours") == bootstrap.ConflictPrompt.TAKE

    def test_capital_answer_sticks_for_the_rest(self, tmp_path, monkeypatch):
        """Eight edited rules must not mean eight questions."""
        prompt = bootstrap.ConflictPrompt(interactive=True)
        answers = iter(["T"])
        monkeypatch.setattr("builtins.input", lambda _: next(answers))
        target = tmp_path / "f.md"
        target.write_text("mine", encoding="utf-8")

        assert prompt.ask("rules/a.md", target, "ours") == bootstrap.ConflictPrompt.TAKE
        # input() would raise StopIteration if it were consulted again
        assert prompt.ask("rules/b.md", target, "ours") == bootstrap.ConflictPrompt.TAKE
        assert not prompt.will_ask

    def test_unknown_answer_asks_again(self, tmp_path, monkeypatch):
        prompt = bootstrap.ConflictPrompt(interactive=True)
        answers = iter(["what?", "t"])
        monkeypatch.setattr("builtins.input", lambda _: next(answers))
        target = tmp_path / "f.md"
        target.write_text("mine", encoding="utf-8")

        assert prompt.ask("rules/x.md", target, "ours") == bootstrap.ConflictPrompt.TAKE

    def test_diff_then_decide(self, tmp_path, monkeypatch, capsys):
        prompt = bootstrap.ConflictPrompt(interactive=True)
        answers = iter(["d", "k"])
        monkeypatch.setattr("builtins.input", lambda _: next(answers))
        target = tmp_path / "f.md"
        target.write_text("line one\nline two\n", encoding="utf-8")

        assert prompt.ask("rules/x.md", target, "line one\nline three\n") == "keep"
        shown = capsys.readouterr().out
        assert "-line two" in shown and "+line three" in shown

    def test_no_answer_available_keeps_yours(self, tmp_path, monkeypatch):
        """Ctrl-C or a closed stdin must never mean 'overwrite my work'."""
        prompt = bootstrap.ConflictPrompt(interactive=True)

        def refuse(_):
            raise EOFError

        monkeypatch.setattr("builtins.input", refuse)
        target = tmp_path / "f.md"
        target.write_text("mine", encoding="utf-8")

        assert prompt.ask("rules/x.md", target, "ours") == bootstrap.ConflictPrompt.KEEP

    def test_non_interactive_never_asks(self, tmp_path, monkeypatch):
        prompt = bootstrap.ConflictPrompt(interactive=False)

        monkeypatch.setattr("builtins.input", _explode)
        target = tmp_path / "f.md"
        target.write_text("mine", encoding="utf-8")

        assert prompt.ask("rules/x.md", target, "ours") == bootstrap.ConflictPrompt.KEEP
        assert not prompt.will_ask


# ==========================================================================
# Nothing is ever lost, whichever kind of file it is
# ==========================================================================
# Agents, rules and the skill were three copies of the same eighteen lines, and
# each grew its own test class around its own copy. They are one method now, so
# what they promise is proved once, over all three — and a fourth kind of file
# costs one line here instead of eighty.

MINE = "MY OWN version, edited by hand\n"

MANAGED = {
    "agent": "agents/code-reviewer.md",
    "rule": "rules/implementation-standard.md",
    "skill": "skills/project-discovery/SKILL.md",
}


def _edited(tmp_path, kind):
    """A project carrying one file of ours that its owner has since edited."""
    rel_key = MANAGED[kind]
    dest = tmp_path / ".claude" / rel_key
    dest.parent.mkdir(parents=True, exist_ok=True)
    write_verbatim(dest, MINE)
    return {"files": {rel_key: "sha256:something-else"}}


def _install_kind(tmp_path, kind, manifest, *, force=False, prompt=None,
                  dry_run=False):
    """Run the step that installs that kind of file. Returns the installer."""
    installer = _installer(tmp_path, manifest, force=force, prompt=prompt,
                           dry_run=dry_run)
    if kind == "agent":
        bootstrap.copy_agents("Demo", installer)
    else:  # the rule and the skill both arrive through this one step
        copy_rules_and_skills(True, "en", installer)
    return installer


def _answering(answer, monkeypatch):
    """A prompt that a person answers with `answer`."""
    monkeypatch.setattr("builtins.input", lambda _: answer)
    return bootstrap.ConflictPrompt(interactive=True)


@pytest.mark.parametrize("kind", list(MANAGED))
class TestEveryManagedFileKeepsThePromise:
    def test_an_edit_is_a_question(self, tmp_path, kind, monkeypatch):
        manifest = _edited(tmp_path, kind)
        asked = []
        monkeypatch.setattr("builtins.input", lambda _: asked.append(1) or "k")

        _install_kind(tmp_path, kind, manifest,
                      prompt=bootstrap.ConflictPrompt(interactive=True))

        assert asked, "a file the user edited was replaced without asking"
        assert read_verbatim(tmp_path / ".claude" / MANAGED[kind]) == MINE

    def test_keeping_yours_saves_ours_beside_it(self, tmp_path, kind, monkeypatch):
        manifest = _edited(tmp_path, kind)

        installer = _install_kind(tmp_path, kind, manifest,
                                  prompt=_answering("k", monkeypatch))

        rel_key = MANAGED[kind]
        assert read_verbatim(tmp_path / ".claude" / rel_key) == MINE
        assert rel_key in installer.skipped
        assert (tmp_path / ".claude" / ".upgrades" / rel_key).exists()

    def test_taking_ours_saves_yours_beside_it(self, tmp_path, kind, monkeypatch):
        manifest = _edited(tmp_path, kind)

        _install_kind(tmp_path, kind, manifest, prompt=_answering("t", monkeypatch))

        rel_key = MANAGED[kind]
        assert read_verbatim(tmp_path / ".claude" / rel_key) != MINE
        mine = tmp_path / ".claude" / ".upgrades" / (rel_key + ".mine")
        assert read_verbatim(mine) == MINE, "the copy is not byte-for-byte"

    def test_taking_ours_records_the_new_hash(self, tmp_path, kind, monkeypatch):
        """Otherwise the same file is reported as modified on the next upgrade."""
        manifest = _edited(tmp_path, kind)

        _install_kind(tmp_path, kind, manifest, prompt=_answering("t", monkeypatch))

        rel_key = MANAGED[kind]
        dest = tmp_path / ".claude" / rel_key
        assert manifest["files"][rel_key] == file_sha256(dest)

    def test_no_terminal_keeps_yours(self, tmp_path, kind, monkeypatch):
        """Batch upgrades, CI and agent-driven runs must not block on input."""
        monkeypatch.setattr("builtins.input", _explode)
        manifest = _edited(tmp_path, kind)

        _install_kind(tmp_path, kind, manifest,
                      prompt=bootstrap.ConflictPrompt(interactive=False))

        assert read_verbatim(tmp_path / ".claude" / MANAGED[kind]) == MINE

    def test_force_replaces_it_and_keeps_a_copy(self, tmp_path, kind):
        """should_update_file answers "forced" without ever looking at the file."""
        manifest = _edited(tmp_path, kind)

        _install_kind(tmp_path, kind, manifest, force=True)

        rel_key = MANAGED[kind]
        assert read_verbatim(tmp_path / ".claude" / rel_key) != MINE
        mine = tmp_path / ".claude" / ".upgrades" / (rel_key + ".mine")
        assert read_verbatim(mine) == MINE, "the copy is not byte-for-byte"

    def test_a_preview_with_force_writes_nothing(self, tmp_path, kind):
        manifest = _edited(tmp_path, kind)
        before = _snapshot(tmp_path)

        _install_kind(tmp_path, kind, manifest, force=True, dry_run=True)

        assert _snapshot(tmp_path) == before
        assert not (tmp_path / ".claude" / ".upgrades").exists()

    def test_an_untouched_file_is_updated_silently(self, tmp_path, kind, monkeypatch):
        monkeypatch.setattr("builtins.input", _explode)
        manifest = {"files": {}}

        _install_kind(tmp_path, kind, manifest)

        rel_key = MANAGED[kind]
        dest = tmp_path / ".claude" / rel_key
        assert dest.exists()
        assert manifest["files"][rel_key] == file_sha256(dest)

    def test_an_older_copy_nobody_edited_is_replaced_silently(
            self, tmp_path, kind, monkeypatch):
        """The upgrade itself: the file is there, its hash is on record, and
        ours has changed since - an agent rewritten between two releases."""
        monkeypatch.setattr("builtins.input", _explode)
        rel_key = MANAGED[kind]
        dest = tmp_path / ".claude" / rel_key
        dest.parent.mkdir(parents=True, exist_ok=True)
        write_verbatim(dest, "the version we shipped last time\n")
        manifest = {"files": {rel_key: file_sha256(dest)}}

        installer = _install_kind(tmp_path, kind, manifest)

        ours = read_verbatim(TEMPLATES_DIR / rel_key).replace("[Project]", "Demo")
        assert read_verbatim(dest) == ours
        assert rel_key not in installer.skipped
        assert not (tmp_path / ".claude" / ".upgrades").exists()
        assert manifest["files"][rel_key] == file_sha256(dest)


class TestPromptWiring:
    def _run(self, tmp_path, monkeypatch, argv, isatty=True):
        asked = []
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: isatty)

        def record_prompt(with_rules, lang, installer, **kwargs):
            asked.append(installer.prompt.will_ask)

        _stub_heavy_steps(monkeypatch)
        monkeypatch.setattr(bootstrap, "copy_rules_and_skills", record_prompt)
        monkeypatch.setattr(sys, "argv",
                            ["bootstrap.py", "--project-dir", str(tmp_path)] + argv)
        with pytest.raises(SystemExit):
            bootstrap.main()
        return asked[0]

    def test_asks_on_a_terminal(self, tmp_path, monkeypatch):
        assert self._run(tmp_path, monkeypatch, []) is True

    @pytest.mark.parametrize("lang, words", [
        ("en", "Files you edited will be shown one by one"),
        ("ru", "Файлы, которые вы меняли, покажем по одному"),
    ])
    def test_the_note_follows_the_language(self, tmp_path, monkeypatch, capsys,
                                           lang, words):
        """Printed right before the tracker question, so in its language."""
        self._run(tmp_path, monkeypatch, ["--lang", lang])
        assert words in capsys.readouterr().out

    def test_silent_without_a_terminal(self, tmp_path, monkeypatch):
        """Batch upgrades, CI and agent-driven runs must not block on input."""
        assert self._run(tmp_path, monkeypatch, [], isatty=False) is False

    def test_force_does_not_ask(self, tmp_path, monkeypatch):
        assert self._run(tmp_path, monkeypatch, ["--force"]) is False

    def test_keep_mine_does_not_ask(self, tmp_path, monkeypatch):
        assert self._run(tmp_path, monkeypatch, ["--keep-mine"]) is False

    def test_dry_run_does_not_ask(self, tmp_path, monkeypatch):
        assert self._run(tmp_path, monkeypatch, ["--dry-run"]) is False


# ============================================================================
# --dry-run
# ============================================================================
# The flag says "print the plan without writing anything", and the README tells
# people to run it first. Only the cleanup pass honoured it: the copy steps
# wrote files regardless, so the preview changed the project it previewed.


class TestDryRunWritesNothing:
    def test_fresh_project_stays_empty(self, tmp_path, monkeypatch):
        _stub_external(monkeypatch)

        rc = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=True,
        )

        assert rc == 0
        assert list(tmp_path.rglob("*")) == [], "dry run created files"

    def test_existing_install_is_left_byte_for_byte(self, tmp_path, monkeypatch):
        _stub_external(monkeypatch)
        # A real install first...
        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=False,
        )
        before = _snapshot(tmp_path)
        assert before, "nothing was installed, the test proves nothing"

        # ...then a preview of the next upgrade
        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=True, dry_run=True,
        )

        assert _snapshot(tmp_path) == before

    def test_preview_still_reports_what_would_happen(self, tmp_path, monkeypatch, capsys):
        _stub_external(monkeypatch)

        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=True,
        )

        out = capsys.readouterr().out
        assert "[DRY-RUN] settings.json" in out
        assert "[DRY-RUN] rules/beads-workflow.md" in out
        assert "[DRY-RUN] CLAUDE.md" in out

    def test_a_modified_rule_leaves_no_upgrade_file(self, tmp_path):
        """Saving the losing version is a write too, and a preview makes none."""
        manifest = _modified_rule(tmp_path)

        _copy_rules(tmp_path, manifest, force=False,
                    prompt=bootstrap.ConflictPrompt(interactive=False),
                    dry_run=True)

        assert not (tmp_path / ".claude" / ".upgrades").exists()


# ============================================================================
# CLAUDE.md — our block, and only our block
# ============================================================================
# CLAUDE.md carries the project overview, the tech stack and the current state,
# so it is never overwritten wholesale. Until now that also meant our
# instructions inside it were never updated: the template landed in .upgrades/
# and a human merged it by hand. Markers make the replacement automatic and
# bounded — everything outside them is not ours to touch.


LEGACY_CLAUDE_MD = """# Demo

## Project Overview

We sell widgets, and only this file says so.

## Tech Stack

- Rust

## Your Identity

**You are an orchestrator and co-pilot.**

- wording from 3.5 that nobody ships any more

## Workflow

old workflow text

### Quick Fix (<10 lines, feature branch only)

branch off main first

## Investigation Before Delegation

lead with evidence

## Bug Fixes & Follow-Up

closed beads stay closed

## Agents

- code-reviewer

## Current State

Mid-migration, and this sentence must survive.
"""


def _template_text(name="Demo"):
    return bootstrap.claude_md_template("en", bootstrap.TRACKERS["beads"]) \
        .replace("[Project]", name)


def _template_region():
    """The template's block with LF endings, as bootstrap hashes it: a
    core.autocrlf=true checkout reads the template with CRLF."""
    text = _template_text()
    start, end = marked_span(text)
    return bootstrap._lf(text[start:end])


def _installed_project(tmp_path, block="## Your Identity\n\nwhat 3.7 shipped\n"):
    """A CLAUDE.md we installed and nobody has edited since."""
    region = ("<!-- claude-protocol:begin · managed block -->\n\n"
              + block + "\n<!-- claude-protocol:end -->")
    write_verbatim(tmp_path / "CLAUDE.md",
                   "# Demo\n\n## Project Overview\n\nWe sell widgets.\n\n"
                   + region + "\n\n## Current State\n\nMid-migration.\n")
    (tmp_path / ".claude").mkdir(exist_ok=True)
    return {"files": {}, "regions": {"CLAUDE.md": content_sha256(region)}}


class TestClaudeMdSpans:
    def test_marked_span_covers_both_markers(self):
        text = ("before\n<!-- claude-protocol:begin -->\nours\n"
                "<!-- claude-protocol:end -->\nafter\n")
        start, end = marked_span(text)
        assert text[start:end] == ("<!-- claude-protocol:begin -->\nours\n"
                                   "<!-- claude-protocol:end -->")

    def test_marked_span_is_none_without_markers(self):
        assert marked_span("just a file\n") is None

    def test_marked_span_needs_the_closing_marker(self):
        """Half a pair is not a block — falling back beats guessing an end."""
        assert marked_span("<!-- claude-protocol:begin -->\nours\n") is None

    def test_the_shipped_template_carries_the_markers(self):
        region = _template_region()
        assert "## Your Identity" in region and "## Project memory" in region
        assert "## Project Overview" not in region, "the user's own section is inside ours"
        assert "## Current State" not in region, "the user's own section is inside ours"

    def test_unmarked_span_finds_a_v3_block(self):
        start, end = unmarked_span(LEGACY_CLAUDE_MD)
        block = LEGACY_CLAUDE_MD[start:end]
        assert block.startswith("## Your Identity")
        assert block.endswith("- code-reviewer\n")
        assert "We sell widgets" not in block
        assert "Mid-migration" not in block

    def test_unmarked_span_stops_at_a_foreign_heading(self):
        """A section the user put between ours must never be swallowed."""
        text = "## Your Identity\n\nours\n\n## Deployment\n\nmine\n\n## Agents\n\nours\n"
        start, end = unmarked_span(text)
        assert text[start:end] == "## Your Identity\n\nours\n"

    def test_unmarked_span_keeps_level_three_headings_inside(self):
        start, end = unmarked_span(LEGACY_CLAUDE_MD)
        assert "### Quick Fix" in LEGACY_CLAUDE_MD[start:end]

    def test_unmarked_span_is_none_without_our_first_heading(self):
        assert unmarked_span("# Mine\n\n## Workflow\n\nbeads all the way\n") is None

    def test_splice_keeps_crlf(self):
        text = ("a\r\n<!-- claude-protocol:begin -->\r\nold\r\n"
                "<!-- claude-protocol:end -->\r\nb\r\n")
        out = splice(text, marked_span(text),
                     "<!-- claude-protocol:begin -->\nnew\n<!-- claude-protocol:end -->")
        assert "new" in out
        assert "\n" not in out.replace("\r\n", ""), "a lone LF crept into a CRLF file"

    def test_splice_keeps_lf(self):
        text = "a\n<!-- claude-protocol:begin -->\nold\n<!-- claude-protocol:end -->\nb\n"
        out = splice(text, marked_span(text),
                     "<!-- claude-protocol:begin -->\r\nnew\r\n<!-- claude-protocol:end -->")
        assert "\r" not in out, "a CR crept into an LF file"


class TestClaudeMdBlockIsRefreshed:
    def test_a_new_file_gets_the_markers_and_is_recorded(self, tmp_path):
        manifest = {"files": {}}

        _claude_md(tmp_path, manifest)

        assert marked_span(read_verbatim(tmp_path / "CLAUDE.md")) is not None
        assert manifest["regions"]["CLAUDE.md"] == content_sha256(_template_region())

    def test_the_block_is_refreshed_without_a_question(self, tmp_path, monkeypatch):
        manifest = _installed_project(tmp_path)
        monkeypatch.setattr("builtins.input", _explode)

        _claude_md(tmp_path, manifest, asks=True)

        text = read_verbatim(tmp_path / "CLAUDE.md")
        assert "what 3.7 shipped" not in text
        assert "**You are an orchestrator and co-pilot.**" in text
        assert manifest["regions"]["CLAUDE.md"] == content_sha256(_template_region())

    def test_the_users_own_text_is_left_alone(self, tmp_path):
        manifest = _installed_project(tmp_path)

        _claude_md(tmp_path, manifest)

        text = read_verbatim(tmp_path / "CLAUDE.md")
        assert text.startswith("# Demo\n\n## Project Overview\n\nWe sell widgets.\n\n")
        assert text.endswith("\n\n## Current State\n\nMid-migration.\n")

    def test_a_crlf_file_stays_crlf(self, tmp_path):
        manifest = _installed_project(tmp_path)
        path = tmp_path / "CLAUDE.md"
        write_verbatim(path, read_verbatim(path).replace("\n", "\r\n"))

        _claude_md(tmp_path, manifest)

        text = read_verbatim(path)
        assert "**You are an orchestrator and co-pilot.**" in text
        assert "\n" not in text.replace("\r\n", ""), "the file was flipped to LF"

    def test_appending_writes_only_our_block(self, tmp_path):
        write_verbatim(tmp_path / "CLAUDE.md", "# Demo\n\n## Build\n\nmake all\n")
        manifest = {"files": {}}

        _claude_md(tmp_path, manifest)

        text = read_verbatim(tmp_path / "CLAUDE.md")
        assert "## Build" in text and "# Beads Orchestration" in text
        assert marked_span(text) is not None
        assert "## Tech Stack" not in text, "the template's own sections leaked in"
        assert manifest["regions"]["CLAUDE.md"] == content_sha256(_template_region())


class TestClaudeMdAsksBeforeTouchingYourEdits:
    def _edited_inside(self, tmp_path):
        manifest = _installed_project(tmp_path)
        path = tmp_path / "CLAUDE.md"
        write_verbatim(path, read_verbatim(path).replace(
            "what 3.7 shipped", "what 3.7 shipped, plus a rule I added"))
        return manifest

    def _legacy(self, tmp_path):
        write_verbatim(tmp_path / "CLAUDE.md", LEGACY_CLAUDE_MD)
        (tmp_path / ".claude").mkdir(exist_ok=True)
        return {"files": {}}

    def test_an_edit_inside_the_block_is_a_question(self, tmp_path, monkeypatch):
        manifest = self._edited_inside(tmp_path)
        asked = []
        monkeypatch.setattr("builtins.input", lambda _: asked.append(1) or "k")

        _claude_md(tmp_path, manifest, asks=True)

        assert asked, "an edited block was replaced without asking"
        assert "plus a rule I added" in read_verbatim(tmp_path / "CLAUDE.md")

    def test_keeping_your_block_saves_ours_beside_it(self, tmp_path, monkeypatch):
        manifest = self._edited_inside(tmp_path)
        monkeypatch.setattr("builtins.input", lambda _: "k")

        _claude_md(tmp_path, manifest, asks=True)

        ours = read_verbatim(tmp_path / ".claude" / ".upgrades" / "CLAUDE.md")
        assert "**You are an orchestrator and co-pilot.**" in ours
        assert "We sell widgets." in ours, "the offer dropped the user's own sections"

    def test_taking_our_block_saves_your_whole_file(self, tmp_path, monkeypatch):
        manifest = self._edited_inside(tmp_path)
        monkeypatch.setattr("builtins.input", lambda _: "t")

        _claude_md(tmp_path, manifest, asks=True)

        text = read_verbatim(tmp_path / "CLAUDE.md")
        assert "plus a rule I added" not in text
        assert "We sell widgets." in text and "Mid-migration." in text
        mine = read_verbatim(tmp_path / ".claude" / ".upgrades" / "CLAUDE.md.mine")
        assert "plus a rule I added" in mine
        assert manifest["regions"]["CLAUDE.md"] == content_sha256(_template_region())

    def test_an_unmarked_block_asks_before_marking(self, tmp_path, monkeypatch):
        manifest = self._legacy(tmp_path)
        monkeypatch.setattr("builtins.input", lambda _: "t")

        _claude_md(tmp_path, manifest, asks=True)

        text = read_verbatim(tmp_path / "CLAUDE.md")
        assert marked_span(text) is not None
        assert "wording from 3.5" not in text
        assert "We sell widgets, and only this file says so." in text
        assert "Mid-migration, and this sentence must survive." in text

    def test_refusing_to_mark_leaves_the_file_alone(self, tmp_path, monkeypatch):
        manifest = self._legacy(tmp_path)
        monkeypatch.setattr("builtins.input", lambda _: "k")

        _claude_md(tmp_path, manifest, asks=True)

        assert read_verbatim(tmp_path / "CLAUDE.md") == LEGACY_CLAUDE_MD
        assert (tmp_path / ".claude" / ".upgrades" / "CLAUDE.md").exists()

    def test_no_terminal_never_asks_and_keeps_your_file(self, tmp_path, monkeypatch):
        manifest = self._legacy(tmp_path)
        monkeypatch.setattr("builtins.input", _explode)

        _claude_md(tmp_path, manifest, asks=False)

        assert read_verbatim(tmp_path / "CLAUDE.md") == LEGACY_CLAUDE_MD

    def test_markers_without_a_recorded_hash_are_a_question(self, tmp_path, monkeypatch):
        """Markers alone do not prove the block is ours.

        The manifest can be lost, unreadable or hand-edited, and a file can
        quote both marker strings in its own prose. Replacing what sits between
        them on that evidence deletes text nobody agreed to lose.
        """
        manifest = _installed_project(tmp_path)
        del manifest["regions"]["CLAUDE.md"]
        asked = []
        monkeypatch.setattr("builtins.input", lambda _: asked.append(1) or "k")

        _claude_md(tmp_path, manifest, asks=True)

        assert asked, "replaced a block we have no record of installing"
        assert "what 3.7 shipped" in read_verbatim(tmp_path / "CLAUDE.md")

    def test_prose_quoting_the_markers_is_not_gutted(self, tmp_path, monkeypatch):
        """A 'how upgrades work' section mentioning both markers is still text."""
        write_verbatim(tmp_path / "CLAUDE.md",
                       "# Demo\n\n## How upgrades work\n\n"
                       "Our block starts at <!-- claude-protocol:begin --> and\n"
                       "runs to <!-- claude-protocol:end -->, and nothing else moves.\n")
        (tmp_path / ".claude").mkdir(exist_ok=True)
        monkeypatch.setattr("builtins.input", _explode)

        _claude_md(tmp_path, {"files": {}}, asks=False)

        text = read_verbatim(tmp_path / "CLAUDE.md")
        assert "runs to <!-- claude-protocol:end -->, and nothing else moves." in text

    def test_an_unreadable_manifest_does_not_cost_you_the_block(self, tmp_path, monkeypatch):
        """load_manifest swallows a parse error and returns an empty manifest."""
        _stub_external(monkeypatch)
        monkeypatch.setattr("builtins.input", _explode)
        _installed_project(tmp_path, block="## Your Identity\n\nMY OWN RULE: no Friday deploys.\n")
        (tmp_path / ".claude" / ".manifest.json").write_text("{ broken", encoding="utf-8")

        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=False, keep_mine=True,
        )

        assert "MY OWN RULE" in read_verbatim(tmp_path / "CLAUDE.md")

    def test_force_marks_the_block_without_asking(self, tmp_path, monkeypatch):
        """--force answers 'take ours' in advance, for CLAUDE.md too."""
        _stub_external(monkeypatch)
        monkeypatch.setattr("builtins.input", _explode)
        write_verbatim(tmp_path / "CLAUDE.md", LEGACY_CLAUDE_MD)

        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=True, upgrade=False, dry_run=False,
        )

        text = read_verbatim(tmp_path / "CLAUDE.md")
        assert marked_span(text) is not None
        assert "Mid-migration, and this sentence must survive." in text
        assert load_manifest(tmp_path).get("regions", {}).get("CLAUDE.md")

    def test_keep_mine_leaves_the_block_unmarked(self, tmp_path, monkeypatch):
        _stub_external(monkeypatch)
        monkeypatch.setattr("builtins.input", _explode)
        write_verbatim(tmp_path / "CLAUDE.md", LEGACY_CLAUDE_MD)

        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=False,
            keep_mine=True,
        )

        assert read_verbatim(tmp_path / "CLAUDE.md") == LEGACY_CLAUDE_MD


# ============================================================================
# --force still keeps what it overwrites
# ============================================================================
# should_update_file answers "forced" before the conflict prompt is ever
# reached, so under --force nothing saved the user's version and an edited rule
# was simply gone. Everywhere else in the upgrade the losing version survives.
# That --force keeps a copy is proved for every kind of file above; what is left
# here is the awkward company it keeps — an untouched file, a manifest someone
# hand-edited, a path we cannot read.


class TestForceKeepsWhatItOverwrites:
    def test_a_file_you_never_touched_leaves_no_copy(self, tmp_path, monkeypatch):
        """A .mine for every untouched file would bury the ones that matter."""
        _stub_external(monkeypatch)
        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=False,
        )

        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=True, upgrade=False, dry_run=False,
        )

        upgrades = tmp_path / ".claude" / ".upgrades"
        assert not list(upgrades.rglob("*.mine"))

    def test_a_hand_broken_manifest_does_not_crash_the_run(self, tmp_path, monkeypatch):
        """A hand-edited .manifest.json can carry "files": null."""
        _stub_external(monkeypatch)
        _modified_rule(tmp_path, text="my own standard\n")
        (tmp_path / ".claude" / ".manifest.json").write_text(
            '{"version": "3.7.0", "files": null}', encoding="utf-8")

        rc = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=True, upgrade=False, dry_run=False,
        )

        assert rc == 0
        mine = tmp_path / ".claude" / ".upgrades" / "rules" / "implementation-standard.md.mine"
        assert mine.exists()

    def test_a_file_that_cannot_be_read_is_not_a_crash(self, tmp_path):
        """The docstring promises this; the hashing call used to sit outside the try.

        A directory where we ship a file is the honest way to make the read
        fail on every platform — no mock required.
        """
        dest = tmp_path / "rules" / "x.md"
        dest.mkdir(parents=True)

        assert _installer(tmp_path).keep_theirs("rules/x.md", dest) is False


# ============================================================================
# The project-discovery skill is a prompt, not enforcement code
# ============================================================================
# It used to be rmtree + copytree, "always overwrite — our code". SKILL.md is
# text people tune the way they tune a rule, and it is now asked about exactly
# like one, above. What only a directory can do is carry a file we never
# shipped — and that file was deleted with no copy, on a plain run, no flags.


SKILL_KEY = "skills/project-discovery/SKILL.md"


def _installed_skill(tmp_path, text="MY OWN discovery prompt\n"):
    """A project where the user has edited SKILL.md and left a file beside it."""
    skill = tmp_path / ".claude" / "skills" / "project-discovery"
    skill.mkdir(parents=True)
    write_verbatim(skill / "SKILL.md", text)
    write_verbatim(skill / "our-notes.md", "notes I keep here\n")
    return {"files": {SKILL_KEY: "sha256:something-else"}}


class TestSkillIsNotBulldozed:
    def test_a_file_of_yours_beside_it_survives(self, tmp_path):
        manifest = _installed_skill(tmp_path)

        _copy_rules(tmp_path, manifest, force=False, dry_run=False)

        notes = tmp_path / ".claude" / "skills" / "project-discovery" / "our-notes.md"
        assert notes.exists(), "a file we never shipped was deleted"
        assert read_verbatim(notes) == "notes I keep here\n"


# ============================================================================
# Something a person made stands where one of our files goes
# ============================================================================
# A directory named like a file we ship, or a plain file named like one of our
# directories. Hashing the first raised, creating the second raised, and the
# traceback took the whole run down with it — settings.json, CLAUDE.md and the
# manifest were never written, so half an upgrade was applied and the person
# was left with a stack trace instead of a sentence.


def _run_bootstrap(tmp_path, monkeypatch, **kw):
    """A full run with only the steps that leave the process stubbed out."""
    _stub_external(monkeypatch)
    monkeypatch.setattr("builtins.input", _explode)
    opts = dict(project_name="Demo", with_rules=True, lang="en",
                force=False, upgrade=False, dry_run=False)
    opts.update(kw)
    return bootstrap.bootstrap_project(project_dir=tmp_path, **opts)


def _finished(tmp_path):
    """Both of these land after every copy step: proof the run was not cut off."""
    return ((tmp_path / ".claude" / "settings.json").exists()
            and load_manifest(tmp_path).get("installed_at") is not None)


@pytest.mark.parametrize("kind", list(MANAGED))
class TestADirectoryWhereOurFileGoes:
    def test_the_rest_of_the_upgrade_still_lands(self, tmp_path, kind, monkeypatch):
        """The manifest knowing the key is what sent should_update_file hashing."""
        rel_key = MANAGED[kind]
        (tmp_path / ".claude" / rel_key).mkdir(parents=True)
        save_manifest(tmp_path, {"files": {rel_key: "sha256:whatever"}})

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 0
        assert _finished(tmp_path), "the upgrade stopped half-way"

    def test_what_is_inside_it_is_untouched(self, tmp_path, kind, monkeypatch):
        rel_key = MANAGED[kind]
        theirs = tmp_path / ".claude" / rel_key
        theirs.mkdir(parents=True)
        write_verbatim(theirs / "note.txt", "a file they put there\n")
        save_manifest(tmp_path, {"files": {rel_key: "sha256:whatever"}})

        _run_bootstrap(tmp_path, monkeypatch)

        assert theirs.is_dir(), "we replaced a directory of theirs with our file"
        assert read_verbatim(theirs / "note.txt") == "a file they put there\n"

    def test_force_does_not_reach_the_write(self, tmp_path, kind, monkeypatch):
        """--force answers before the manifest is read, so it used to crash on
        the write itself rather than on the hash."""
        rel_key = MANAGED[kind]
        theirs = tmp_path / ".claude" / rel_key
        theirs.mkdir(parents=True)

        rc = _run_bootstrap(tmp_path, monkeypatch, force=True)

        assert rc == 0
        assert theirs.is_dir()
        assert _finished(tmp_path), "the upgrade stopped half-way"

    def test_a_preview_says_so_too(self, tmp_path, kind, monkeypatch):
        rel_key = MANAGED[kind]
        (tmp_path / ".claude" / rel_key).mkdir(parents=True)
        save_manifest(tmp_path, {"files": {rel_key: "sha256:whatever"}})
        before = _snapshot(tmp_path)

        rc = _run_bootstrap(tmp_path, monkeypatch, dry_run=True)

        assert rc == 0
        assert _snapshot(tmp_path) == before

    def test_the_closing_report_names_it(self, tmp_path, kind, monkeypatch, capsys):
        rel_key = MANAGED[kind]
        (tmp_path / ".claude" / rel_key).mkdir(parents=True)

        _run_bootstrap(tmp_path, monkeypatch, force=True)

        out = capsys.readouterr().out
        assert "we could not install" in out
        assert rel_key in out.split("we could not install")[1]


class TestAFileWhereOurDirectoryGoes:
    """The blocker is not the destination but one of its parents, so a check on
    the destination alone would walk straight past it."""

    @pytest.mark.parametrize("rel_dir", ["rules", "agents", "hooks",
                                         "skills/project-discovery"])
    def test_the_rest_of_the_upgrade_still_lands(self, tmp_path, monkeypatch,
                                                 rel_dir):
        blocker = tmp_path / ".claude" / rel_dir
        blocker.parent.mkdir(parents=True, exist_ok=True)
        write_verbatim(blocker, "a file they put there\n")

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 0
        assert _finished(tmp_path), "the upgrade stopped half-way"
        assert read_verbatim(blocker) == "a file they put there\n"


class TestADirectoryWhereClaudeMdGoes:
    """CLAUDE.md never goes through Installer.install, so it needs its own."""

    def test_the_rest_of_the_upgrade_still_lands(self, tmp_path, monkeypatch):
        (tmp_path / "CLAUDE.md").mkdir()

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 0
        assert (tmp_path / "CLAUDE.md").is_dir()
        assert _finished(tmp_path), "the upgrade stopped half-way"

    def test_it_is_named_in_the_closing_report(self, tmp_path, monkeypatch, capsys):
        (tmp_path / "CLAUDE.md").mkdir()

        _run_bootstrap(tmp_path, monkeypatch)

        out = capsys.readouterr().out
        assert "CLAUDE.md" in out.split("we could not install")[1]


class TestAFileEditedIntoInvalidUtf8:
    """Reported with pzd, but every read of the user's file was already
    wrapped; the loops read our own template, which is always valid UTF-8."""

    def test_a_plain_run_keeps_it_and_carries_on(self, tmp_path, monkeypatch):
        rules = tmp_path / ".claude" / "rules"
        rules.mkdir(parents=True)
        theirs = rules / "tdd-workflow.md"
        theirs.write_bytes(b"\xff\xfe not utf-8 \x80\n")
        save_manifest(tmp_path, {"files": {"rules/tdd-workflow.md": "sha256:stale"}})

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 0
        assert theirs.read_bytes() == b"\xff\xfe not utf-8 \x80\n"
        assert _finished(tmp_path)

    def test_force_replaces_it_without_a_crash(self, tmp_path, monkeypatch):
        """The copy aside cannot be made — decoding it is what fails — and
        --force still means take ours."""
        rules = tmp_path / ".claude" / "rules"
        rules.mkdir(parents=True)
        theirs = rules / "tdd-workflow.md"
        theirs.write_bytes(b"\xff\xfe not utf-8 \x80\n")

        rc = _run_bootstrap(tmp_path, monkeypatch, force=True)

        assert rc == 0
        assert "TDD" in read_verbatim(theirs)
        assert _finished(tmp_path)


# ============================================================================
# The write paths that do not go through install()
# ============================================================================
# copy_hooks, _install_settings and setup_gitignore each write on their own, and
# .claude/.upgrades is written to from two more places. A check inside install()
# does nothing for any of them.


class TestAHookThatIsADirectory:
    def test_the_rest_of_the_upgrade_still_lands(self, tmp_path, monkeypatch):
        theirs = tmp_path / ".claude" / "hooks" / "bash-guard.cjs"
        theirs.mkdir(parents=True)

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 0
        assert theirs.is_dir()
        assert _finished(tmp_path), "the upgrade stopped half-way"

    def test_the_other_hooks_are_still_installed(self, tmp_path, monkeypatch):
        (tmp_path / ".claude" / "hooks" / "bash-guard.cjs").mkdir(parents=True)

        _run_bootstrap(tmp_path, monkeypatch)

        assert (tmp_path / ".claude" / "hooks" / "session-start.cjs").is_file()


class TestSettingsJsonThatIsADirectory:
    def test_ours_is_not_filed_inside_theirs(self, tmp_path, monkeypatch):
        """shutil.copy2 onto a directory copies into it, quietly and wrongly."""
        theirs = tmp_path / ".claude" / "settings.json"
        theirs.mkdir(parents=True)

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 0
        assert list(theirs.iterdir()) == [], "we filed our settings inside theirs"
        assert _finished(tmp_path), "the upgrade stopped half-way"


class TestAManifestThatIsADirectory:
    """The last write of the run, and the record of which files are ours."""

    def test_the_run_says_so_instead_of_crashing(self, tmp_path, monkeypatch,
                                                 capsys):
        (tmp_path / '.claude' / '.manifest.json').mkdir(parents=True)

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 1
        assert (tmp_path / '.claude' / '.manifest.json').is_dir()
        out = capsys.readouterr().out
        assert 'could not write .claude/.manifest.json' in out

    def test_everything_else_was_still_installed(self, tmp_path, monkeypatch):
        (tmp_path / '.claude' / '.manifest.json').mkdir(parents=True)

        _run_bootstrap(tmp_path, monkeypatch)

        assert (tmp_path / '.claude' / 'settings.json').is_file()
        assert (tmp_path / 'CLAUDE.md').is_file()


class TestAGitignoreThatIsADirectory:
    def test_the_rest_of_the_upgrade_still_lands(self, tmp_path, monkeypatch):
        theirs = tmp_path / ".gitignore"
        theirs.mkdir()

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 0
        assert theirs.is_dir()
        assert _finished(tmp_path), "the upgrade stopped half-way"


class TestClaudeItselfIsAFile:
    """Not a clash to work around: it is every file at once, and the manifest
    we write at the end would have nowhere to go either."""

    def test_the_run_stops_with_a_sentence(self, tmp_path, monkeypatch, capsys):
        theirs = tmp_path / ".claude"
        write_verbatim(theirs, "not a directory\n")

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 1
        assert read_verbatim(theirs) == "not a directory\n"
        out = capsys.readouterr().out
        assert "is a file, not a directory" in out
        assert "Move it aside" in out


# ---------------------------------------------------------------------------
# .claude/.upgrades is where every version that loses is parked. If it cannot
# hold anything, the promise cannot be kept — and the answer is to touch
# nothing, not to overwrite and hope.


def _upgrades_blocked(tmp_path, rule_text="mine\n"):
    """A project with an edited rule and nowhere to park a copy of it."""
    rules = tmp_path / ".claude" / "rules"
    rules.mkdir(parents=True)
    write_verbatim(rules / "tdd-workflow.md", rule_text)
    write_verbatim(tmp_path / ".claude" / ".upgrades", "not a directory\n")
    save_manifest(tmp_path, {"files": {"rules/tdd-workflow.md": "sha256:stale"}})
    return rules / "tdd-workflow.md"


class TestNowhereToParkTheLosingVersion:
    def test_keeping_yours_still_finishes_the_run(self, tmp_path, monkeypatch):
        """Ours is the version that cannot be parked here, and ours ships with
        the package — so the run says so and carries on."""
        theirs = _upgrades_blocked(tmp_path)

        rc = _run_bootstrap(tmp_path, monkeypatch)

        assert rc == 0
        assert read_verbatim(theirs) == "mine\n"
        assert _finished(tmp_path), "the upgrade stopped half-way"

    def test_force_does_not_overwrite_what_it_cannot_save(self, tmp_path,
                                                          monkeypatch):
        """The one outcome this whole file exists to prevent. --force used to
        swallow the failed copy and write over the edit regardless."""
        theirs = _upgrades_blocked(tmp_path)

        rc = _run_bootstrap(tmp_path, monkeypatch, force=True)

        assert rc == 0
        assert read_verbatim(theirs) == "mine\n", "the edit was destroyed"
        assert _finished(tmp_path), "the upgrade stopped half-way"

    def test_it_is_named_in_the_closing_report(self, tmp_path, monkeypatch,
                                               capsys):
        _upgrades_blocked(tmp_path)

        _run_bootstrap(tmp_path, monkeypatch, force=True)

        out = capsys.readouterr().out
        assert "rules/tdd-workflow.md" in out.split("we could not install")[1]

    def test_a_file_we_can_park_is_still_installed(self, tmp_path, monkeypatch):
        """Only the file whose copy failed is held back, not the whole run."""
        _upgrades_blocked(tmp_path)

        _run_bootstrap(tmp_path, monkeypatch, force=True)

        assert "IMPLEMENTATION STANDARD" in read_verbatim(
            tmp_path / ".claude" / "rules" / "implementation-standard.md")


# ============================================================================
# .upgrades/<path>.mine keeps every version it was handed
# ============================================================================
# Our version in .upgrades/<path> can be a single slot — it ships with the
# package and is always recoverable. Theirs is not.


class TestReplacedVersionsAccumulate:
    def test_a_second_different_version_does_not_clobber_the_first(self, tmp_path):
        bootstrap.save_replaced_version(tmp_path, "rules/x.md", "edit A\n")
        bootstrap.save_replaced_version(tmp_path, "rules/x.md", "edit B\n")

        saved = sorted(p.name for p in
                       (tmp_path / ".claude" / ".upgrades" / "rules").iterdir())
        assert len(saved) == 2, saved
        contents = {read_verbatim(tmp_path / ".claude" / ".upgrades" / "rules" / n)
                    for n in saved}
        assert contents == {"edit A\n", "edit B\n"}
        assert read_verbatim(
            tmp_path / ".claude" / ".upgrades" / "rules" / "x.md.mine") == "edit B\n"

    def test_a_failed_write_does_not_cost_you_the_older_copy(self, tmp_path, monkeypatch):
        """Nothing is destroyed before the copy that replaces it exists."""
        bootstrap.save_replaced_version(tmp_path, "rules/x.md", "edit A\n")
        mine = tmp_path / ".claude" / ".upgrades" / "rules" / "x.md.mine"
        real = bootstrap.write_verbatim

        def fail_on_the_spare(path, text):
            if path != mine:
                raise PermissionError("locked")
            return real(path, text)

        monkeypatch.setattr(bootstrap, "write_verbatim", fail_on_the_spare)

        with pytest.raises(PermissionError):
            bootstrap.save_replaced_version(tmp_path, "rules/x.md", "edit B\n")

        assert read_verbatim(mine) == "edit A\n", "the older copy was destroyed"

    def test_an_unreadable_older_copy_is_left_where_it_is(self, tmp_path):
        """Bytes we cannot decode are still the user's text — put ours beside them."""
        mine = tmp_path / ".claude" / ".upgrades" / "rules" / "x.md.mine"
        mine.parent.mkdir(parents=True)
        mine.write_bytes(b"\xff\xfe not utf-8 at all")

        bootstrap.save_replaced_version(tmp_path, "rules/x.md", "edit B\n")

        assert mine.read_bytes() == b"\xff\xfe not utf-8 at all"
        saved = [p for p in mine.parent.iterdir() if p != mine]
        assert len(saved) == 1 and read_verbatim(saved[0]) == "edit B\n"

    def test_the_same_version_twice_leaves_one_file(self, tmp_path):
        bootstrap.save_replaced_version(tmp_path, "rules/x.md", "same\n")
        bootstrap.save_replaced_version(tmp_path, "rules/x.md", "same\n")

        saved = list((tmp_path / ".claude" / ".upgrades" / "rules").iterdir())
        assert len(saved) == 1, [p.name for p in saved]

    def test_two_rounds_of_force_keep_both_edits(self, tmp_path, monkeypatch):
        _stub_external(monkeypatch)
        rule = tmp_path / ".claude" / "rules" / "implementation-standard.md"

        def force_run():
            bootstrap.bootstrap_project(
                project_dir=tmp_path, project_name="Demo", with_rules=True,
                lang="en", force=True, upgrade=False, dry_run=False,
            )

        force_run()
        write_verbatim(rule, "EDIT A: six months of tuning\n")
        force_run()
        write_verbatim(rule, "EDIT B: a different note\n")
        force_run()

        kept = {read_verbatim(p) for p in
                (tmp_path / ".claude" / ".upgrades" / "rules").iterdir() if p.is_file()}
        assert "EDIT A: six months of tuning\n" in kept, "the first edit was clobbered"
        assert "EDIT B: a different note\n" in kept


# ============================================================================
# --dry-run and beads
# ============================================================================
# Every copy step honours the flag; install_beads never took it, so a preview
# of a project without .beads/ created the directory and shelled out to bd.


class _FakeRun:
    returncode = 0
    stdout = ""
    stderr = ""


class TestDryRunDoesNotInstallBeads:
    def test_preview_neither_creates_beads_nor_shells_out(self, tmp_path, monkeypatch):
        ran = []
        monkeypatch.setattr(bootstrap.subprocess, "run",
                            lambda cmd, *a, **kw: ran.append(cmd) or _FakeRun())
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "bd")
        monkeypatch.setattr(bootstrap, "run_bd_doctor", lambda pd: None)

        rc = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=True,
        )

        assert rc == 0
        assert ran == [], f"a preview ran {ran}"
        assert list(tmp_path.rglob("*")) == [], "a preview created files"

    def test_preview_does_not_create_the_project_directory(self, tmp_path, monkeypatch):
        """Zero bytes is not zero writes: the mkdir ran before the flag was read."""
        monkeypatch.setattr(bootstrap.subprocess, "run",
                            lambda cmd, *a, **kw: _FakeRun())
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "bd")
        monkeypatch.setattr(bootstrap, "run_bd_doctor", lambda pd: None)
        target = tmp_path / "not" / "there" / "yet"

        rc = bootstrap.bootstrap_project(
            project_dir=target, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=True,
        )

        assert rc == 0
        assert not target.exists()

    def test_a_real_run_still_installs(self, tmp_path, monkeypatch):
        ran = []

        def fake_run(cmd, *a, **kw):
            ran.append(cmd)
            # `bd init` is what creates .beads/, and install_beads now checks
            # that it really did rather than trusting the exit code.
            if list(cmd)[:2] == ["bd", "init"]:
                Path(kw["cwd"], ".beads").mkdir(parents=True, exist_ok=True)
            return _FakeRun()

        monkeypatch.setattr(bootstrap.subprocess, "run", fake_run)
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "bd")

        assert bootstrap.install_beads(tmp_path) is True
        assert ran, "a real run did not call bd at all"


# ============================================================================
# --all: a batch upgrade does not interrogate
# ============================================================================
# README has always said a batch upgrade keeps your files and saves ours beside
# them. The code only checked isatty, so upgrading twenty projects from your own
# terminal meant twenty rounds of questions.


class TestBatchUpgradeDoesNotAsk:
    def _run(self, tmp_path, monkeypatch, force=False):
        (tmp_path / "proj" / ".beads").mkdir(parents=True, exist_ok=True)
        prompts = []
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        _stub_heavy_steps(monkeypatch)

        def record(with_rules, lang, installer, **kwargs):
            prompts.append(installer.prompt)

        monkeypatch.setattr(bootstrap, "copy_rules_and_skills", record)
        bootstrap.run_batch_upgrade(tmp_path, True, "en", force, False)
        assert len(prompts) == 1
        return prompts[0]

    def test_no_questions_even_at_a_terminal(self, tmp_path, monkeypatch):
        prompt = self._run(tmp_path, monkeypatch)

        assert not prompt.will_ask
        assert prompt.ask("rules/x.md", tmp_path, "ours") == bootstrap.ConflictPrompt.KEEP

    def test_force_still_takes_ours(self, tmp_path, monkeypatch):
        prompt = self._run(tmp_path, monkeypatch, force=True)

        assert not prompt.will_ask
        assert prompt.ask("rules/x.md", tmp_path, "ours") == bootstrap.ConflictPrompt.TAKE

    def test_the_banner_says_what_will_actually_happen(self, tmp_path, monkeypatch,
                                                       capsys):
        """One line tells the operator what is about to hit twenty projects."""
        self._run(tmp_path, monkeypatch)
        kept = capsys.readouterr().out

        self._run(tmp_path, monkeypatch, force=True)
        forced = capsys.readouterr().out

        assert "Files you edited are kept" in kept
        assert "Files you edited are kept" not in forced, "banner contradicts --force"
        assert "Taking our version of every file" in forced


class TestClaudeMdDryRunWritesNothing:
    def _start(self, tmp_path, kind):
        if kind == "installed":
            return _installed_project(tmp_path)
        if kind == "legacy":
            write_verbatim(tmp_path / "CLAUDE.md", LEGACY_CLAUDE_MD)
        elif kind == "plain":
            write_verbatim(tmp_path / "CLAUDE.md", "# Demo\n\n## Build\n\nmake all\n")
        elif kind == "unknown":
            write_verbatim(tmp_path / "CLAUDE.md",
                           "# Mine\n\n## Workflow\n\nbeads all the way\n")
        return {"files": {}}

    @pytest.mark.parametrize("kind",
                             ["missing", "installed", "legacy", "plain", "unknown"])
    def test_every_path_writes_nothing(self, tmp_path, monkeypatch, kind):
        manifest = self._start(tmp_path, kind)
        monkeypatch.setattr("builtins.input", _explode)
        before = _snapshot(tmp_path)

        _claude_md(tmp_path, manifest, asks=False, dry_run=True)

        after = _snapshot(tmp_path)
        assert after == before
        assert ("CLAUDE.md" in manifest.get("regions", {})) is (kind == "installed")


# ============================================================================
# Plugin manifests
# ============================================================================
# The repository is both a marketplace and the plugin it lists: .claude-plugin/
# holds marketplace.json and plugin.json side by side, and the plugin manifest
# points at directories that already exist (templates/agents, templates/hooks)
# rather than a second copy of them. Two copies of a hook would drift.

REPO_ROOT = bootstrap.SCRIPT_DIR
PLUGIN_DIR = REPO_ROOT / ".claude-plugin"


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class TestPluginManifests:
    def test_both_manifests_parse(self):
        assert _read_json(PLUGIN_DIR / "marketplace.json")["name"] == "claude-protocol"
        assert _read_json(PLUGIN_DIR / "plugin.json")["name"] == "claude-protocol"

    def test_the_marketplace_lists_this_repository_as_the_plugin(self):
        entries = _read_json(PLUGIN_DIR / "marketplace.json")["plugins"]

        assert len(entries) == 1
        assert entries[0]["source"] == "./"

    def test_one_version_in_three_places(self):
        """A marketplace entry whose version does not grow leaves every user on
        the copy in their cache, so the three files have to move together."""
        pkg = _read_json(REPO_ROOT / "package.json")["version"]
        market = _read_json(PLUGIN_DIR / "marketplace.json")

        assert _read_json(PLUGIN_DIR / "plugin.json")["version"] == pkg
        assert market["metadata"]["version"] == pkg
        assert market["plugins"][0]["version"] == pkg

    def test_package_json_is_what_npm_pkg_fix_would_leave(self):
        """npm publish rewrites "./scripts/cli.js" and repository.url on the
        fly and warns that the bin "was invalid and removed"; written the way
        npm keeps them, the package publishes as it is in git."""
        pkg = _read_json(REPO_ROOT / "package.json")

        assert pkg["repository"]["url"].startswith("git+")
        assert pkg["repository"]["url"].endswith(".git")
        for name, path in pkg["bin"].items():
            assert not path.startswith("./"), f"bin {name}: npm drops the './'"
            assert (REPO_ROOT / path).is_file(), f"bin {name}: {path} is not there"

    def test_the_cli_has_no_carriage_returns(self):
        """With CRLF the shebang reads 'node\\r': on Linux and macOS npx runs
        the file directly and env answers "env: 'node\\r': No such file or
        directory". Windows hides it, npm's wrapper parses the shebang itself."""
        assert b"\r" not in (REPO_ROOT / "scripts" / "cli.js").read_bytes()

    @pytest.mark.parametrize("key", ["agents", "commands", "skills"])
    def test_every_declared_path_exists(self, key):
        declared = _read_json(PLUGIN_DIR / "plugin.json")[key]
        paths = declared if isinstance(declared, list) else [declared]

        for path in paths:
            assert (REPO_ROOT / path).exists(), \
                f"plugin.json points {key} at {path}, which is not there"

    def test_the_manifest_leaves_the_standard_hooks_file_alone(self):
        """Claude Code loads hooks/hooks.json at the plugin root by itself, and
        the manifest field is for hook files BESIDES that one. Naming it there
        made every plugin load report 'Duplicate hooks file detected' — the
        automatic load won, the manifest one failed, and the noise reached
        everyone who installed the plugin."""
        declared = _read_json(PLUGIN_DIR / "plugin.json").get("hooks")
        paths = [] if declared is None else (
            declared if isinstance(declared, list) else [declared])

        standard = (REPO_ROOT / "hooks" / "hooks.json").resolve()
        for path in paths:
            assert (REPO_ROOT / path).resolve() != standard, \
                "plugin.json declares the hooks file Claude Code already loads"

    def test_the_manifest_lists_both_commands(self):
        declared = _read_json(PLUGIN_DIR / "plugin.json")["commands"]

        assert "./commands/init.md" in declared
        assert "./commands/upgrade.md" in declared

    def test_the_upgrade_command_runs_the_project_half(self):
        """Updating the plugin leaves the rules and the CLAUDE.md block in the
        project as they were; this command is what brings them up."""
        def bootstrap_call(name):
            text = (REPO_ROOT / "commands" / name).read_text(encoding="utf-8")
            calls = [line for line in text.splitlines()
                     if "bootstrap.py" in line and line.startswith("python")]
            assert len(calls) == 1, f"{name}: one bootstrap call expected"
            return calls[0]

        init_call = bootstrap_call("init.md")
        assert init_call.endswith(" $ARGUMENTS")
        expected = init_call[:-len(" $ARGUMENTS")] + " --upgrade $ARGUMENTS"
        assert bootstrap_call("upgrade.md") == expected

    @pytest.mark.parametrize("name", ["init.md", "upgrade.md"])
    def test_each_command_says_how_to_turn_on_auto_update(self, name):
        text = (REPO_ROOT / "commands" / name).read_text(encoding="utf-8")

        assert "Enable auto-update" in text

    def test_the_manifest_lists_every_agent_we_ship(self):
        """`claude plugin validate` rejects a directory here, so agents are
        listed one file at a time — and a new agent is then one edit away from
        shipping through npx and not through the plugin."""
        declared = {Path(p).name
                    for p in _read_json(PLUGIN_DIR / "plugin.json")["agents"]}
        on_disk = {p.name for p in (REPO_ROOT / "templates" / "agents").glob("*.md")}

        assert declared == on_disk, "plugin.json and templates/agents disagree"

    def test_hooks_json_runs_files_that_are_there(self):
        hooks = _read_json(REPO_ROOT / "hooks" / "hooks.json")["hooks"]

        assert set(hooks) == {"PreToolUse", "SubagentStop", "SubagentStart", "SessionStart"}
        for groups in hooks.values():
            for group in groups:
                for hook in group["hooks"]:
                    command = hook["command"]
                    found = re.search(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"]+)", command)
                    assert found, f"hook command without a plugin root: {command}"
                    assert (REPO_ROOT / found.group(1)).exists(), \
                        f"hooks.json runs {found.group(1)}, which is not there"

    def test_the_package_ships_what_the_plugin_needs(self):
        """A plugin installed from npm is the published package: a directory
        left out of `files` simply is not there."""
        shipped = _read_json(REPO_ROOT / "package.json")["files"]

        for needed in (".claude-plugin/", "hooks/", "templates/"):
            assert needed in shipped, f"package.json does not ship {needed}"


# ============================================================================
# Agents preload skills we ship
# ============================================================================
# An agent names skills in its frontmatter and Claude Code preloads their text
# when the agent starts. A name that matches no skill is skipped with a line in
# the debug log and nowhere else, so a typo or a renamed skill leaves the agent
# running without its procedure and nobody notices. Measured on Claude Code
# 2.1.274: the bare name resolves in an npx install and inside the plugin
# alike; the plugin-qualified one (claude-protocol:x) only inside the plugin.


def _frontmatter_list(path, key):
    """A list field of a Markdown file's frontmatter, in either YAML form."""
    lines = read_verbatim(path).splitlines()
    end = lines.index("---", 1)
    values, in_list = [], False
    for line in lines[1:end]:
        if line.startswith(f"{key}:"):
            inline = line[len(key) + 1:].strip().strip("[]")
            values += [v.strip() for v in inline.split(",") if v.strip()]
            in_list = not inline
        elif in_list and line.lstrip().startswith("- "):
            values.append(line.lstrip()[2:].strip())
        else:
            in_list = False
    return values


def _shipped_skill_names():
    """What each skill under templates/skills calls itself."""
    return {
        name
        for skill in (TEMPLATES_DIR / "skills").glob("*/SKILL.md")
        for name in _frontmatter_list(skill, "name")
    }


SHIPPED_AGENTS = sorted((TEMPLATES_DIR / "agents").glob("*.md"))
REVIEWER = TEMPLATES_DIR / "agents" / "code-reviewer.md"


class TestAgentsPreloadShippedSkills:
    def test_every_skill_is_called_by_its_directory_name(self):
        """Claude Code finds a skill by its name, the installer and the
        plugin by its directory; the two have to agree."""
        for skill in (TEMPLATES_DIR / "skills").glob("*/SKILL.md"):
            assert _frontmatter_list(skill, "name") == [skill.parent.name]

    @pytest.mark.parametrize("agent", SHIPPED_AGENTS, ids=lambda p: p.name)
    def test_every_preloaded_skill_is_one_we_ship(self, agent):
        for name in _frontmatter_list(agent, "skills"):
            assert ":" not in name, (
                f"{agent.name} names {name}: a plugin-qualified name is "
                "skipped in an npx install")
            assert name in _shipped_skill_names(), \
                f"{agent.name} preloads {name}, which templates/skills does not ship"

    def test_the_reviewer_follows_the_review_skill(self):
        assert _frontmatter_list(REVIEWER, "skills") == ["bead-review"]

    def test_the_reviewer_cannot_edit_files(self):
        tools = set(_frontmatter_list(REVIEWER, "tools"))
        assert tools, "no tool list means every tool, editing included"
        assert not tools & {"Write", "Edit", "NotebookEdit"}

    def test_the_reviewer_leaves_the_model_to_the_user(self):
        """A model in the agent file outranks CLAUDE_CODE_SUBAGENT_MODEL and
        the session's own model; the review is only as good as that model."""
        assert not _frontmatter_list(REVIEWER, "model")


# ============================================================================
# Review and merge work with either tracker
# ============================================================================
# One code-reviewer and one bead-review skill serve beads and YouTrack: the
# plugin ships templates/skills as one folder, so a second copy of the skill
# would reach every project. The tracker's commands sit in one section of the
# skill; the reviewer may call the YouTrack MCP tools it names. An entry in an
# agent's tools that resolves to nothing is dropped, and only a list where
# nothing resolves stops the agent, so a project without YouTrack keeps the
# reviewer working on its built-in tools.

SKILL_DIR = TEMPLATES_DIR / "skills" / "bead-review"
MERGER = TEMPLATES_DIR / "agents" / "merge-supervisor.md"
YOUTRACK_REVIEW_TOOLS = {"mcp__youtrack__get_issue",
                         "mcp__youtrack__add_issue_comment",
                         "mcp__youtrack__update_issue"}
BD_COMMAND = re.compile(r"\bbd (show|comments|update|create|close)\b")


def _section(text, heading):
    """The body of a Markdown section, up to the next heading of its level."""
    level = heading.split(" ")[0]
    start = text.index(heading + "\n")
    rest = text[start + len(heading) + 1:]
    end = re.search(rf"^{level} ", rest, re.M)
    return rest[:end.start()] if end else rest


class TestReviewWorksWithEitherTracker:
    def test_the_reviewer_may_call_youtrack(self):
        tools = set(_frontmatter_list(REVIEWER, "tools"))
        assert YOUTRACK_REVIEW_TOOLS <= tools

    def test_the_reviewer_still_starts_without_youtrack(self):
        """Without a youtrack server the MCP entries resolve to nothing; the
        built-in tools have to be there for the list to resolve at all."""
        tools = set(_frontmatter_list(REVIEWER, "tools"))
        assert {"Read", "Grep", "Glob", "Bash"} <= tools

    def test_tracker_commands_live_in_one_section(self):
        text = bootstrap._lf(read_verbatim(SKILL_DIR / "SKILL.md"))
        section = _section(text, "## Tracker commands")
        for name in ("bd show", "bd comments add",
                     "get_issue", "add_issue_comment", "update_issue"):
            assert name in section, f"the tracker section does not name {name}"
        outside = text.replace(section, "")
        assert not BD_COMMAND.search(outside), BD_COMMAND.search(outside).group()
        assert not BD_COMMAND.search(read_verbatim(SKILL_DIR / "handoff.md"))

    @pytest.mark.parametrize("path", [SKILL_DIR / "SKILL.md", MERGER],
                             ids=lambda p: p.name)
    def test_marker_warning_names_both_markers(self, path):
        """validate-completion.cjs reads BEAD <id> COMPLETE and TASK <id>
        COMPLETE alike; a warning naming one leaves the other unguarded."""
        text = bootstrap._lf(read_verbatim(path))
        warning = next(p for p in text.split("\n\n") if "COMPLETE" in p)
        assert "BEAD" in warning and "TASK" in warning, warning

    def test_merge_supervisor_reads_either_tracker(self):
        text = read_verbatim(MERGER)
        assert "bd show" in text and "get_issue" in text

    @pytest.mark.parametrize("lang", ["rules", "rules-ru"])
    def test_pre_code_workflow_names_no_tracker(self, lang):
        text = read_verbatim(TEMPLATES_DIR / lang / "pre-code-workflow.md")
        assert "beads-workflow.md" not in text
        assert not BD_COMMAND.search(text)


# ============================================================================
# --project-only: the half a plugin cannot carry
# ============================================================================
# Installed as a plugin, Claude Code loads the hooks, agents and skill itself.
# Hooks merge from every source, so a copy left in the project does not sit
# quietly beside the plugin — every hook fires twice.


class TestProjectOnlyInstall:
    def _install(self, tmp_path, monkeypatch, **kwargs):
        monkeypatch.setattr(bootstrap, "install_beads", lambda pd, *a, **kw: True)
        monkeypatch.setattr(bootstrap, "run_bd_doctor", lambda pd: None)
        return bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=False, **kwargs,
        )

    def test_it_installs_only_what_the_plugin_cannot_carry(self, tmp_path, monkeypatch):
        assert self._install(tmp_path, monkeypatch, project_only=True) == 0

        claude = tmp_path / ".claude"
        assert (claude / "rules" / "beads-workflow.md").exists()
        assert (tmp_path / "CLAUDE.md").exists()
        for carried_by_the_plugin in ("hooks", "agents", "skills", "settings.json"):
            assert not (claude / carried_by_the_plugin).exists(), \
                f"{carried_by_the_plugin} is the plugin's job now"

    def test_a_plain_install_still_brings_everything(self, tmp_path, monkeypatch):
        assert self._install(tmp_path, monkeypatch) == 0

        claude = tmp_path / ".claude"
        for rel in ("hooks", "agents", "skills", "settings.json", "rules"):
            assert (claude / rel).exists(), f"a plain install lost {rel}"

    def test_it_takes_over_from_an_earlier_npx_install(self, tmp_path, monkeypatch, capsys):
        assert self._install(tmp_path, monkeypatch) == 0
        assert list((tmp_path / ".claude" / "hooks").glob("*.cjs"))
        capsys.readouterr()

        assert self._install(tmp_path, monkeypatch, project_only=True) == 0

        claude = tmp_path / ".claude"
        assert not list((claude / "hooks").glob("*.cjs")), "hooks would fire twice"
        assert not list((claude / "agents").glob("*.md"))
        assert (claude / "rules" / "beads-workflow.md").exists(), "rules are ours to keep"
        assert "Handed over to the plugin" in capsys.readouterr().out

    def test_taking_over_unwires_the_hooks_from_settings(self, tmp_path, monkeypatch):
        self._install(tmp_path, monkeypatch)
        settings_path = tmp_path / ".claude" / "settings.json"
        before = json.loads(settings_path.read_text(encoding="utf-8"))
        assert _hook_commands(before), "the fixture has no hooks to unwire"

        self._install(tmp_path, monkeypatch, project_only=True)

        after = json.loads(settings_path.read_text(encoding="utf-8"))
        assert _hook_commands(after) == []

    def test_it_leaves_alone_a_file_it_did_not_install(self, tmp_path, monkeypatch):
        """The manifest is the gate: a file with one of our names that we never
        wrote belongs to whoever put it there."""
        hooks = tmp_path / ".claude" / "hooks"
        hooks.mkdir(parents=True)
        theirs = hooks / "bash-guard.cjs"
        theirs.write_text("// not ours\n", encoding="utf-8")

        assert self._install(tmp_path, monkeypatch, project_only=True) == 0

        assert theirs.read_text(encoding="utf-8") == "// not ours\n"


def _hook_commands(settings: dict) -> list:
    return [hook["command"]
            for entries in (settings.get("hooks") or {}).values()
            for entry in entries
            for hook in entry.get("hooks", [])]


class TestPluginProvidedPaths:
    def test_it_is_derived_from_what_we_ship(self):
        """Listed by hand, a new hook could be provided by the plugin and left
        behind in projects at the same time."""
        rels = set(bootstrap.plugin_provided_relpaths())

        for hook in (bootstrap.TEMPLATES_DIR / "hooks").glob("*.cjs"):
            assert f".claude/hooks/{hook.name}" in rels
        for agent in (bootstrap.TEMPLATES_DIR / "agents").glob("*.md"):
            assert f".claude/agents/{agent.name}" in rels
        assert ".claude/skills/project-discovery/SKILL.md" in rels

    def test_it_claims_nothing_that_lives_in_the_project(self):
        rels = bootstrap.plugin_provided_relpaths()

        assert not [r for r in rels if r.startswith(".claude/rules/")]
        assert "CLAUDE.md" not in rels

    def test_the_paths_are_the_ones_cleanup_can_find(self):
        """_cleanup_file resolves against the project root and translates to
        the manifest key itself. Handing it a manifest key instead removed
        nothing and dropped the manifest entry on the way out."""
        for rel in bootstrap.plugin_provided_relpaths():
            assert rel.startswith(".claude/"), rel
            assert (bootstrap.SCRIPT_DIR / "templates"
                    / rel[len(".claude/"):]).exists() or "skills/" in rel


# ============================================================================
# Every skill we ship, not only project-discovery
# ============================================================================
# The plugin loads every directory under templates/skills. The installer named
# one of them, so a second skill would have reached plugin users and never an
# npx install, and --project-only would have left its copy in the project. The
# tests add a skill of their own to a copy of the templates instead of
# shipping one.

OTHER_SKILL = {
    "skills/other-skill/SKILL.md": "---\nname: other-skill\n---\nA second skill\n",
    "skills/other-skill/reference/notes.md": "a file one level down\n",
}


@pytest.fixture
def two_skills(tmp_path, monkeypatch):
    """Templates carrying a second skill, and an empty project to install into.

    A loose file sits beside the skill directories too: the plugin loads
    directories, so that file is not a skill and must not be installed as one.
    """
    templates = tmp_path / "templates"
    shutil.copytree(TEMPLATES_DIR, templates)
    for rel_key, text in OTHER_SKILL.items():
        dest = templates / rel_key
        dest.parent.mkdir(parents=True, exist_ok=True)
        write_verbatim(dest, text)
    write_verbatim(templates / "skills" / "README.md", "not a skill\n")
    monkeypatch.setattr(bootstrap, "TEMPLATES_DIR", templates)
    # A plugin installed on this machine must not turn a plain run into
    # --project-only.
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    project = tmp_path / "project"
    project.mkdir()
    return project


class TestEverySkillIsInstalled:
    def test_a_plain_run_installs_every_skill(self, two_skills, monkeypatch):
        assert _run_bootstrap(two_skills, monkeypatch) == 0

        claude = two_skills / ".claude"
        files = load_manifest(two_skills)["files"]
        for rel_key, text in OTHER_SKILL.items():
            assert (claude / rel_key).exists(), f"{rel_key} was not installed"
            assert read_verbatim(claude / rel_key) == text
            assert rel_key in files, f"{rel_key} is missing from the manifest"
        assert (claude / SKILL_KEY).exists(), "project-discovery went missing"

    def test_a_file_beside_the_skills_is_not_a_skill(self, two_skills, monkeypatch):
        assert _run_bootstrap(two_skills, monkeypatch) == 0

        assert not (two_skills / ".claude" / "skills" / "README.md").exists()

    def test_an_edit_in_another_skill_is_a_question(self, two_skills, monkeypatch):
        rel_key = "skills/other-skill/SKILL.md"
        dest = two_skills / ".claude" / rel_key
        dest.parent.mkdir(parents=True)
        write_verbatim(dest, MINE)
        write_verbatim(dest.parent / "our-notes.md", "notes I keep here\n")
        manifest = {"files": {rel_key: "sha256:something-else"}}
        asked = []
        monkeypatch.setattr("builtins.input", lambda _: asked.append(1) or "k")

        skipped = _copy_rules(two_skills, manifest,
                              prompt=bootstrap.ConflictPrompt(interactive=True))

        assert asked, ("the edited SKILL.md of the second skill never reached "
                       "the question")
        assert rel_key in skipped
        assert read_verbatim(dest) == MINE
        assert read_verbatim(dest.parent / "our-notes.md") == "notes I keep here\n", \
            "a file we never shipped was touched"

    def test_hidden_files_and_bytecode_are_not_skill_files(self, two_skills,
                                                           monkeypatch):
        """A .DS_Store is binary, and reading it as text took the whole run
        down with a UnicodeDecodeError. Nobody writes these for a skill."""
        junk = ["skills/other-skill/.DS_Store",
                "skills/other-skill/__pycache__/helper.cpython-314.pyc",
                "skills/other-skill/.cache/notes.md",
                "skills/.hidden-skill/SKILL.md"]
        for rel_key in junk:
            path = bootstrap.TEMPLATES_DIR / rel_key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"\x00\x00\x00\x01Bud1\xff\xfe\x80")

        assert _run_bootstrap(two_skills, monkeypatch) == 0

        rels = bootstrap.plugin_provided_relpaths()
        for rel_key in junk:
            assert not (two_skills / ".claude" / rel_key).exists(), \
                f"{rel_key} was installed"
            assert f".claude/{rel_key}" not in rels, f"{rel_key} is handed over"
        assert (two_skills / ".claude" / "skills" / "other-skill" / "SKILL.md").exists(), \
            "the second skill itself was not installed"


class TestEverySkillIsHandedOver:
    def test_the_plugin_provides_every_skill(self, two_skills):
        rels = bootstrap.plugin_provided_relpaths()

        for rel_key in [*OTHER_SKILL, SKILL_KEY]:
            assert f".claude/{rel_key}" in rels, f"{rel_key} is not handed over"
        assert ".claude/skills/README.md" not in rels

    def test_project_only_takes_every_skill_away(self, two_skills, monkeypatch):
        """The second skill is recorded by hand, as an earlier install that
        carried it would have left it, so this fails on the cleanup alone."""
        assert _run_bootstrap(two_skills, monkeypatch) == 0
        manifest = load_manifest(two_skills)
        for rel_key, text in OTHER_SKILL.items():
            dest = two_skills / ".claude" / rel_key
            dest.parent.mkdir(parents=True, exist_ok=True)
            write_verbatim(dest, text)
            manifest["files"][rel_key] = file_sha256(dest)
        save_manifest(two_skills, manifest)

        assert _run_bootstrap(two_skills, monkeypatch, project_only=True) == 0

        claude = two_skills / ".claude"
        files = load_manifest(two_skills)["files"]
        for rel_key in [*OTHER_SKILL, SKILL_KEY]:
            assert not (claude / rel_key).exists(), f"{rel_key} was left behind"
            assert rel_key not in files


# ============================================================================
# CLAUDE.md ships in both languages
# ============================================================================
# The rules already did; CLAUDE.md did not. A project installed with --lang ru
# got Russian rules sitting next to English orchestrator instructions.

CLAUDE_EN = TEMPLATES_DIR / "CLAUDE.md"
CLAUDE_RU = TEMPLATES_DIR / "CLAUDE-ru.md"


class TestClaudeMdTemplates:
    def test_both_templates_ship(self):
        assert CLAUDE_EN.exists()
        assert CLAUDE_RU.exists()

    def test_the_english_one_is_in_english(self):
        assert not _cyrillic(CLAUDE_EN.read_text(encoding="utf-8"))

    def test_the_russian_one_is_translated(self):
        assert _cyrillic(CLAUDE_RU.read_text(encoding="utf-8"))

    @pytest.mark.parametrize("path", [CLAUDE_EN, CLAUDE_RU], ids=["en", "ru"])
    def test_both_keep_the_managed_block_markers(self, path):
        """Without the markers an upgrade cannot tell our block from the text
        around it, and hands the whole template over instead of refreshing."""
        assert bootstrap.marked_span(path.read_text(encoding="utf-8")) is not None

    @pytest.mark.parametrize("path", [CLAUDE_EN, CLAUDE_RU], ids=["en", "ru"])
    def test_both_keep_the_project_placeholder(self, path):
        assert "[Project]" in path.read_text(encoding="utf-8")


class TestClaudeMdFollowsTheLanguage:
    def _install(self, tmp_path, monkeypatch, lang):
        monkeypatch.setattr(bootstrap, "install_beads", lambda pd, *a, **kw: True)
        monkeypatch.setattr(bootstrap, "run_bd_doctor", lambda pd: None)
        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang=lang, force=False, upgrade=False, dry_run=False,
        )
        return (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")

    def test_ru_installs_the_russian_one(self, tmp_path, monkeypatch):
        assert _cyrillic(self._install(tmp_path, monkeypatch, "ru"))

    def test_en_installs_the_english_one(self, tmp_path, monkeypatch):
        assert not _cyrillic(self._install(tmp_path, monkeypatch, "en"))

    def test_the_project_name_still_lands_in_it(self, tmp_path, monkeypatch):
        text = self._install(tmp_path, monkeypatch, "ru")

        assert "Demo" in text
        assert "[Project]" not in text

    def test_the_language_is_remembered_for_the_next_upgrade(self, tmp_path, monkeypatch):
        """--lang is optional on an upgrade, and the manifest is what keeps a
        project from silently switching back to English."""
        self._install(tmp_path, monkeypatch, "ru")

        manifest = json.loads(
            (tmp_path / ".claude" / ".manifest.json").read_text(encoding="utf-8"))

        assert manifest["lang"] == "ru"



# ============================================================================
# Is the plugin already supplying the hooks here?
# ============================================================================
# npx and the plugin wire the same three hooks, and Claude Code merges hooks
# from every source, so a project carrying both runs each one twice. When the
# plugin is the active source, an npx install stops before the hooks.


def _write_registry(config_dir, contents):
    plugins = config_dir / "plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    path = plugins / "installed_plugins.json"
    path.write_text(contents if isinstance(contents, str) else json.dumps(contents),
                    encoding="utf-8")
    return path


def _registry_with(*entries):
    return {"version": 2, "plugins": {"claude-protocol@claude-protocol": list(entries)}}


class TestPluginActiveFor:
    @pytest.fixture(autouse=True)
    def _config_dir(self, tmp_path, monkeypatch):
        self.config = tmp_path / "config"
        self.config.mkdir()
        self.project = tmp_path / "project"
        self.project.mkdir()
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(self.config))

    def test_a_user_scope_install_covers_every_project(self):
        _write_registry(self.config, _registry_with({"scope": "user"}))

        assert plugin_active_for(self.project) is True

    def test_a_project_scope_install_covers_the_project_it_names(self):
        _write_registry(self.config, _registry_with(
            {"scope": "project", "projectPath": str(self.project)}))

        assert plugin_active_for(self.project) is True

    def test_a_project_scope_install_covers_no_other_project(self, tmp_path):
        other = tmp_path / "other"
        other.mkdir()
        _write_registry(self.config, _registry_with(
            {"scope": "project", "projectPath": str(other)}))

        assert plugin_active_for(self.project) is False

    def test_a_trailing_separator_is_the_same_directory(self):
        _write_registry(self.config, _registry_with(
            {"scope": "project", "projectPath": str(self.project) + os.sep}))

        assert plugin_active_for(self.project) is True

    def test_other_plugins_are_not_this_one(self):
        _write_registry(self.config, {"version": 2, "plugins": {
            "feature-dev@somewhere": [{"scope": "user"}]}})

        assert plugin_active_for(self.project) is False

    def test_a_name_that_merely_starts_the_same_is_not_this_one(self):
        _write_registry(self.config, {"version": 2, "plugins": {
            "claude-protocol-extras@x": [{"scope": "user"}]}})

        assert plugin_active_for(self.project) is False

    def test_no_registry_at_all(self):
        assert plugin_active_for(self.project) is False

    def test_a_registry_that_is_not_json(self):
        _write_registry(self.config, "not json {{{")

        assert plugin_active_for(self.project) is False

    @pytest.mark.parametrize("registry", [
        {"version": 9},
        {"plugins": "nope"},
        {"version": 2, "plugins": {"claude-protocol@x": "nope"}},
        {"version": 2, "plugins": {"claude-protocol@x": [None, 7]}},
        _registry_with(),
    ])
    def test_a_shape_we_do_not_recognise(self, registry):
        """Fail open, every time. An installer that strips someone's hooks
        because a file it half-understands changed shape is worse than one that
        installs a hook they did not need."""
        _write_registry(self.config, registry)

        assert plugin_active_for(self.project) is False


class TestPluginSwitchedOff:
    """Installed is not enabled. Standing down for a plugin that never runs
    leaves the project with no hooks at all, so an explicit false outranks the
    registry — while a missing entry stays a missing entry, because a
    project-scope install writes none."""

    @pytest.fixture(autouse=True)
    def _config_dir(self, tmp_path, monkeypatch):
        self.config = tmp_path / "config"
        self.config.mkdir()
        self.project = tmp_path / "project"
        (self.project / ".claude").mkdir(parents=True)
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(self.config))
        _write_registry(self.config, _registry_with({"scope": "user"}))

    def _settings(self, where, contents):
        path = (self.config / "settings.json" if where == "user"
                else self.project / ".claude" / where)
        path.write_text(contents if isinstance(contents, str) else json.dumps(contents),
                        encoding="utf-8")

    OFF = {"enabledPlugins": {"claude-protocol@claude-protocol": False}}
    ON = {"enabledPlugins": {"claude-protocol@claude-protocol": True}}

    @pytest.mark.parametrize("where", ["user", "settings.json", "settings.local.json"])
    def test_switched_off_anywhere_means_not_active(self, where):
        self._settings(where, self.OFF)

        assert plugin_active_for(self.project) is False

    def test_switched_on_means_active(self):
        self._settings("user", self.ON)

        assert plugin_active_for(self.project) is True

    def test_settings_saying_nothing_leave_the_registry_to_decide(self):
        self._settings("user", {"permissions": {}})

        assert plugin_active_for(self.project) is True

    def test_settings_we_cannot_read_say_nothing(self):
        self._settings("user", "not json {{{")

        assert plugin_active_for(self.project) is True


class TestFullInstallUnderAnActivePlugin:
    """The half that makes the doubled state impossible to create through npx."""

    @pytest.fixture(autouse=True)
    def _no_beads_needed(self, monkeypatch):
        monkeypatch.setattr(bootstrap, "install_beads", lambda *a, **k: True)
        self.copied = []
        for name in ("copy_hooks", "copy_agents"):
            monkeypatch.setattr(bootstrap, name,
                                lambda *a, _n=name, **k: self.copied.append(_n))

    def _run(self, project_dir):
        return bootstrap.bootstrap_project(
            project_dir, "proj", with_rules=False, lang="en", force=False,
            upgrade=False, dry_run=True,
        )

    def test_a_full_install_leaves_the_hooks_to_the_plugin(self, tmp_path, monkeypatch, capsys):
        config = tmp_path / "config"
        project = tmp_path / "project"
        project.mkdir()
        _write_registry(config, _registry_with(
            {"scope": "project", "projectPath": str(project)}))
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(config))

        assert self._run(project) == 0
        assert self.copied == []
        assert "plugin" in capsys.readouterr().out.lower()

    def test_a_full_install_without_the_plugin_is_unchanged(self, tmp_path, monkeypatch):
        config = tmp_path / "config"
        config.mkdir()
        project = tmp_path / "project"
        project.mkdir()
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(config))

        assert self._run(project) == 0
        assert sorted(self.copied) == ["copy_agents", "copy_hooks"]


class TestPathsSpelledDifferently:
    """Two ways a recorded path can name the right directory in the wrong
    words, and one way it can name nothing at all."""

    @pytest.fixture(autouse=True)
    def _config_dir(self, tmp_path, monkeypatch):
        self.config = tmp_path / "config"
        self.config.mkdir()
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(self.config))

    def test_a_relative_path_matches_nothing(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        project = tmp_path / "somewhere"
        project.mkdir()
        _write_registry(self.config, _registry_with(
            {"scope": "project", "projectPath": "./somewhere"}))

        assert plugin_active_for(project) is False

    def test_a_symlink_is_the_directory_it_points_at(self, tmp_path):
        real = tmp_path / "real"
        real.mkdir()
        link = tmp_path / "as-seen"
        try:
            link.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError):
            pytest.skip("no privilege to create a symlink here")
        _write_registry(self.config, _registry_with(
            {"scope": "project", "projectPath": str(real)}))

        assert plugin_active_for(link) is True


class TestBothSidesReadTheRegistryTheSameWay:
    """The rule lives twice — plugin_active_for here, pluginActiveHere in
    templates/hooks/hook-utils.cjs — because one runs in the installer and the
    other inside a hook. Two copies of a rule in two languages drift silently,
    the way BD_MIN_VERSION would without the test that pins it, so both are
    asked the same questions and have to give the same answers."""

    @pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
    def test_node_and_python_agree(self, tmp_path, monkeypatch):
        utils = Path(__file__).parent.parent / "templates" / "hooks" / "hook-utils.cjs"
        project = tmp_path / "project"
        project.mkdir()
        other = tmp_path / "other"
        other.mkdir()

        cases = [
            ("user-scope", _registry_with({"scope": "user"}), True),
            ("this-project", _registry_with(
                {"scope": "project", "projectPath": str(project)}), True),
            ("another-project", _registry_with(
                {"scope": "project", "projectPath": str(other)}), False),
            ("relative-path", _registry_with(
                {"scope": "project", "projectPath": "./project"}), False),
            ("someone-else", {"version": 2, "plugins": {
                "other@x": [{"scope": "user"}]}}, False),
            ("broken-json", "not json {{{", False),
            ("unknown-shape", {"plugins": "nope"}, False),
        ]

        script = ("const u=require(process.argv[1]);"
                  "process.stdout.write(String(u.pluginActiveHere(process.argv[2])));")
        for name, registry, expected in cases:
            config = tmp_path / f"config-{name}"
            _write_registry(config, registry)
            monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(config))

            node_says = subprocess.run(
                ["node", "-e", script, str(utils), str(project)],
                capture_output=True, text=True, check=True,
                env={**os.environ, "CLAUDE_CONFIG_DIR": str(config),
                     "CLAUDE_PLUGIN_ROOT": ""},
            ).stdout

            assert plugin_active_for(project) is expected, f"python, {name}"
            assert node_says == str(expected).lower(), f"node, {name}"


# ============================================================================
# Project memory moves into <project>/.memory
# ============================================================================
# Claude Code keeps a project's memory in ~/.claude/projects/<key>/memory: on
# one machine only, tied to the path, invisible to agents. bootstrap points
# autoMemoryDirectory at <project>/.memory, copies the old memory over without
# overwriting anything, and puts the index into the managed CLAUDE.md block.

_REAL_REPO_VISIBILITY = bootstrap.repo_visibility


class TestClaudeProjectKey:
    """Checked against real folders in ~/.claude/projects: every character
    that is not an ASCII letter or digit becomes a dash, one each."""

    @pytest.mark.parametrize("path, key", [
        (r"M:\repos\_claude_tools\The-Claude-Protocol",
         "M--repos--claude-tools-The-Claude-Protocol"),
        (r"M:\repos\servers\gpu3060@10.20.0.187",
         "M--repos-servers-gpu3060-10-20-0-187"),
        (r"M:\repos\servers\openclaw.jabc.loc",
         "M--repos-servers-openclaw-jabc-loc"),
        ("C:\\Users\\\u041c\u0448\u043b\u0448\u0442\u043f01\\proj",
         "C--Users-------01-proj"),
        ("/home/me/my.proj", "-home-me-my-proj"),
    ], ids=["latin", "at-and-dots", "dots", "cyrillic", "posix"])
    def test_key(self, path, key):
        assert bootstrap.claude_project_key(path) == key


def _old_memory(project, files):
    """The memory Claude Code kept for project before .memory existed."""
    old = (Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects"
           / bootstrap.claude_project_key(project) / "memory")
    old.mkdir(parents=True)
    for name, text in files.items():
        write_verbatim(old / name, text)
    return old


def _local_settings(project):
    path = project / ".claude" / "settings.local.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


class TestWorktreeRulesExcluded:
    """A session that reads a file in .worktrees/<task> loads that copy's
    CLAUDE.md and rules a second time. claudeMdExcludes stops it, from
    settings.local.json: a committed setting travels into every worktree, and a
    session started inside one then loads no rules at all (measured)."""

    def test_the_pattern_goes_into_the_local_settings(self, tmp_path):
        bootstrap.exclude_worktree_rules(tmp_path, dry_run=False)

        assert _local_settings(tmp_path)["claudeMdExcludes"] == ["**/.worktrees/**"]

    def test_not_into_the_committed_settings(self):
        template = json.loads(read_verbatim(TEMPLATES_DIR / "settings.json"))
        assert "claudeMdExcludes" not in template

    def test_your_own_patterns_and_settings_stay(self, tmp_path):
        write_verbatim(tmp_path / ".claude" / "settings.local.json",
                       json.dumps({"claudeMdExcludes": ["**/vendor/**"],
                                   "autoMemoryDirectory": "x"}))

        bootstrap.exclude_worktree_rules(tmp_path, dry_run=False)

        data = _local_settings(tmp_path)
        assert data["claudeMdExcludes"] == ["**/vendor/**", "**/.worktrees/**"]
        assert data["autoMemoryDirectory"] == "x"

    def test_a_second_run_adds_nothing(self, tmp_path):
        bootstrap.exclude_worktree_rules(tmp_path, dry_run=False)
        bootstrap.exclude_worktree_rules(tmp_path, dry_run=False)

        assert _local_settings(tmp_path)["claudeMdExcludes"] == ["**/.worktrees/**"]

    def test_dry_run_writes_nothing(self, tmp_path):
        bootstrap.exclude_worktree_rules(tmp_path, dry_run=True)

        assert not (tmp_path / ".claude" / "settings.local.json").exists()

    def test_an_unreadable_file_is_not_touched(self, tmp_path, capsys):
        path = tmp_path / ".claude" / "settings.local.json"
        write_verbatim(path, "{ not json")

        bootstrap.exclude_worktree_rules(tmp_path, dry_run=False)

        assert read_verbatim(path) == "{ not json"
        assert "by hand" in capsys.readouterr().out

    def test_the_install_sets_it(self, tmp_path, monkeypatch):
        monkeypatch.setattr(bootstrap, "install_beads", lambda pd, *a, **kw: True)
        monkeypatch.setattr(bootstrap, "run_bd_doctor", lambda pd: None)
        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=True,
            lang="en", force=False, upgrade=False, dry_run=False,
        )

        assert "**/.worktrees/**" in _local_settings(tmp_path)["claudeMdExcludes"]


class TestProjectMemorySetting:
    def test_points_auto_memory_at_the_project(self, tmp_path):
        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        value = _local_settings(tmp_path)["autoMemoryDirectory"]
        assert Path(value) == tmp_path / ".memory"

    def test_keeps_what_else_is_in_the_file(self, tmp_path):
        write_verbatim(tmp_path / ".claude" / "settings.local.json",
                       json.dumps({"permissions": {"allow": ["Bash(ls)"]}}))

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        data = _local_settings(tmp_path)
        assert data["permissions"] == {"allow": ["Bash(ls)"]}
        assert "autoMemoryDirectory" in data

    def test_a_folder_you_chose_is_left_alone(self, tmp_path, capsys):
        mine = str(tmp_path / "elsewhere")
        write_verbatim(tmp_path / ".claude" / "settings.local.json",
                       json.dumps({"autoMemoryDirectory": mine}))

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _local_settings(tmp_path)["autoMemoryDirectory"] == mine
        assert "left as is" in capsys.readouterr().out

    def test_an_unreadable_settings_file_is_not_touched(self, tmp_path, capsys):
        path = tmp_path / ".claude" / "settings.local.json"
        write_verbatim(path, "{ not json")

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(path) == "{ not json"
        assert "settings.local.json" in capsys.readouterr().out


class TestOldMemoryIsCopied:
    def test_files_are_copied_and_the_old_folder_stays(self, tmp_path):
        old = _old_memory(tmp_path, {"MEMORY.md": "- [a](a.md)\n",
                                     "a.md": "fact a\n"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(tmp_path / ".memory" / "a.md") == "fact a\n"
        assert read_verbatim(tmp_path / ".memory" / "MEMORY.md") == "- [a](a.md)\n"
        assert (old / "a.md").exists(), "the old memory must not be removed"

    def test_a_different_file_already_there_is_not_overwritten(self, tmp_path, capsys):
        _old_memory(tmp_path, {"a.md": "old a\n"})
        write_verbatim(tmp_path / ".memory" / "a.md", "a from git\n")

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(tmp_path / ".memory" / "a.md") == "a from git\n"
        beside = tmp_path / ".memory" / "a.from-old-memory.md"
        assert read_verbatim(beside) == "old a\n"
        assert "a.from-old-memory.md" in capsys.readouterr().out

    def test_the_same_file_makes_no_copy_beside_it(self, tmp_path):
        _old_memory(tmp_path, {"a.md": "same\n"})
        write_verbatim(tmp_path / ".memory" / "a.md", "same\n")

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert sorted(p.name for p in (tmp_path / ".memory").iterdir()) == ["a.md"]

    def test_memory_md_is_merged_line_by_line(self, tmp_path):
        _old_memory(tmp_path, {"MEMORY.md": "- [a](a.md)\n- [b](b.md)\n"})
        write_verbatim(tmp_path / ".memory" / "MEMORY.md",
                       "- [c](c.md)\n- [a](a.md)\n")

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(tmp_path / ".memory" / "MEMORY.md") == (
            "- [c](c.md)\n- [a](a.md)\n- [b](b.md)\n")

    def test_the_merge_keeps_the_line_endings_of_the_index(self, tmp_path):
        _old_memory(tmp_path, {"MEMORY.md": "- [b](b.md)\n"})
        write_verbatim(tmp_path / ".memory" / "MEMORY.md", "- [a](a.md)\r\n")

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(tmp_path / ".memory" / "MEMORY.md") == (
            "- [a](a.md)\r\n- [b](b.md)\r\n")

    def test_an_unreadable_old_file_does_not_stop_the_run(self, tmp_path, monkeypatch, capsys):
        _old_memory(tmp_path, {"a.md": "a\n"})

        def broken(*a, **kw):
            raise PermissionError(13, "Permission denied")
        monkeypatch.setattr(bootstrap, "migrate_old_memory", broken)

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert "could not copy the old memory" in capsys.readouterr().out
        assert "autoMemoryDirectory" in _local_settings(tmp_path)

    def test_no_old_memory_is_not_an_error(self, tmp_path):
        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert (tmp_path / ".memory").is_dir()


class TestRunningTwiceAddsNothing:
    def test_second_run_changes_nothing(self, tmp_path):
        _old_memory(tmp_path, {"MEMORY.md": "- [a](a.md)\n", "a.md": "old a\n"})
        write_verbatim(tmp_path / ".memory" / "a.md", "a from git\n")
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        before = _snapshot(tmp_path)

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _snapshot(tmp_path) == before

    def test_memory_that_moved_on_is_not_copied_over_again(self, tmp_path):
        """Once .memory is the memory, the old folder is history: copying it
        again would park a stale twin beside every file Claude has updated."""
        _old_memory(tmp_path, {"a.md": "v1\n"})
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        write_verbatim(tmp_path / ".memory" / "a.md", "v2\n")

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert sorted(p.name for p in (tmp_path / ".memory").iterdir()) == ["a.md"]


class TestMemoryInGitignore:
    def _ignored(self, project):
        path = project / ".gitignore"
        return path.exists() and "/.memory/" in path.read_text(encoding="utf-8")

    def test_public_repository_ignores_it(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(bootstrap, "repo_visibility", lambda pd: "PUBLIC")

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert self._ignored(tmp_path)
        assert "/.memory/" in capsys.readouterr().out

    def test_unknown_visibility_ignores_it(self, tmp_path, monkeypatch):
        monkeypatch.setattr(bootstrap, "repo_visibility", lambda pd: None)

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert self._ignored(tmp_path)

    def test_private_repository_commits_it(self, tmp_path, monkeypatch):
        monkeypatch.setattr(bootstrap, "repo_visibility", lambda pd: "PRIVATE")

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert not self._ignored(tmp_path)

    def test_an_entry_already_there_is_not_repeated_and_gh_is_not_asked(
            self, tmp_path, monkeypatch):
        write_verbatim(tmp_path / ".gitignore", "node_modules/\r\n.memory\r\n")
        monkeypatch.setattr(bootstrap, "repo_visibility", _explode)

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(tmp_path / ".gitignore") == "node_modules/\r\n.memory\r\n"

    def test_appending_keeps_the_line_endings(self, tmp_path):
        write_verbatim(tmp_path / ".gitignore", "node_modules/\r\n")

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        text = read_verbatim(tmp_path / ".gitignore")
        assert text.startswith("node_modules/\r\n")
        assert "/.memory/\r\n" in text
        assert "\n" not in text.replace("\r\n", "")


class TestRepoVisibility:
    """Asks gh about origin by name: with several remotes and no gh default,
    a bare `gh repo view` picks upstream, and a private upstream would let
    .memory be committed to a public origin."""

    def _with(self, monkeypatch, origin=(0, "https://github.com/me/proj.git\n"),
              result=(0, "PUBLIC\n"), error=None):
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: name)
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd)
            if cmd[:2] == ["git", "remote"]:
                assert cmd == ["git", "remote", "get-url", "origin"]
                if isinstance(origin, Exception):
                    raise origin
                return SimpleNamespace(returncode=origin[0], stdout=origin[1], stderr="")
            assert cmd[:3] == ["gh", "repo", "view"]
            if error:
                raise error
            return SimpleNamespace(returncode=result[0], stdout=result[1], stderr="")
        monkeypatch.setattr(bootstrap.subprocess, "run", fake_run)
        return calls

    def test_public(self, tmp_path, monkeypatch):
        self._with(monkeypatch)
        assert _REAL_REPO_VISIBILITY(tmp_path) == "PUBLIC"

    @pytest.mark.parametrize("url, repo", [
        ("https://github.com/me/proj.git", "github.com/me/proj"),
        ("https://github.com/me/proj", "github.com/me/proj"),
        ("https://token@github.com/me/proj.git", "github.com/me/proj"),
        ("git@github.com:me/proj.git", "github.com/me/proj"),
        ("ssh://git@github.com/me/proj.git", "github.com/me/proj"),
        ("ssh://git@ghe.corp:2222/team/proj", "ghe.corp/team/proj"),
    ], ids=["https", "https-bare", "https-token", "scp", "ssh", "ssh-port"])
    def test_asks_about_origin_by_name(self, tmp_path, monkeypatch, url, repo):
        calls = self._with(monkeypatch, origin=(0, url + "\n"))

        _REAL_REPO_VISIBILITY(tmp_path)

        gh = [c for c in calls if c[0] == "gh"]
        assert gh and gh[0][3] == repo

    def test_no_origin_is_unknown_and_gh_is_not_asked(self, tmp_path, monkeypatch):
        calls = self._with(monkeypatch, origin=(2, ""))
        assert _REAL_REPO_VISIBILITY(tmp_path) is None
        assert not [c for c in calls if c[0] == "gh"]

    def test_an_origin_that_is_not_a_repo_url_is_unknown(self, tmp_path, monkeypatch):
        calls = self._with(monkeypatch, origin=(0, "../local/clone\n"))
        assert _REAL_REPO_VISIBILITY(tmp_path) is None
        assert not [c for c in calls if c[0] == "gh"]

    @pytest.mark.parametrize("url", [
        "https://github.com/me/a&b",
        "git@github.com:me/a|b.git",
    ], ids=["ampersand", "pipe"])
    def test_shell_characters_in_origin_are_unknown(self, tmp_path, monkeypatch, url):
        # On Windows gh runs through cmd, which would read these unquoted.
        calls = self._with(monkeypatch, origin=(0, url + "\n"))
        assert _REAL_REPO_VISIBILITY(tmp_path) is None
        assert not [c for c in calls if c[0] == "gh"]

    def test_git_fails_to_start(self, tmp_path, monkeypatch):
        self._with(monkeypatch, origin=OSError("no git"))
        assert _REAL_REPO_VISIBILITY(tmp_path) is None

    def test_gh_fails(self, tmp_path, monkeypatch):
        self._with(monkeypatch, result=(1, ""))
        assert _REAL_REPO_VISIBILITY(tmp_path) is None

    def test_gh_hangs(self, tmp_path, monkeypatch):
        self._with(monkeypatch, error=subprocess.TimeoutExpired("gh", 15))
        assert _REAL_REPO_VISIBILITY(tmp_path) is None

    def test_no_gh(self, tmp_path, monkeypatch):
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: None)
        monkeypatch.setattr(bootstrap.subprocess, "run", _explode)
        assert _REAL_REPO_VISIBILITY(tmp_path) is None


class TestProjectMemoryDryRun:
    def test_writes_nothing_and_says_what_it_would_do(self, tmp_path, capsys):
        old = _old_memory(tmp_path, {"MEMORY.md": "- [a](a.md)\n", "a.md": "a\n"})
        config = Path(os.environ["CLAUDE_CONFIG_DIR"])
        project_before, config_before = _snapshot(tmp_path), _snapshot(config)

        bootstrap.setup_project_memory(tmp_path, dry_run=True)

        assert _snapshot(tmp_path) == project_before
        assert not (tmp_path / ".memory").exists()
        assert _snapshot(config) == config_before
        out = capsys.readouterr().out
        assert "[DRY-RUN]" in out and "autoMemoryDirectory" in out
        assert old.exists()


class TestProjectMemoryInAFullRun:
    @pytest.mark.parametrize("path", [CLAUDE_EN, CLAUDE_RU], ids=["en", "ru"])
    def test_the_index_is_imported_inside_the_managed_block(self, path):
        text = path.read_text(encoding="utf-8")
        start, end = bootstrap.marked_span(text)
        assert "\n@.memory/MEMORY.md\n" in text[start:end]

    def test_bootstrap_sets_it_up_without_asking(self, tmp_path, monkeypatch):
        _old_memory(tmp_path, {"a.md": "a\n"})

        assert _run_bootstrap(tmp_path, monkeypatch) == 0

        assert (tmp_path / ".memory" / "a.md").exists()
        assert "autoMemoryDirectory" in _local_settings(tmp_path)
        assert "@.memory/MEMORY.md" in (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")

    def test_an_upgrade_cleanup_keeps_the_setting(self, tmp_path, monkeypatch):
        """The cleanup removes a settings.local.json with nothing but empty
        hooks in it; the memory setting is something in it."""
        write_verbatim(tmp_path / ".claude" / "settings.local.json",
                       json.dumps({"hooks": {}}))

        assert _run_bootstrap(tmp_path, monkeypatch, upgrade=True) == 0

        assert "autoMemoryDirectory" in _local_settings(tmp_path)

    def test_batch_upgrade_asks_nothing(self, tmp_path, monkeypatch):
        _stub_external(monkeypatch)
        monkeypatch.setattr("builtins.input", _explode)
        child = tmp_path / "proj"
        (child / ".beads").mkdir(parents=True)
        _old_memory(child, {"a.md": "a\n"})

        assert bootstrap.run_batch_upgrade(tmp_path, True, "en", False, False) == 0

        assert (child / ".memory" / "a.md").exists()


class TestProjectMemoryLongPath:
    """Claude Code cuts a key over 200 characters and adds a hash nobody can
    rebuild here, so the old folder of such a project cannot be found."""

    def test_old_memory_dir_is_unknown_for_a_long_key(self):
        assert bootstrap.old_memory_dir(Path("C:/" + "a" * 250)) is None

    def test_old_memory_dir_is_known_at_200(self):
        assert bootstrap.old_memory_dir(Path("/" + "a" * 199)) is not None

    def test_setting_is_written_and_copying_is_left_to_you(
            self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(bootstrap, "claude_project_key", lambda pd: "k" * 201)

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert "autoMemoryDirectory" in _local_settings(tmp_path)
        out = capsys.readouterr().out
        assert "by hand" in out and ".memory" in out


class TestProjectMemorySettingEncoding:
    def test_a_cyrillic_path_stays_readable(self, tmp_path):
        project = tmp_path / "\u043f\u0440\u043e\u0435\u043a\u0442"
        project.mkdir()

        bootstrap.setup_project_memory(project, dry_run=False)

        raw = (project / ".claude" / "settings.local.json").read_bytes()
        assert "\u043f\u0440\u043e\u0435\u043a\u0442".encode("utf-8") in raw
        assert b"\\u043f" not in raw


# ============================================================================
# Shared memory — one per machine, in the user's Claude config folder
# ============================================================================
# tests/conftest.py points CLAUDE_CONFIG_DIR at a temporary folder for every
# test; these tests use their own so they can look inside it. gh and git never
# run: _FakeTools answers for them and records what was asked.


class _FakeTools:
    """gh and git, as far as the shared-memory setup needs them."""

    def __init__(self, monkeypatch, login="octo", fail=None):
        self.calls = []
        self.login = login
        self.fail = fail or set()
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: f"/bin/{name}")
        monkeypatch.setattr(bootstrap.subprocess, "run", self.run)

    def run(self, cmd, **kwargs):
        cmd = [str(c) for c in cmd]
        self.calls.append(cmd)
        # git -C <dir> commit ... fails as "git commit"
        short = cmd[:1] + cmd[3:] if cmd[:2] == ["git", "-C"] else cmd
        key = " ".join(short[:3])
        if any(key.startswith(f) for f in self.fail):
            return SimpleNamespace(returncode=1, stdout="", stderr="boom")
        if cmd[:3] == ["gh", "api", "user"]:
            return SimpleNamespace(returncode=0, stdout=self.login + "\n", stderr="")
        if cmd[:3] == ["gh", "repo", "clone"] or cmd[:2] == ["git", "clone"]:
            (Path(cmd[-1]) / ".git").mkdir(parents=True)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def ran(self, *prefix):
        return [c for c in self.calls if c[:len(prefix)] == list(prefix)]


@pytest.fixture
def config(tmp_path, monkeypatch):
    folder = tmp_path / "claude-config"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(folder))
    return folder


def _setup(flag=None, *, interactive=False, dry_run=False, lang=None,
           default_lang=None):
    return bootstrap.setup_shared_memory(
        flag, lang=lang, default_lang=default_lang,
        interactive=interactive, dry_run=dry_run)


def _state(config):
    return json.loads((config / "claude-protocol.json").read_text(encoding="utf-8"))


def _answers(monkeypatch, *answers):
    queue = list(answers)
    asked = []

    def fake_input(prompt=""):
        asked.append(prompt)
        return queue.pop(0)
    monkeypatch.setattr("builtins.input", fake_input)
    return asked


class TestSharedMemoryFlagParsing:
    @pytest.mark.parametrize("values, expected", [
        (["new"], ("new", None)),
        (["local"], ("local", None)),
        (["never"], ("never", None)),
        (["existing", "git@github.com:me/mem.git"],
         ("existing", "git@github.com:me/mem.git")),
    ])
    def test_valid(self, values, expected):
        assert bootstrap.parse_shared_memory_flag(values) == expected

    @pytest.mark.parametrize("values", [
        ["existing"], ["new", "extra"], ["sometimes"], ["local", "x"],
    ])
    def test_invalid(self, values):
        with pytest.raises(ValueError):
            bootstrap.parse_shared_memory_flag(values)

    def test_argparse_rejects_existing_without_url(self, tmp_path, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--project-dir",
                                          str(tmp_path), "--shared-memory", "existing"])
        with pytest.raises(SystemExit) as exc:
            bootstrap.main()
        assert exc.value.code == 2


class TestSharedMemoryEachChoice:
    """Each of the four answers, given as the flag."""

    def test_new_creates_private_repo_and_clones_it(self, config, monkeypatch):
        tools = _FakeTools(monkeypatch)
        assert _setup(("new", None)) == 0
        dest = config / "shared-memory"
        assert tools.ran("gh", "repo", "create") == [
            ["gh", "repo", "create", "octo/claude-memory", "--private"]]
        assert tools.ran("gh", "repo", "clone")[0][-1] == str(dest)
        assert (dest / "MEMORY.md").read_text(encoding="utf-8") == ""
        assert len((dest / "README.md").read_text(encoding="utf-8").splitlines()) == 1
        assert tools.ran("git", "-C", str(dest), "push")
        state = _state(config)["shared_memory"]
        assert state["choice"] == "new" and state["path"] == str(dest)
        assert state["remote"] == "octo/claude-memory"
        assert "MEMORY.md" in (config / "CLAUDE.md").read_text(encoding="utf-8")

    def test_existing_clones_the_given_url(self, config, monkeypatch):
        tools = _FakeTools(monkeypatch)
        assert _setup(("existing", "https://example.test/me/mem.git")) == 0
        dest = config / "shared-memory"
        assert tools.ran("git", "clone") == [
            ["git", "clone", "https://example.test/me/mem.git", str(dest)]]
        assert not tools.ran("gh")
        assert _state(config)["shared_memory"]["choice"] == "existing"
        assert (dest / "MEMORY.md").exists()

    def test_local_makes_a_folder_without_git(self, config, monkeypatch):
        tools = _FakeTools(monkeypatch)
        assert _setup(("local", None)) == 0
        dest = config / "shared-memory"
        assert (dest / "MEMORY.md").exists() and not (dest / ".git").exists()
        assert tools.calls == []
        assert _state(config)["shared_memory"]["choice"] == "local"
        assert "MEMORY.md" in (config / "CLAUDE.md").read_text(encoding="utf-8")

    def test_never_is_remembered_and_writes_no_block(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        assert _setup(("never", None)) == 0
        assert _state(config)["shared_memory"]["choice"] == "never"
        assert not (config / "CLAUDE.md").exists()
        asked = _answers(monkeypatch)
        assert _setup(None, interactive=True) == 0
        assert asked == [], "a remembered 'not now' asked again"

    def test_failed_create_remembers_nothing(self, config, monkeypatch, capsys):
        _FakeTools(monkeypatch, fail={"gh repo create"})
        assert _setup(("new", None)) == 1
        assert not (config / "claude-protocol.json").exists()
        assert not (config / "CLAUDE.md").exists()
        assert "--shared-memory" in capsys.readouterr().out

    @pytest.mark.parametrize("step", ["git commit", "git push"])
    def test_new_that_cannot_commit_or_push_is_set_up_not_pushed(
            self, config, monkeypatch, capsys, step):
        """R1: the repository and the clone exist by then — remember them, so a
        second run does not stop on a folder that is no longer empty."""
        tools = _FakeTools(monkeypatch, fail={step})
        assert _setup(("new", None)) == 0
        dest = config / "shared-memory"
        state = _state(config)["shared_memory"]
        assert state["choice"] == "new" and state["path"] == str(dest)
        assert state["remote"] == "octo/claude-memory"
        assert "MEMORY.md" in (config / "CLAUDE.md").read_text(encoding="utf-8")
        out = capsys.readouterr().out
        assert "WARNING" in out and step.split()[1] in out and str(dest) in out
        if step == "git commit":
            assert not tools.ran("git", "-C", str(dest), "push")
        tools.calls.clear()
        assert _setup(None) == 0, "a second run stopped on the half-done setup"
        assert not tools.ran("gh") and not tools.ran("git", "clone")

    def test_a_folder_already_there_that_is_not_ours_stops_it(self, config, monkeypatch):
        tools = _FakeTools(monkeypatch)
        (config / "shared-memory").mkdir(parents=True)
        (config / "shared-memory" / "notes.txt").write_text("mine", encoding="utf-8")
        assert _setup(("existing", "https://example.test/x.git")) == 1
        assert not tools.ran("git", "clone")
        assert (config / "shared-memory" / "notes.txt").read_text(encoding="utf-8") == "mine"


class TestSharedMemoryQuestion:
    """The same four answers, typed by a person."""

    def test_answer_1_asks_for_the_url(self, config, monkeypatch):
        tools = _FakeTools(monkeypatch)
        _answers(monkeypatch, "1", "https://example.test/me/mem.git")
        assert _setup(None, interactive=True) == 0
        assert tools.ran("git", "clone")
        assert _state(config)["shared_memory"]["choice"] == "existing"

    def test_answer_2_creates(self, config, monkeypatch):
        tools = _FakeTools(monkeypatch)
        _answers(monkeypatch, "2")
        assert _setup(None, interactive=True) == 0
        assert tools.ran("gh", "repo", "create")
        assert _state(config)["shared_memory"]["choice"] == "new"

    def test_answer_3_local(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _answers(monkeypatch, "3")
        assert _setup(None, interactive=True) == 0
        assert _state(config)["shared_memory"]["choice"] == "local"

    def test_answer_4_never(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _answers(monkeypatch, "4")
        assert _setup(None, interactive=True) == 0
        assert _state(config)["shared_memory"]["choice"] == "never"

    def test_no_answer_remembers_nothing(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _answers(monkeypatch, "")
        assert _setup(None, interactive=True) == 0
        assert not (config / "claude-protocol.json").exists()

    def test_stdin_that_cannot_be_read_is_no_answer(self, config, monkeypatch):
        _FakeTools(monkeypatch)

        def closed(prompt=""):
            raise EOFError
        monkeypatch.setattr("builtins.input", closed)
        assert _setup(None, interactive=True) == 0
        assert not (config / "claude-protocol.json").exists()

    def test_set_up_once_per_machine(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _answers(monkeypatch, "3")
        _setup(None, interactive=True)
        asked = _answers(monkeypatch)
        assert _setup(None, interactive=True) == 0
        assert asked == []


class TestSharedMemoryNobodyToAsk:
    def test_prints_one_hint_line_and_asks_nothing(self, config, monkeypatch, capsys):
        tools = _FakeTools(monkeypatch)
        asked = _answers(monkeypatch)
        assert _setup(None, interactive=False) == 0
        out = capsys.readouterr().out
        hint = [line for line in out.splitlines() if "--shared-memory" in line]
        assert len(hint) == 1
        assert asked == [] and tools.calls == []
        assert not config.exists()

    def test_batch_upgrade_does_not_ask_even_on_a_terminal(self, tmp_path, config,
                                                         monkeypatch, capsys):
        _FakeTools(monkeypatch)
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        asked = _answers(monkeypatch)
        parent = tmp_path / "parent"
        parent.mkdir()
        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--all", str(parent)])
        with pytest.raises(SystemExit) as exc:
            bootstrap.main()
        assert exc.value.code == 0
        assert asked == []
        assert "--shared-memory" in capsys.readouterr().out

    def test_flag_works_without_a_person(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        assert _setup(("local", None), interactive=False) == 0
        assert _state(config)["shared_memory"]["choice"] == "local"

    def test_main_passes_the_flag_through(self, tmp_path, config, monkeypatch):
        _FakeTools(monkeypatch)
        seen = []
        monkeypatch.setattr(bootstrap, "bootstrap_project", lambda **kw: 0)
        monkeypatch.setattr(bootstrap, "setup_shared_memory",
                            lambda flag, **kw: seen.append((flag, kw)) or 0)
        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--project-dir", str(tmp_path),
                                          "--shared-memory", "existing", "u.git"])
        with pytest.raises(SystemExit):
            bootstrap.main()
        assert seen[0][0] == ("existing", "u.git")

    def test_failed_project_install_skips_shared_memory(self, tmp_path, config,
                                                       monkeypatch):
        seen = []
        monkeypatch.setattr(bootstrap, "bootstrap_project", lambda **kw: 1)
        monkeypatch.setattr(bootstrap, "setup_shared_memory",
                            lambda *a, **kw: seen.append(1) or 0)
        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--project-dir", str(tmp_path)])
        with pytest.raises(SystemExit) as exc:
            bootstrap.main()
        assert exc.value.code == 1 and seen == []


class TestSharedMemoryDryRun:
    @pytest.mark.parametrize("flag", [("new", None), ("local", None), ("never", None),
                                      ("existing", "https://example.test/x.git")])
    def test_writes_nothing_and_runs_nothing(self, config, monkeypatch, flag):
        tools = _FakeTools(monkeypatch)
        assert _setup(flag, dry_run=True) == 0
        assert tools.calls == []
        assert not config.exists()

    def test_does_not_ask(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        asked = _answers(monkeypatch)
        assert _setup(None, interactive=True, dry_run=True) == 0
        assert asked == []

    def test_refresh_of_a_configured_block_writes_nothing(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _setup(("local", None), lang="en")
        before = (config / "CLAUDE.md").read_bytes()
        assert _setup(None, dry_run=True, lang="ru") == 0
        assert (config / "CLAUDE.md").read_bytes() == before


class TestUserClaudeMdBlock:
    MINE_TOP = "# My global notes\r\n\r\nAlways answer briefly.\r\n"
    MINE_BOTTOM = "\r\n## Later\r\n\r\nMore of mine.\r\n"

    def _block(self, text):
        return bootstrap.marked_span(text, bootstrap._SHARED_BEGIN_RE,
                                     bootstrap._SHARED_END_RE)

    def test_appended_after_the_users_text_untouched(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        config.mkdir()
        write_verbatim(config / "CLAUDE.md", self.MINE_TOP)
        _setup(("local", None))
        text = read_verbatim(config / "CLAUDE.md")
        assert text.startswith(self.MINE_TOP)
        assert self._block(text)
        assert "\n" not in text.replace("\r\n", ""), "line endings mixed"

    def test_backup_of_the_users_file(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        config.mkdir()
        write_verbatim(config / "CLAUDE.md", self.MINE_TOP)
        _setup(("local", None))
        backups = list((config / "claude-protocol-backups").rglob("CLAUDE.md"))
        assert [read_verbatim(b) for b in backups] == [self.MINE_TOP]

    def test_refresh_replaces_only_between_the_markers(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _setup(("local", None), lang="en")
        block = read_verbatim(config / "CLAUDE.md")
        write_verbatim(config / "CLAUDE.md", self.MINE_TOP + "\r\n" + block
                       + self.MINE_BOTTOM)
        assert _setup(None, lang="ru") == 0
        text = read_verbatim(config / "CLAUDE.md")
        assert text.startswith(self.MINE_TOP) and text.endswith(self.MINE_BOTTOM)
        assert "Памяти две" in text and "There are two memories" not in text
        assert text.count("shared-memory:begin") == 1

    def test_unchanged_block_is_not_rewritten(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _setup(("local", None))
        _setup(None)
        assert not (config / "claude-protocol-backups").exists()

    def test_language_is_remembered(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _setup(("local", None), lang="ru")
        _setup(None, default_lang="en")
        assert "Памяти две" in read_verbatim(config / "CLAUDE.md")

    def test_project_language_is_the_first_default(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _setup(("local", None), default_lang="ru")
        assert "Памяти две" in read_verbatim(config / "CLAUDE.md")

    def test_begin_without_end_is_left_alone(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        config.mkdir()
        broken = "mine\n<!-- claude-protocol:shared-memory:begin -->\nhalf\n"
        write_verbatim(config / "CLAUDE.md", broken)
        assert _setup(("local", None)) == 1
        assert read_verbatim(config / "CLAUDE.md") == broken

    def test_import_line_points_at_the_index(self, config, monkeypatch):
        _FakeTools(monkeypatch)
        _setup(("local", None))
        text = read_verbatim(config / "CLAUDE.md")
        dest = (config / "shared-memory").as_posix()
        assert re.search(r"^@\S+/MEMORY\.md$", text, re.MULTILINE)
        assert dest in text or "@~/" in text

    def test_project_claude_md_markers_do_not_match_ours(self):
        both = ("<!-- claude-protocol:shared-memory:begin -->\nx\n"
                "<!-- claude-protocol:shared-memory:end -->\n")
        assert marked_span(both) is None


class TestSharedMemoryTemplates:
    @pytest.mark.parametrize("name", ["CLAUDE-block.md", "CLAUDE-block-ru.md"])
    def test_marked_and_carry_the_import(self, name):
        text = read_verbatim(TEMPLATES_DIR / "shared-memory" / name)
        assert bootstrap.marked_span(text, bootstrap._SHARED_BEGIN_RE,
                                     bootstrap._SHARED_END_RE) == (0, len(text.rstrip()))
        assert "@{{SHARED_MEMORY}}/MEMORY.md" in text

    @pytest.mark.parametrize("name, only_this_session", [
        ("CLAUDE-block.md", "only entries from this session"),
        ("CLAUDE-block-ru.md", "только записи этой сессии"),
    ])
    def test_closing_a_session_offers_to_move_its_own_entries(self, name, only_this_session):
        """The old memory is the memory-sort skill's job, not the session's."""
        text = read_verbatim(TEMPLATES_DIR / "shared-memory" / name)
        assert only_this_session in text
        assert "memory-sort" in text

    def test_cli_help_lists_the_flag(self):
        cli = (Path(__file__).parent.parent / "scripts" / "cli.js").read_text(encoding="utf-8")
        assert "--shared-memory" in cli


# ============================================================================
# bd memory -> .memory
# ============================================================================
# bd remember kept a project's lessons in bd's database. The import copies each
# entry into .memory as a file of its own, marked source: bd, and never calls
# bd forget. bd's output is always made up here: the conftest keeps real bd away.

_REAL_READ_BD = bootstrap.read_bd_memories


def _bd_says(monkeypatch, memories):
    monkeypatch.setattr(bootstrap, "read_bd_memories", lambda project_dir: memories)


def _memory_files(project):
    """The memory's files, without the list of keys imported before."""
    folder = project / ".memory"
    return sorted(p.name for p in folder.iterdir()
                  if p.name != bootstrap.BD_IMPORTED) if folder.is_dir() else []


def _imported(project):
    path = project / ".memory" / bootstrap.BD_IMPORTED
    return read_verbatim(path).splitlines() if path.exists() else None


class TestBdMemoryImport:
    def test_each_entry_becomes_a_file_with_an_index_line(self, tmp_path, monkeypatch):
        _bd_says(monkeypatch, {
            "windows-cp1251": "Python on Windows reads pipes as cp1251: decode bd output as UTF-8.",
            "dolt-lock": "Дольт держит блокировку.",
        })

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _memory_files(tmp_path) == ["MEMORY.md", "dolt-lock.md", "windows-cp1251.md"]
        text = read_verbatim(tmp_path / ".memory" / "windows-cp1251.md")
        head, body = text.split("\n---\n", 1)
        assert 'name: "windows-cp1251"' in head
        assert "metadata:\n  type: project\n  source: bd\n" in head
        assert 'description: "Python on Windows reads pipes as cp1251: decode' in head
        assert body.strip() == "Python on Windows reads pipes as cp1251: decode bd output as UTF-8."
        index = read_verbatim(tmp_path / ".memory" / "MEMORY.md").splitlines()
        assert index == [
            "- [dolt-lock](dolt-lock.md) — Дольт держит блокировку.",
            "- [windows-cp1251](windows-cp1251.md) — Python on Windows reads pipes as cp1251: decode bd output as UTF-8.",
        ]

    def test_lines_are_added_to_an_index_that_is_there(self, tmp_path, monkeypatch):
        write_verbatim(tmp_path / ".memory" / "MEMORY.md", "- [a](a.md) — mine\r\n")
        _bd_says(monkeypatch, {"k": "fact"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(tmp_path / ".memory" / "MEMORY.md") == (
            "- [a](a.md) — mine\r\n- [k](k.md) — fact\r\n")

    def test_a_long_entry_is_described_by_its_first_words(self, tmp_path, monkeypatch):
        _bd_says(monkeypatch, {"k": "word " * 100})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        line = read_verbatim(tmp_path / ".memory" / "MEMORY.md").strip()
        assert line.endswith("word…") and len(line) < 130

    def test_says_how_many_were_imported(self, tmp_path, monkeypatch, capsys):
        _bd_says(monkeypatch, {"a": "x", "b": "y"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert "imported 2 fact(s)" in capsys.readouterr().out

    def test_names_the_skill_that_sorts_what_came_in(self, tmp_path, monkeypatch, capsys):
        _bd_says(monkeypatch, {"a": "x"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        out = capsys.readouterr().out
        assert "/claude-protocol:memory-sort" in out and "/memory-sort" in out

    def test_says_nothing_of_the_skill_when_nothing_came_in(self, tmp_path, monkeypatch, capsys):
        _bd_says(monkeypatch, {"a": "x"})
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        capsys.readouterr()

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert "memory-sort" not in capsys.readouterr().out

    def test_a_folder_you_chose_gets_nothing(self, tmp_path, monkeypatch):
        """autoMemoryDirectory names another folder: .memory is not the memory."""
        write_verbatim(tmp_path / ".claude" / "settings.local.json",
                       json.dumps({"autoMemoryDirectory": str(tmp_path / "elsewhere")}))
        _bd_says(monkeypatch, {"k": "fact"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert not (tmp_path / ".memory" / "k.md").exists()


class TestBdMemoryImportRepeat:
    def test_a_second_run_adds_nothing(self, tmp_path, monkeypatch, capsys):
        _bd_says(monkeypatch, {"a": "x", "b": "y"})
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        before = _snapshot(tmp_path / ".memory")
        capsys.readouterr()

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _snapshot(tmp_path / ".memory") == before
        assert "imported before" in capsys.readouterr().out

    def test_only_new_entries_come_in(self, tmp_path, monkeypatch):
        _bd_says(monkeypatch, {"a": "x"})
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        _bd_says(monkeypatch, {"a": "x", "b": "y"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _memory_files(tmp_path) == ["MEMORY.md", "a.md", "b.md"]
        assert len(read_verbatim(tmp_path / ".memory" / "MEMORY.md").splitlines()) == 2

    def test_an_imported_file_you_edited_is_kept(self, tmp_path, monkeypatch):
        _bd_says(monkeypatch, {"a": "x"})
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        path = tmp_path / ".memory" / "a.md"
        write_verbatim(path, read_verbatim(path).replace("x\n", "x, and more\n"))

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(path).endswith("x, and more\n")
        assert _memory_files(tmp_path) == ["MEMORY.md", "a.md"]

    def test_a_file_of_the_same_name_that_is_not_ours_stays(self, tmp_path, monkeypatch):
        write_verbatim(tmp_path / ".memory" / "testing.md", "Claude wrote this\n")
        _bd_says(monkeypatch, {"testing": "from bd"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(tmp_path / ".memory" / "testing.md") == "Claude wrote this\n"
        assert read_verbatim(tmp_path / ".memory" / "testing-2.md").endswith("from bd\n")
        assert _memory_files(tmp_path) == ["MEMORY.md", "testing-2.md", "testing.md"]

    def test_keys_cut_to_the_same_name_get_files_of_their_own(self, tmp_path, monkeypatch):
        _bd_says(monkeypatch, {"x" * 70 + "-one": "1", "x" * 70 + "-two": "2"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert len(_memory_files(tmp_path)) == 3


class TestBdImportedKeys:
    """.memory/.bd-imported lists every key imported once: a fact sorted out of
    .memory - moved to shared memory or dropped - never comes back from bd,
    which keeps its own copy."""

    def _forget(self, project, name):
        (project / ".memory" / name).unlink()
        index = project / ".memory" / "MEMORY.md"
        write_verbatim(index, "".join(
            line for line in read_verbatim(index).splitlines(keepends=True)
            if f"]({name})" not in line))

    @pytest.mark.parametrize("keys, bom", [
        ({"a": "x", "b": "y"}, True),
        ({"a": "x", " c ": "z"}, False),
    ], ids=["bom-in-list", "key-with-spaces"])
    def test_an_edited_list_still_keeps_sorted_facts_out(
            self, tmp_path, monkeypatch, keys, bom):
        _bd_says(monkeypatch, keys)
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        listed = tmp_path / ".memory" / ".bd-imported"
        if bom:
            listed.write_bytes(b"\xef\xbb\xbf" + listed.read_bytes())
        for name in _memory_files(tmp_path):
            if name != "MEMORY.md":
                self._forget(tmp_path, name)

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _memory_files(tmp_path) == ["MEMORY.md"]

    def test_the_import_lists_the_keys_it_brought(self, tmp_path, monkeypatch):
        _bd_says(monkeypatch, {"b": "y", "a": "x"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _imported(tmp_path) == ["a", "b"]

    def test_a_sorted_out_fact_does_not_come_back(self, tmp_path, monkeypatch, capsys):
        _bd_says(monkeypatch, {"a": "x", "b": "y"})
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        self._forget(tmp_path, "a.md")
        before = _snapshot(tmp_path / ".memory")
        capsys.readouterr()

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _snapshot(tmp_path / ".memory") == before
        assert _memory_files(tmp_path) == ["MEMORY.md", "b.md"]
        assert "imported before" in capsys.readouterr().out

    def test_a_new_key_still_comes_in(self, tmp_path, monkeypatch):
        _bd_says(monkeypatch, {"a": "x"})
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        self._forget(tmp_path, "a.md")
        _bd_says(monkeypatch, {"a": "x", "b": "y"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _memory_files(tmp_path) == ["MEMORY.md", "b.md"]
        assert _imported(tmp_path) == ["a", "b"]

    def test_an_older_memory_without_the_list_gets_one_from_its_files(
            self, tmp_path, monkeypatch):
        """Imported before the list existed: bd_key in the files is the record."""
        folder = tmp_path / ".memory"
        write_verbatim(folder / "a.md", bootstrap._bd_memory_file("a", "x"))
        write_verbatim(folder / "mine.md", "Claude wrote this\n")
        write_verbatim(folder / "MEMORY.md", "- [a](a.md) — x\n")
        _bd_says(monkeypatch, {"a": "x", "b": "y"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _imported(tmp_path) == ["a", "b"]
        self._forget(tmp_path, "a.md")
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        assert _memory_files(tmp_path) == ["MEMORY.md", "b.md", "mine.md"]

    def test_nothing_new_still_writes_the_seeded_list(self, tmp_path, monkeypatch):
        folder = tmp_path / ".memory"
        write_verbatim(folder / "a.md", bootstrap._bd_memory_file("a", "x"))
        write_verbatim(folder / "MEMORY.md", "- [a](a.md) — x\n")
        _bd_says(monkeypatch, {"a": "x"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert _imported(tmp_path) == ["a"]

    def test_a_dry_run_writes_no_list(self, tmp_path, monkeypatch):
        folder = tmp_path / ".memory"
        write_verbatim(folder / "a.md", bootstrap._bd_memory_file("a", "x"))
        write_verbatim(folder / "MEMORY.md", "- [a](a.md) — x\n")
        _bd_says(monkeypatch, {"a": "x", "b": "y"})
        before = _snapshot(tmp_path)

        bootstrap.setup_project_memory(tmp_path, dry_run=True)

        assert _snapshot(tmp_path) == before
        assert _imported(tmp_path) is None


class TestBdMemoryIndexOverflow:
    """Claude Code loads MEMORY.md only up to 200 lines / 25 KB."""

    def test_an_import_that_would_overflow_goes_to_its_own_index(
            self, tmp_path, monkeypatch, capsys):
        mine = "".join(f"- [m{i}](m{i}.md) — mine\n" for i in range(195))
        write_verbatim(tmp_path / ".memory" / "MEMORY.md", mine)
        _bd_says(monkeypatch, {f"k{i:02}": f"fact {i}" for i in range(10)})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        index = read_verbatim(tmp_path / ".memory" / "MEMORY.md")
        assert index.startswith(mine)
        added = index[len(mine):].splitlines()
        assert len(added) == 1 and "](from-bd.md)" in added[0]
        side = read_verbatim(tmp_path / ".memory" / "from-bd.md")
        assert sum(line.startswith("- [k") for line in side.splitlines()) == 10
        out = capsys.readouterr().out
        assert "from-bd.md" in out and "200 lines" in out

    def test_bytes_count_too(self, tmp_path, monkeypatch):
        mine = "- [m](m.md) — " + "я" * 12790 + "\n"
        write_verbatim(tmp_path / ".memory" / "MEMORY.md", mine)
        _bd_says(monkeypatch, {"k": "fact"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert (tmp_path / ".memory" / "from-bd.md").exists()

    def test_a_later_import_joins_the_side_index(self, tmp_path, monkeypatch):
        write_verbatim(tmp_path / ".memory" / "MEMORY.md", "- [m](m.md)\n" * 200)
        _bd_says(monkeypatch, {"a": "x"})
        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        _bd_says(monkeypatch, {"a": "x", "b": "y"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        index = read_verbatim(tmp_path / ".memory" / "MEMORY.md")
        assert index.count("](from-bd.md)") == 1
        assert "](from-bd.md)" in index.splitlines()[0]
        side = read_verbatim(tmp_path / ".memory" / "from-bd.md")
        assert "- [a](a.md)" in side and "- [b](b.md)" in side

    def test_the_pointer_goes_under_a_leading_heading(self, tmp_path, monkeypatch):
        """Appended at line 201 it would be the one line Claude Code never reads."""
        full = "# Memory\r\n" + "- [m](m.md)\r\n" * 199
        write_verbatim(tmp_path / ".memory" / "MEMORY.md", full)
        _bd_says(monkeypatch, {"a": "x"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        lines = read_verbatim(tmp_path / ".memory" / "MEMORY.md").split("\r\n")
        assert lines[0] == "# Memory" and "](from-bd.md)" in lines[1]
        assert lines[2:] == ["- [m](m.md)"] * 199 + [""]

    def test_an_import_that_fits_stays_in_memory_md(self, tmp_path, monkeypatch):
        write_verbatim(tmp_path / ".memory" / "MEMORY.md", "- [m](m.md)\n" * 190)
        _bd_says(monkeypatch, {f"k{i}": "f" for i in range(10)})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert not (tmp_path / ".memory" / "from-bd.md").exists()
        assert len(read_verbatim(tmp_path / ".memory" / "MEMORY.md").splitlines()) == 200


class TestBdMemoryDryRun:
    def test_writes_nothing_and_says_what_it_would_do(self, tmp_path, monkeypatch, capsys):
        write_verbatim(tmp_path / ".memory" / "MEMORY.md", "- [m](m.md)\n" * 200)
        _bd_says(monkeypatch, {"a": "x"})
        before = _snapshot(tmp_path)

        bootstrap.setup_project_memory(tmp_path, dry_run=True)

        assert _snapshot(tmp_path) == before
        out = capsys.readouterr().out
        assert "[DRY-RUN]" in out and "imported 1 fact(s)" in out and "from-bd.md" in out

    def test_old_memory_copied_first_is_owned_up_to(self, tmp_path, monkeypatch, capsys):
        """A real run copies the old memory before the import, so MEMORY.md may
        be fuller than the dry run sees: it says so instead of promising."""
        old = tmp_path / "old-memory"
        write_verbatim(old / "MEMORY.md", "- [o](o.md)\n" * 200)
        monkeypatch.setattr(bootstrap, "old_memory_dir", lambda project_dir: old)
        _bd_says(monkeypatch, {"a": "x"})

        bootstrap.setup_project_memory(tmp_path, dry_run=True)

        out = capsys.readouterr().out
        assert "imported 1 fact(s)" in out and "may" in out and "from-bd.md" in out

    def test_no_old_memory_no_hedging(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(bootstrap, "old_memory_dir", lambda project_dir: None)
        _bd_says(monkeypatch, {"a": "x"})

        bootstrap.setup_project_memory(tmp_path, dry_run=True)

        assert "from-bd.md" not in capsys.readouterr().out


class TestBdFileNames:
    @pytest.mark.parametrize("key, stem", [
        ("dolt-lock", "dolt-lock"),
        ("con", "bd-con"),
        ("LPT1.txt", "bd-LPT1.txt"),
        ("a/b:c*?\"<>|d", "a-b-c-d"),
        ("  .hidden. ", "hidden"),
        ("память", "bd-memory"),
        ("MEMORY", "bd-MEMORY"),
        ("from-bd", "bd-from-bd"),
    ])
    def test_stem(self, key, stem):
        assert bootstrap._bd_file_stem(key) == stem

    def test_a_long_key_is_cut(self):
        stem = bootstrap._bd_file_stem("word-" * 40)
        assert len(stem) <= 60 and not stem.endswith("-")


class TestReadBdMemories:
    """The one place that runs bd. Only `bd memories --json`: bd forget never."""

    def _bd(self, tmp_path, monkeypatch, returncode=0, stdout=b"{}"):
        (tmp_path / ".beads").mkdir(exist_ok=True)
        calls = []
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "bd")

        def run(cmd, **kw):
            calls.append(cmd)
            return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=b"")
        monkeypatch.setattr(bootstrap.subprocess, "run", run)
        return calls

    def test_reads_utf8_json(self, tmp_path, monkeypatch):
        """Real bd output carries schema_version beside the entries."""
        text = "Дольт"
        calls = self._bd(tmp_path, monkeypatch,
                         stdout=json.dumps({"schema_version": 1, "k": text},
                                           ensure_ascii=False).encode("utf-8"))

        assert _REAL_READ_BD(tmp_path) == {"k": text}
        assert calls == [["bd", "memories", "--json"]]

    def test_no_bd_is_silent(self, tmp_path, monkeypatch, capsys):
        (tmp_path / ".beads").mkdir()
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: None)
        monkeypatch.setattr(bootstrap.subprocess, "run", _explode)

        assert _REAL_READ_BD(tmp_path) is None
        assert capsys.readouterr().out == ""

    def test_no_beads_folder_does_not_ask_bd(self, tmp_path, monkeypatch):
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "bd")
        monkeypatch.setattr(bootstrap.subprocess, "run", _explode)

        assert _REAL_READ_BD(tmp_path) is None

    def test_bd_failing_is_silent(self, tmp_path, monkeypatch, capsys):
        self._bd(tmp_path, monkeypatch, returncode=1, stdout=b"no database")

        assert _REAL_READ_BD(tmp_path) is None
        assert capsys.readouterr().out == ""

    def test_bd_that_cannot_run_is_silent(self, tmp_path, monkeypatch):
        (tmp_path / ".beads").mkdir()
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: "bd")

        def hang(cmd, **kw):
            raise subprocess.TimeoutExpired(cmd, 60)
        monkeypatch.setattr(bootstrap.subprocess, "run", hang)

        assert _REAL_READ_BD(tmp_path) is None

    def test_an_empty_memory_is_empty(self, tmp_path, monkeypatch):
        self._bd(tmp_path, monkeypatch, stdout=b"{}\n")

        assert _REAL_READ_BD(tmp_path) == {}

    def test_output_that_is_not_json_is_reported(self, tmp_path, monkeypatch, capsys):
        self._bd(tmp_path, monkeypatch, stdout=b"Warning: something")

        assert _REAL_READ_BD(tmp_path) is None
        assert "not imported" in capsys.readouterr().out

    def test_nothing_from_bd_writes_nothing(self, tmp_path, monkeypatch, capsys):
        self._bd(tmp_path, monkeypatch, returncode=1)
        monkeypatch.setattr(bootstrap, "read_bd_memories", _REAL_READ_BD)

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert [n for n in _memory_files(tmp_path) if n.endswith(".md")] == []
        assert "bd memory" not in capsys.readouterr().out


class TestBdRunsWithoutAShell:
    """Through cmd.exe a timeout kills the shell, not bd, and the run then
    waits for bd anyway. bd runs by its full path, with no shell, unless it is
    a .cmd/.bat wrapper that only a shell can start."""

    def _fake(self, tmp_path, monkeypatch, found, windows=True):
        (tmp_path / ".beads").mkdir(exist_ok=True)
        monkeypatch.setattr(bootstrap, "_SHELL", windows)
        monkeypatch.setattr(bootstrap.shutil, "which", lambda name: found)
        calls = []

        def run(cmd, **kw):
            calls.append((list(cmd), kw.get("shell")))
            out = b"{}" if "memories" in cmd else "bd version 1.1.0"
            return SimpleNamespace(returncode=0, stdout=out, stderr=out[:0])
        monkeypatch.setattr(bootstrap.subprocess, "run", run)
        return calls

    @pytest.mark.parametrize("call", ["version", "memories"])
    def test_an_exe_runs_directly(self, tmp_path, monkeypatch, call):
        exe = r"C:\Program Files\bd\bd.exe"
        calls = self._fake(tmp_path, monkeypatch, exe)

        if call == "version":
            bootstrap.read_bd_version()
        else:
            _REAL_READ_BD(tmp_path)

        assert calls == [([exe, call] + (["--json"] if call == "memories" else []), False)]

    @pytest.mark.parametrize("wrapper", [r"C:\npm\bd.cmd", r"C:\npm\bd.BAT"])
    def test_a_cmd_wrapper_needs_the_shell(self, tmp_path, monkeypatch, wrapper):
        calls = self._fake(tmp_path, monkeypatch, wrapper)

        _REAL_READ_BD(tmp_path)

        assert calls == [([wrapper, "memories", "--json"], True)]

    def test_no_shell_off_windows(self, tmp_path, monkeypatch):
        calls = self._fake(tmp_path, monkeypatch, "/usr/bin/bd.cmd", windows=False)

        bootstrap.read_bd_version()

        assert calls == [(["/usr/bin/bd.cmd", "version"], False)]


class TestBdKeysThatDifferOnlyByCase:
    """Windows and macOS see Foo.md and foo.md as one file."""

    def test_get_files_of_their_own(self, tmp_path, monkeypatch):
        _bd_says(monkeypatch, {"Foo": "1", "foo": "2"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)
        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        names = [n for n in _memory_files(tmp_path) if n != "MEMORY.md"]
        assert len({n.lower() for n in names}) == 2 == len(names)

    def test_a_file_named_in_another_case_is_not_ours(self, tmp_path, monkeypatch):
        write_verbatim(tmp_path / ".memory" / "Testing.md", "Claude wrote this\n")
        _bd_says(monkeypatch, {"testing": "from bd"})

        bootstrap.setup_project_memory(tmp_path, dry_run=False)

        assert read_verbatim(tmp_path / ".memory" / "Testing.md") == "Claude wrote this\n"
        assert read_verbatim(tmp_path / ".memory" / "testing-2.md").endswith("from bd\n")


class TestBdMemoryInAFullRun:
    def test_upgrade_imports_without_asking(self, tmp_path, monkeypatch):
        _bd_says(monkeypatch, {"k": "fact"})

        assert _run_bootstrap(tmp_path, monkeypatch, upgrade=True) == 0

        assert (tmp_path / ".memory" / "k.md").exists()
        assert "- [k](k.md)" in read_verbatim(tmp_path / ".memory" / "MEMORY.md")


# ============================================================================
# The memory-sort skill
# ============================================================================
# Sorting project memory into shared memory is a judgement call, so it ships
# as a skill: the plugin loads it from templates/skills, npx copies it. Its
# route test must stay the one in the shared-memory block, not a second one.

MEMORY_SORT_KEY = "skills/memory-sort/SKILL.md"
ROUTE_QUESTION = "will this help in another project?"


class TestMemorySortSkill:
    def test_it_is_shipped_and_handed_to_the_plugin(self):
        assert MEMORY_SORT_KEY in bootstrap.shipped_skill_files()
        assert f".claude/{MEMORY_SORT_KEY}" in bootstrap.plugin_provided_relpaths()

    def test_its_name_matches_its_directory(self):
        text = bootstrap._lf(read_verbatim(TEMPLATES_DIR / MEMORY_SORT_KEY))
        assert text.startswith("---\n")
        front = text.split("---", 2)[1]
        assert re.search(r"^name: memory-sort$", front, re.M)
        description = re.search(r"^description: (.+)$", front, re.M).group(1)
        for trigger in ("разбери память", "что перенести в общую память"):
            assert trigger in description

    def test_it_reuses_the_route_test_of_the_shared_memory_block(self):
        skill = read_verbatim(TEMPLATES_DIR / MEMORY_SORT_KEY)
        block = read_verbatim(TEMPLATES_DIR / "shared-memory" / "CLAUDE-block.md")
        assert ROUTE_QUESTION in block, "the block's wording moved; update the skill"
        assert ROUTE_QUESTION in skill

    def test_it_reads_the_state_file_bootstrap_writes(self):
        skill = read_verbatim(TEMPLATES_DIR / MEMORY_SORT_KEY)
        assert bootstrap.SHARED_MEMORY_STATE in skill
        assert "shared_memory" in skill
        assert set(bootstrap.SHARED_MEMORY_CHOICES) == {"existing", "new", "local", "never"}
        assert "`choice` is `existing`, `new` or `local`" in skill


# ============================================================================
# AGENTS.md — a pointer for Codex, Cursor and other tools that never read
# CLAUDE.md. Only the marked block is ours, the way it is in CLAUDE.md.
# ============================================================================

AGENTS_BEGIN = "<!-- claude-protocol:agents-md:begin"
AGENTS_END = "<!-- claude-protocol:agents-md:end -->"


def _agents_md_backups(project_dir):
    return list((project_dir / ".claude" / ".upgrades").rglob("AGENTS.md"))


class TestAgentsMdTemplates:
    @pytest.mark.parametrize("name", ["AGENTS-block.md", "AGENTS-block-ru.md"])
    def test_marked_and_names_every_file_to_read(self, name):
        text = read_verbatim(TEMPLATES_DIR / "agents-md" / name)
        assert bootstrap.marked_span(text, bootstrap._AGENTS_BEGIN_RE,
                                     bootstrap._AGENTS_END_RE) == (0, len(text.rstrip()))
        for path in ("`CLAUDE.md`", "`.claude/rules/`", "`.memory/MEMORY.md`",
                     "`~/.claude/CLAUDE.md`"):
            assert path in text

    @pytest.mark.parametrize("name", ["AGENTS-block.md", "AGENTS-block-ru.md"])
    def test_no_imports_codex_would_not_follow(self, name):
        text = read_verbatim(TEMPLATES_DIR / "agents-md" / name)
        assert not re.search(r"^@", text, re.MULTILINE)

    @pytest.mark.parametrize("name, no_hooks", [
        ("AGENTS-block.md", "Hooks do not run here"),
        ("AGENTS-block-ru.md", "Хуки (автоматические проверки) здесь не работают"),
    ])
    def test_says_hooks_do_not_run(self, name, no_hooks):
        assert no_hooks in read_verbatim(TEMPLATES_DIR / "agents-md" / name)

    def test_other_markers_do_not_match_ours(self):
        text = read_verbatim(TEMPLATES_DIR / "agents-md" / "AGENTS-block.md")
        assert marked_span(text) is None
        assert marked_span(text, bootstrap._SHARED_BEGIN_RE,
                           bootstrap._SHARED_END_RE) is None

    def test_cli_help_lists_the_opt_out(self):
        cli = (Path(__file__).parent.parent / "scripts" / "cli.js").read_text(encoding="utf-8")
        assert "--no-agents-md" in cli
        assert "--agents-md " in cli

    @pytest.mark.parametrize("name, ignore", [
        ("AGENTS-block.md", "In Claude Code itself, ignore this block"),
        ("AGENTS-block-ru.md", "В самом Claude Code этот блок можно пропустить"),
    ])
    def test_tells_claude_code_to_skip_it(self, name, ignore):
        assert ignore in read_verbatim(TEMPLATES_DIR / "agents-md" / name)


class TestAgentsMdInstall:
    MINE_TOP = "# My agents\r\n\r\nUse tabs.\r\n"
    MINE_BOTTOM = "\r\n## Mine too\r\n\r\nkeep me\r\n"

    def test_a_new_project_gets_the_block(self, tmp_path, monkeypatch):
        assert _run_bootstrap(tmp_path, monkeypatch) == 0
        text = read_verbatim(tmp_path / "AGENTS.md")
        assert text.startswith(AGENTS_BEGIN)
        assert text.count(AGENTS_BEGIN) == 1 and AGENTS_END in text
        assert "`CLAUDE.md`" in text

    def test_the_language_follows_the_install(self, tmp_path, monkeypatch):
        _run_bootstrap(tmp_path, monkeypatch, lang="ru")
        assert "прочитай эти файлы" in read_verbatim(tmp_path / "AGENTS.md")

    def test_your_agents_md_is_kept_and_backed_up(self, tmp_path, monkeypatch):
        write_verbatim(tmp_path / "AGENTS.md", self.MINE_TOP)
        _run_bootstrap(tmp_path, monkeypatch)
        text = read_verbatim(tmp_path / "AGENTS.md")
        assert text.startswith(self.MINE_TOP)
        assert AGENTS_BEGIN in text and "\r\n" in text.split(AGENTS_BEGIN)[1]
        backups = _agents_md_backups(tmp_path)
        assert [read_verbatim(b) for b in backups] == [self.MINE_TOP]

    def test_a_rerun_changes_nothing(self, tmp_path, monkeypatch):
        write_verbatim(tmp_path / "AGENTS.md", self.MINE_TOP)
        _run_bootstrap(tmp_path, monkeypatch)
        first = read_verbatim(tmp_path / "AGENTS.md")
        _run_bootstrap(tmp_path, monkeypatch, upgrade=True)
        assert read_verbatim(tmp_path / "AGENTS.md") == first
        assert len(_agents_md_backups(tmp_path)) == 1

    def test_upgrade_refreshes_only_the_block(self, tmp_path, monkeypatch):
        old = (AGENTS_BEGIN + " -->\nwhat an older version said\n" + AGENTS_END)
        write_verbatim(tmp_path / "AGENTS.md",
                       self.MINE_TOP + old.replace("\n", "\r\n") + self.MINE_BOTTOM)
        _run_bootstrap(tmp_path, monkeypatch, upgrade=True)
        text = read_verbatim(tmp_path / "AGENTS.md")
        assert text.startswith(self.MINE_TOP) and text.endswith(self.MINE_BOTTOM)
        assert "what an older version said" not in text
        assert text.count(AGENTS_BEGIN) == 1 and "`CLAUDE.md`" in text

    def test_begin_without_end_is_left_alone(self, tmp_path, monkeypatch):
        broken = "mine\n" + AGENTS_BEGIN + " -->\nhalf\n"
        write_verbatim(tmp_path / "AGENTS.md", broken)
        assert _run_bootstrap(tmp_path, monkeypatch) == 0
        assert read_verbatim(tmp_path / "AGENTS.md") == broken

    def test_a_directory_named_agents_md_is_left_alone(self, tmp_path, monkeypatch):
        (tmp_path / "AGENTS.md").mkdir()
        assert _run_bootstrap(tmp_path, monkeypatch) == 0
        assert _finished(tmp_path)

    def test_the_plugin_route_writes_it_too(self, tmp_path, monkeypatch):
        _run_bootstrap(tmp_path, monkeypatch, project_only=True)
        assert AGENTS_BEGIN in read_verbatim(tmp_path / "AGENTS.md")

    def test_dry_run_writes_nothing(self, tmp_path, monkeypatch):
        write_verbatim(tmp_path / "AGENTS.md", self.MINE_TOP)
        _run_bootstrap(tmp_path, monkeypatch, dry_run=True)
        assert read_verbatim(tmp_path / "AGENTS.md") == self.MINE_TOP


class TestAgentsMdRemoval:
    def test_opting_out_takes_the_block_out_and_keeps_yours(self, tmp_path, monkeypatch):
        mine = "# My agents\n\nUse tabs.\n"
        write_verbatim(tmp_path / "AGENTS.md", mine)
        _run_bootstrap(tmp_path, monkeypatch)
        with_ours = read_verbatim(tmp_path / "AGENTS.md")
        _run_bootstrap(tmp_path, monkeypatch, agents_md=False)
        assert read_verbatim(tmp_path / "AGENTS.md") == mine
        assert with_ours in [read_verbatim(b) for b in _agents_md_backups(tmp_path)]

    def test_a_file_that_held_only_our_block_goes(self, tmp_path, monkeypatch):
        _run_bootstrap(tmp_path, monkeypatch)
        _run_bootstrap(tmp_path, monkeypatch, agents_md=False)
        assert not (tmp_path / "AGENTS.md").exists()
        assert _agents_md_backups(tmp_path)

    def test_opting_out_without_a_file_creates_none(self, tmp_path, monkeypatch):
        _run_bootstrap(tmp_path, monkeypatch, agents_md=False)
        assert not (tmp_path / "AGENTS.md").exists()

    def test_a_later_plain_upgrade_keeps_it_out(self, tmp_path, monkeypatch):
        _run_bootstrap(tmp_path, monkeypatch)
        _run_bootstrap(tmp_path, monkeypatch, agents_md=False)
        _run_bootstrap(tmp_path, monkeypatch, upgrade=True)
        assert not (tmp_path / "AGENTS.md").exists()
        assert load_manifest(tmp_path)["agents_md"] is False

    def test_opting_back_in_brings_it_back_for_good(self, tmp_path, monkeypatch):
        _run_bootstrap(tmp_path, monkeypatch, agents_md=False)
        _run_bootstrap(tmp_path, monkeypatch, agents_md=True)
        assert AGENTS_BEGIN in read_verbatim(tmp_path / "AGENTS.md")
        (tmp_path / "AGENTS.md").unlink()
        _run_bootstrap(tmp_path, monkeypatch, upgrade=True)
        assert AGENTS_BEGIN in read_verbatim(tmp_path / "AGENTS.md")

    @pytest.mark.parametrize("flag, kept", [(False, False), (True, True), (None, True)])
    def test_batch_upgrade_passes_the_choice_on(self, tmp_path, monkeypatch, flag, kept):
        child = tmp_path / "proj"
        (child / ".beads").mkdir(parents=True)
        _run_bootstrap(child, monkeypatch)
        assert bootstrap.run_batch_upgrade(tmp_path, True, "en", False, False,
                                           agents_md=flag) == 0
        assert (child / "AGENTS.md").exists() == kept

    @pytest.mark.parametrize("argv, expected", [
        ([], None), (["--no-agents-md"], False), (["--agents-md"], True)])
    def test_all_takes_the_flag_from_the_command_line(self, tmp_path, monkeypatch,
                                                      argv, expected):
        seen = {}
        monkeypatch.setattr(bootstrap, "run_batch_upgrade",
                            lambda **kw: seen.update(kw) or 0)
        monkeypatch.setattr(bootstrap, "setup_shared_memory", lambda *a, **kw: 0)
        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--all", str(tmp_path)] + argv)
        with pytest.raises(SystemExit):
            bootstrap.main()
        assert seen["agents_md"] is expected


class TestAgentsMdSymlink:
    """An AGENTS.md that links elsewhere - often to CLAUDE.md - is not ours to
    write through: the edit would land in the file it points at. Mocked,
    because creating a real link on Windows needs a privilege (WinError 1314)."""
    MINE = "pretend this is CLAUDE.md\n"

    def test_a_linked_agents_md_is_left_alone(self, tmp_path, monkeypatch, capsys):
        write_verbatim(tmp_path / "AGENTS.md", self.MINE)
        real = Path.is_symlink
        monkeypatch.setattr(Path, "is_symlink",
                            lambda self: self.name == "AGENTS.md" or real(self))
        for wanted in (True, False):
            bootstrap.setup_agents_md(tmp_path, "en", False, wanted=wanted)
            assert read_verbatim(tmp_path / "AGENTS.md") == self.MINE
        out = capsys.readouterr().out
        assert out.count("AGENTS.md (kept — it is a link") == 2
        assert not _agents_md_backups(tmp_path)


class TestMarkedBlockHelpers:
    """One copy of the marker machinery serves every marked block."""
    B, E = bootstrap._AGENTS_BEGIN_RE, bootstrap._AGENTS_END_RE
    BLOCK = AGENTS_BEGIN + " -->\nours\n" + AGENTS_END

    def test_with_block_appends_then_replaces(self):
        once = bootstrap.with_block("mine\n", self.BLOCK, self.B, self.E)
        assert once == "mine\n\n" + self.BLOCK + "\n"
        newer = self.BLOCK.replace("ours", "newer")
        assert bootstrap.with_block(once, newer, self.B, self.E) == "mine\n\n" + newer + "\n"

    def test_without_block_restores_the_file(self):
        once = bootstrap.with_block("mine\n", self.BLOCK, self.B, self.E)
        assert bootstrap.without_block(once, self.B, self.E) == "mine\n"
        assert bootstrap.without_block(self.BLOCK + "\n", self.B, self.E) == ""
        assert bootstrap.without_block("mine\n", self.B, self.E) == "mine\n"
        assert bootstrap.without_block(AGENTS_BEGIN + " -->\n", self.B, self.E) is None


# ============================================================================
# Tracker registry
# ============================================================================
# bootstrap knows trackers only through TRACKERS: what each one installs and
# which steps it runs. With beads the result must stay what it was before the
# registry existed, byte for byte — an upgrade compares our CLAUDE.md block to
# the fingerprint it recorded, and a different assembly reads as a user edit.

# The assembled CLAUDE.md (LF endings), with beads and with YouTrack for the
# project DEMO. Change a hash on purpose, together with the wording.
CLAUDE_MD_SHA256 = {
    "en": "5fd7045492d1a6731232996e3e6f40f5434edcf9911c95907d2a1d30318def5b",
    "ru": "83fca1b58e672f9e4952c28d23fe7b4642bbd7ceda808d01a5231ee72227398f",
}
YOUTRACK_CLAUDE_MD_SHA256 = {
    "en": "a5990b6d595b8efdc44fac3f4180c307c4de3c7ba8ebd90bf5cc43c3e7605840",
    "ru": "fed99deee32174b8a145d87178789e183a184a5525b9bc12bf9c0839c6b200ed",
}


def _protocol_json(project_dir):
    return json.loads((project_dir / ".claude" / "protocol.json").read_text(encoding="utf-8"))


class TestTrackerRegistry:
    BEADS = bootstrap.TRACKERS["beads"]

    def test_beads_is_the_default(self):
        assert bootstrap.DEFAULT_TRACKER == "beads"
        assert bootstrap.DEFAULT_TRACKER in bootstrap.TRACKERS

    @pytest.mark.parametrize("lang", ["en", "ru"])
    def test_the_assembled_claude_md_is_unchanged(self, lang):
        text = bootstrap._lf(bootstrap.claude_md_template(lang, self.BEADS))
        assert content_sha256(text) == "sha256:" + CLAUDE_MD_SHA256[lang]

    @pytest.mark.parametrize("lang", ["en", "ru"])
    def test_the_assembled_youtrack_claude_md_is_unchanged(self, lang):
        tracker = bootstrap.YoutrackTracker("https://youtrack.example", "DEMO")
        text = bootstrap._lf(bootstrap.claude_md_template(lang, tracker))
        assert content_sha256(text) == "sha256:" + YOUTRACK_CLAUDE_MD_SHA256[lang]

    @pytest.mark.parametrize("name", ["CLAUDE.md", "CLAUDE-ru.md"])
    def test_the_claude_md_shell_names_no_tracker_command(self, name):
        """The tracker's commands come from its section; the shell keeps a slot."""
        text = read_verbatim(TEMPLATES_DIR / name)
        assert bootstrap.TRACKER_SLOT in text
        assert "bd " not in text

    @pytest.mark.parametrize("lang", ["en", "ru"])
    def test_every_file_the_entry_names_ships(self, lang):
        for part in ("rule", "executor", "claude_md_section"):
            assert _tracker_doc("beads", part, lang)
        assert (TEMPLATES_DIR / "hooks" / self.BEADS.hook).is_file()
        assert (TEMPLATES_DIR / "hooks" / bootstrap.TRACKERS["youtrack"].hook).is_file()

    def test_the_shared_rules_hold_no_tracker_rule(self):
        for rules_dir in (RULES_EN, RULES_RU):
            assert not (rules_dir / self.BEADS.rule).exists()

    def test_a_project_without_settings_uses_the_default(self, tmp_path):
        assert bootstrap.project_tracker(tmp_path) == "beads"

    def test_the_settings_file_names_the_tracker(self, tmp_path):
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "protocol.json").write_text('{"tracker": "other"}', encoding="utf-8")
        assert bootstrap.project_tracker(tmp_path) == "other"

    def test_install_records_the_tracker(self, tmp_path, monkeypatch):
        _stub_heavy_steps(monkeypatch)
        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False,
        )
        assert _protocol_json(tmp_path) == {"tracker": "beads"}

    def test_other_settings_in_the_file_survive(self, tmp_path, monkeypatch):
        _stub_heavy_steps(monkeypatch)
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "protocol.json").write_text(
            '{"tracker": "beads", "x": 1}', encoding="utf-8")
        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False,
        )
        assert _protocol_json(tmp_path) == {"tracker": "beads", "x": 1}

    def test_a_dry_run_writes_no_settings(self, tmp_path, monkeypatch):
        _stub_heavy_steps(monkeypatch)
        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=True,
        )
        assert not (tmp_path / ".claude" / "protocol.json").exists()

    def test_an_unknown_tracker_stops_the_run(self, tmp_path, monkeypatch, capsys):
        _stub_heavy_steps(monkeypatch)
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "protocol.json").write_text('{"tracker": "nope"}', encoding="utf-8")
        code = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False,
        )
        assert code == 1
        assert "nope" in capsys.readouterr().out

    def test_the_run_prepares_the_tracker_through_the_registry(self, tmp_path, monkeypatch):
        calls = []
        monkeypatch.setattr(bootstrap, "install_beads",
                            lambda pd, dry_run, install_bd, lang: calls.append((pd, dry_run, install_bd, lang)) or False)
        code = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False, install_bd=True,
        )
        assert code == 1
        assert calls == [(tmp_path, False, True, "en")]

    def test_the_rule_is_installed_where_it_always_was(self, tmp_path):
        installer = _installer(tmp_path)
        copy_rules_and_skills(False, "ru", installer, with_skills=False)
        installed = (tmp_path / ".claude" / "rules" / "beads-workflow.md").read_bytes()
        assert installed == _tracker_doc("beads", "rule", "ru").encode("utf-8")

    def test_the_executor_goes_beside_the_rules_not_into_them(self, tmp_path):
        """Out of .claude/rules/, Claude Code does not load it by itself."""
        installer = _installer(tmp_path)
        copy_rules_and_skills(False, "ru", installer, with_skills=False)
        installed = (tmp_path / ".claude" / "executor.md").read_bytes()
        assert installed == _tracker_doc("beads", "executor", "ru").encode("utf-8")
        assert not (tmp_path / ".claude" / "rules" / "executor.md").exists()
        assert "executor.md" in installer.manifest["files"]


# ============================================================================
# Tracker templates: a common template plus the tracker's pieces
# ============================================================================

FAKE_TRACKER = SimpleNamespace(name="fake")


def _template_tree(tmp_path, monkeypatch, files):
    """templates/trackers under tmp_path, files given as {relative path: text}."""
    root = tmp_path / "trackers"
    for rel, text in files.items():
        write_verbatim(root / rel, text)
    monkeypatch.setattr(bootstrap, "TRACKERS_DIR", root)


def _assemble(tmp_path, monkeypatch, common, pieces, lang="en"):
    _template_tree(tmp_path, monkeypatch, {"common/en/doc.md": common,
                                           "fake/en/rule.md": pieces})
    return bootstrap.tracker_text(FAKE_TRACKER, "rule.md", "doc.md", lang)


class TestTrackerPieces:
    def test_pieces_are_split_on_their_headers(self):
        text = "<!-- piece: a -->\none\n<!-- piece: b -->\ntwo\nlines\n"
        assert bootstrap.parse_pieces(text, "x.md") == {"a": "one\n", "b": "two\nlines\n"}

    def test_the_last_piece_runs_to_the_end_of_the_file(self):
        assert bootstrap.parse_pieces("<!-- piece: a -->\nend", "x.md") == {"a": "end"}

    def test_crlf_pieces_keep_their_line_endings(self):
        text = "<!-- piece: a -->\r\none\r\n<!-- piece: b -->\r\ntwo\r\n"
        assert bootstrap.parse_pieces(text, "x.md") == {"a": "one\r\n", "b": "two\r\n"}

    def test_text_before_the_first_header_is_an_error(self):
        with pytest.raises(bootstrap.TemplateError, match="x.md"):
            bootstrap.parse_pieces("stray\n<!-- piece: a -->\none\n", "x.md")

    def test_a_repeated_piece_name_is_an_error(self):
        text = "<!-- piece: a -->\none\n<!-- piece: a -->\ntwo\n"
        with pytest.raises(bootstrap.TemplateError, match=r"x\.md.*\ba\b"):
            bootstrap.parse_pieces(text, "x.md")

    def test_a_slot_inside_a_line_takes_the_piece_without_its_newline(self, tmp_path, monkeypatch):
        text = _assemble(tmp_path, monkeypatch, "Run {{cmd}} now.\n",
                         "<!-- piece: cmd -->\n`bd ready`\n")
        assert text == "Run `bd ready` now.\n"

    def test_a_slot_on_its_own_line_takes_a_block(self, tmp_path, monkeypatch):
        text = _assemble(tmp_path, monkeypatch, "Top\n{{steps}}\nBottom\n",
                         "<!-- piece: steps -->\n1. one\n2. two\n")
        assert text == "Top\n1. one\n2. two\nBottom\n"

    def test_a_line_holding_only_an_empty_piece_goes(self, tmp_path, monkeypatch):
        text = _assemble(tmp_path, monkeypatch, "Top\n{{extra}}\nBottom {{tail}}.\n",
                         "<!-- piece: extra -->\n<!-- piece: tail -->\n\n")
        assert text == "Top\nBottom .\n"

    def test_a_line_of_only_spaces_and_an_empty_slot_goes(self, tmp_path, monkeypatch):
        text = _assemble(tmp_path, monkeypatch, "Top\n  {{extra}} \n\t{{more}}\nBottom\n",
                         "<!-- piece: extra -->\n<!-- piece: more -->\n")
        assert text == "Top\nBottom\n"

    def test_an_indented_slot_with_a_piece_keeps_its_line(self, tmp_path, monkeypatch):
        text = _assemble(tmp_path, monkeypatch, "Top\n  {{a}}\nBottom\n",
                         "<!-- piece: a -->\n- item\n")
        assert text == "Top\n  - item\nBottom\n"

    def test_an_empty_last_piece_without_a_newline_is_empty(self, tmp_path, monkeypatch):
        pieces = "<!-- piece: a -->\nx\n<!-- piece: b -->"
        assert bootstrap.parse_pieces(pieces, "x.md") == {"a": "x\n", "b": ""}
        assert _assemble(tmp_path, monkeypatch, "{{a}}\n{{b}}\nEnd\n", pieces) == "x\nEnd\n"

    def test_one_slot_twice_is_filled_both_times(self, tmp_path, monkeypatch):
        text = _assemble(tmp_path, monkeypatch, "{{a}} and {{a}}\n{{e}}\nX {{e}}.\n{{e}}\n",
                         "<!-- piece: a -->\nv\n<!-- piece: e -->\n")
        assert text == "v and v\nX .\n"

    def test_crlf_files_assemble_byte_for_byte(self, tmp_path, monkeypatch):
        text = _assemble(tmp_path, monkeypatch, "A\r\n{{b}}\r\nC {{d}}\r\n",
                         "<!-- piece: b -->\r\nB1\r\nB2\r\n<!-- piece: d -->\r\nD\r\n")
        assert text == "A\r\nB1\r\nB2\r\nC D\r\n"

    def test_a_slot_without_a_piece_is_an_error(self, tmp_path, monkeypatch):
        with pytest.raises(bootstrap.TemplateError, match=r"rule\.md.*\bmissing\b"):
            _assemble(tmp_path, monkeypatch, "{{missing}}\n", "<!-- piece: other -->\nx\n")

    def test_a_piece_without_a_slot_is_an_error(self, tmp_path, monkeypatch):
        with pytest.raises(bootstrap.TemplateError, match=r"rule\.md.*\bspare\b"):
            _assemble(tmp_path, monkeypatch, "{{a}}\n",
                      "<!-- piece: a -->\nx\n<!-- piece: spare -->\ny\n")

    def test_a_common_template_without_pieces_is_an_error(self, tmp_path, monkeypatch):
        _template_tree(tmp_path, monkeypatch, {"common/en/doc.md": "{{a}}\n"})
        with pytest.raises(bootstrap.TemplateError, match=r"rule\.md"):
            bootstrap.tracker_text(FAKE_TRACKER, "rule.md", "doc.md", "en")

    def test_untranslated_files_fall_back_to_english(self, tmp_path, monkeypatch):
        _template_tree(tmp_path, monkeypatch, {
            "common/en/doc.md": "en {{a}}\n",
            "fake/en/rule.md": "<!-- piece: a -->\nen piece\n",
            "fake/ru/rule.md": "<!-- piece: a -->\nru piece\n"})
        assert bootstrap.tracker_text(FAKE_TRACKER, "rule.md", "doc.md", "ru") == "en ru piece\n"
        write_verbatim(tmp_path / "trackers" / "common" / "ru" / "doc.md", "ru {{a}}\n")
        (tmp_path / "trackers" / "fake" / "ru" / "rule.md").unlink()
        assert bootstrap.tracker_text(FAKE_TRACKER, "rule.md", "doc.md", "ru") == "ru en piece\n"

    def test_without_a_common_template_the_tracker_file_is_whole(self, tmp_path, monkeypatch):
        whole = "Whole {{not a slot}}\r\n<!-- piece: kept -->\n"
        _template_tree(tmp_path, monkeypatch, {"fake/en/rule.md": whole})
        assert bootstrap.tracker_text(FAKE_TRACKER, "rule.md", "doc.md", "en") == whole

    def test_a_missing_document_is_none(self, tmp_path, monkeypatch):
        _template_tree(tmp_path, monkeypatch, {})
        assert bootstrap.tracker_text(FAKE_TRACKER, "rule.md", "doc.md", "en") is None

    @pytest.mark.parametrize("tracker", sorted(bootstrap.TRACKERS))
    @pytest.mark.parametrize("lang", ["en", "ru"])
    def test_every_shipped_slot_is_filled(self, tracker, lang):
        """Each document with a common template assembles with nothing left
        over; one without it is the tracker's whole file and is not checked."""
        entry = bootstrap.TRACKERS[tracker]
        for part, doc in (("rule", entry.rule_doc), ("executor", entry.executor_doc),
                          ("claude_md_section", entry.claude_md_doc)):
            if not bootstrap.common_template(doc, lang).exists():
                continue
            text = _tracker_doc(tracker, part, lang)
            assert "{{" not in text and "<!-- piece:" not in text, f"{tracker}/{lang}/{doc}"
            bare_lf = text.replace("\r\n", "").count("\n")
            assert not ("\r\n" in text and bare_lf), f"{tracker}/{lang}/{doc}: CRLF mixed with LF"

    def test_the_entries_name_their_common_documents(self):
        for entry in bootstrap.TRACKERS.values():
            assert (entry.rule_doc, entry.executor_doc, entry.claude_md_doc) == (
                "workflow.md", "executor.md", "CLAUDE-section.md")


# ============================================================================
# Tracker choice: beads or YouTrack
# ============================================================================

YT = {"tracker": "youtrack", "url": "https://yt.example", "project": "DEMO"}


def _run_yt(tmp_path, monkeypatch, tracker=YT, ask=True, upgrade=False,
            dry_run=False):
    """A real run with the rules and CLAUDE.md; bd must never be touched."""
    monkeypatch.setattr(bootstrap, "install_beads", _explode)
    monkeypatch.setattr(bootstrap, "run_bd_doctor", _explode)
    monkeypatch.setattr(bootstrap, "copy_agents", lambda *a, **kw: [])
    monkeypatch.setattr(bootstrap, "copy_hooks", lambda *a, **kw: None)
    monkeypatch.setattr(bootstrap, "_claude_config_dir", lambda: tmp_path / "cfg")
    monkeypatch.setattr(bootstrap, "_claude_user_json", lambda: tmp_path / "home.json")
    return bootstrap.bootstrap_project(
        project_dir=tmp_path / "p", project_name="Demo", with_rules=False,
        lang="en", force=False, upgrade=upgrade, dry_run=dry_run,
        tracker_flag=tracker, ask_tracker=ask,
    )


class TestTrackerChoice:
    @pytest.mark.parametrize("lang", ["en", "ru"])
    def test_youtrack_ships_what_its_entry_names(self, lang):
        yt = bootstrap.TRACKERS["youtrack"]
        for part in ("rule", "executor", "claude_md_section"):
            assert _tracker_doc("youtrack", part, lang)

    def test_youtrack_installs_its_rule_and_settings_without_bd(self, tmp_path, monkeypatch):
        assert _run_yt(tmp_path, monkeypatch) == 0
        p = tmp_path / "p"
        rule = (p / ".claude" / "rules" / "youtrack-workflow.md").read_text(encoding="utf-8")
        assert "DEMO" in rule and "{YOUTRACK_PROJECT}" not in rule
        executor = (p / ".claude" / "executor.md").read_text(encoding="utf-8")
        assert "TASK {ID} COMPLETE" in executor and "DEMO-123" in executor
        assert not (p / ".claude" / "rules" / "beads-workflow.md").exists()
        claude_md = (p / "CLAUDE.md").read_text(encoding="utf-8")
        assert "DEMO" in claude_md and "{YOUTRACK_PROJECT}" not in claude_md
        assert not (p / ".beads").exists()
        assert _protocol_json(p) == {"tracker": "youtrack", "youtrack": {
            "url": "https://yt.example", "project": "DEMO"}}

    def test_the_question_picks_youtrack(self, tmp_path, monkeypatch):
        answers = iter(["2", "https://yt.example", "DEMO"])
        monkeypatch.setattr("builtins.input", lambda *_: next(answers))
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        assert _run_yt(tmp_path, monkeypatch, tracker=None) == 0
        assert _protocol_json(tmp_path / "p")["tracker"] == "youtrack"

    def test_enter_keeps_beads(self, tmp_path, monkeypatch):
        monkeypatch.setattr("builtins.input", lambda *_: "")
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        _stub_external(monkeypatch)
        code = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False)
        assert code == 0
        assert _protocol_json(tmp_path) == {"tracker": "beads"}

    def test_nobody_to_ask_means_beads_and_no_question(self, tmp_path, monkeypatch):
        monkeypatch.setattr("builtins.input", _explode)
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: False)
        _stub_heavy_steps(monkeypatch)
        bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False)
        assert _protocol_json(tmp_path) == {"tracker": "beads"}

    def test_a_chosen_tracker_is_not_asked_again(self, tmp_path, monkeypatch):
        assert _run_yt(tmp_path, monkeypatch) == 0
        monkeypatch.setattr("builtins.input", _explode)
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        assert _run_yt(tmp_path, monkeypatch, tracker=None) == 0
        assert _protocol_json(tmp_path / "p")["youtrack"]["project"] == "DEMO"

    def test_youtrack_without_a_project_stops_when_nobody_can_answer(
            self, tmp_path, monkeypatch, capsys):
        code = _run_yt(tmp_path, monkeypatch, tracker={"tracker": "youtrack"}, ask=False)
        assert code == 1
        assert "--youtrack-project" in capsys.readouterr().out
        assert not (tmp_path / "p" / ".claude" / "protocol.json").exists()

    def test_the_token_never_reaches_a_file(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("YOUTRACK_TOKEN", "perm:s3cr3t-token-value")
        assert _run_yt(tmp_path, monkeypatch) == 0
        assert "s3cr3t" not in capsys.readouterr().out
        for f in tmp_path.rglob("*"):
            if f.is_file():
                assert b"s3cr3t" not in f.read_bytes(), f

    def test_missing_token_and_server_say_how(self, tmp_path, monkeypatch, capsys):
        monkeypatch.delenv("YOUTRACK_TOKEN", raising=False)
        _run_yt(tmp_path, monkeypatch)
        out = capsys.readouterr().out
        assert "YOUTRACK_TOKEN" in out
        assert "claude mcp add" in out and "https://yt.example/mcp" in out

    def test_a_connected_server_is_found(self, tmp_path, monkeypatch, capsys):
        (tmp_path / "p").mkdir()
        (tmp_path / "p" / ".mcp.json").write_text(
            '{"mcpServers": {"youtrack": {"url": "x"}}}', encoding="utf-8")
        _run_yt(tmp_path, monkeypatch)
        assert "claude mcp add" not in capsys.readouterr().out

    def test_switching_from_beads_takes_its_rule_away_and_keeps_beads_db(
            self, tmp_path, monkeypatch):
        _stub_external(monkeypatch)
        p = tmp_path / "p"
        bootstrap.bootstrap_project(
            project_dir=p, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False)
        (p / ".beads").mkdir()
        (p / ".beads" / "issues.jsonl").write_text("x", encoding="utf-8")
        assert (p / ".claude" / "rules" / "beads-workflow.md").exists()

        assert _run_yt(tmp_path, monkeypatch) == 0
        assert not (p / ".claude" / "rules" / "beads-workflow.md").exists()
        assert (p / ".beads" / "issues.jsonl").read_text(encoding="utf-8") == "x"
        backups = list((p / ".claude" / ".upgrades").rglob("beads-workflow.md"))
        assert backups, "the removed rule must be backed up"
        assert "rules/beads-workflow.md" not in load_manifest(p)["files"]

    def test_batch_upgrade_finds_youtrack_projects(self, tmp_path, monkeypatch):
        proj = tmp_path / "proj" / ".claude"
        proj.mkdir(parents=True)
        (proj / "protocol.json").write_text(json.dumps(
            {"tracker": "youtrack", "youtrack": {"url": "u", "project": "DEMO"}}),
            encoding="utf-8")
        seen = []
        monkeypatch.setattr(bootstrap, "bootstrap_project",
                            lambda **kw: seen.append(kw["project_dir"].name) or 0)
        bootstrap.run_batch_upgrade(tmp_path, False, "en", False, False)
        assert seen == ["proj"]

    def test_a_settings_write_failure_names_the_settings_not_the_manifest(
            self, tmp_path, monkeypatch, capsys):
        _stub_heavy_steps(monkeypatch)

        def boom(*a, **kw):
            raise OSError(13, "denied")
        monkeypatch.setattr(bootstrap, "save_project_tracker", boom)
        code = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False)
        out = capsys.readouterr().out
        assert code == 1
        assert "protocol.json" in out and ".manifest.json" not in out
        assert (tmp_path / ".claude" / ".manifest.json").exists()

    def test_switching_back_to_beads_takes_the_youtrack_rule_away(
            self, tmp_path, monkeypatch):
        assert _run_yt(tmp_path, monkeypatch) == 0
        p = tmp_path / "p"
        _stub_external(monkeypatch)
        code = bootstrap.bootstrap_project(
            project_dir=p, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False,
            tracker_flag={"tracker": "beads"}, ask_tracker=False)
        assert code == 0
        assert not (p / ".claude" / "rules" / "youtrack-workflow.md").exists()
        assert (p / ".claude" / "rules" / "beads-workflow.md").exists()
        assert list((p / ".claude" / ".upgrades").rglob("youtrack-workflow.md"))
        assert _protocol_json(p)["tracker"] == "beads"
        # Same name for both trackers: the switch replaces it, never removes it.
        assert "BEAD {BEAD_ID} COMPLETE" in (p / ".claude" / "executor.md").read_text(encoding="utf-8")

    def test_a_dry_run_switch_writes_nothing(self, tmp_path, monkeypatch):
        _stub_external(monkeypatch)
        p = tmp_path / "p"
        bootstrap.bootstrap_project(
            project_dir=p, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False)
        before = {f: f.read_bytes() for f in p.rglob("*") if f.is_file()}
        assert _run_yt(tmp_path, monkeypatch, dry_run=True) == 0
        after = {f: f.read_bytes() for f in p.rglob("*") if f.is_file()}
        assert after == before

    @pytest.mark.parametrize("lang, question", [
        ("en", "The project already has the task tracker beads. "
               "Keep it or replace it with another?"),
        ("ru", "В проекте найден трекер beads. Оставляем его или заменим на другой?"),
    ])
    def test_a_found_tracker_is_asked_about_and_enter_keeps_it(
            self, tmp_path, monkeypatch, capsys, lang, question):
        (tmp_path / ".beads").mkdir()
        asked = []
        monkeypatch.setattr("builtins.input", lambda *_: asked.append(1) or "")
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        _stub_heavy_steps(monkeypatch)
        code = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang=lang, force=False, upgrade=False, dry_run=False)
        assert code == 0
        assert len(asked) == 1
        assert question in capsys.readouterr().out
        assert _protocol_json(tmp_path) == {"tracker": "beads"}

    def test_a_found_tracker_can_be_replaced(self, tmp_path, monkeypatch):
        (tmp_path / "p" / ".beads").mkdir(parents=True)
        answers = iter(["2", "2", "https://yt.example", "DEMO"])
        monkeypatch.setattr("builtins.input", lambda *_: next(answers))
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        assert _run_yt(tmp_path, monkeypatch, tracker=None) == 0
        assert _protocol_json(tmp_path / "p") == {"tracker": "youtrack", "youtrack": {
            "url": "https://yt.example", "project": "DEMO"}}
        assert (tmp_path / "p" / ".beads").is_dir()

    def test_a_found_tracker_is_kept_and_recorded_when_nobody_can_answer(
            self, tmp_path, monkeypatch):
        (tmp_path / ".beads").mkdir()
        monkeypatch.setattr("builtins.input", _explode)
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: False)
        _stub_heavy_steps(monkeypatch)
        code = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False)
        assert code == 0
        assert _protocol_json(tmp_path) == {"tracker": "beads"}

    def test_a_recorded_tracker_is_not_asked_about(self, tmp_path, monkeypatch):
        (tmp_path / ".beads").mkdir()
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "protocol.json").write_text(
            '{"tracker": "beads"}', encoding="utf-8")
        monkeypatch.setattr("builtins.input", _explode)
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        _stub_heavy_steps(monkeypatch)
        code = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False)
        assert code == 0
        assert _protocol_json(tmp_path) == {"tracker": "beads"}

    def test_youtrack_flags_on_a_beads_project_are_an_error(
            self, tmp_path, monkeypatch, capsys):
        _stub_heavy_steps(monkeypatch)
        code = bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False,
            tracker_flag={"project": "DEMO"}, ask_tracker=False)
        assert code == 1
        assert "--tracker youtrack" in capsys.readouterr().out
        assert not (tmp_path / ".claude" / "protocol.json").exists()

    def test_youtrack_flags_update_a_youtrack_project(self, tmp_path, monkeypatch):
        assert _run_yt(tmp_path, monkeypatch) == 0
        assert _run_yt(tmp_path, monkeypatch, tracker={"project": "NEW"}) == 0
        assert _protocol_json(tmp_path / "p")["youtrack"]["project"] == "NEW"

    @pytest.mark.parametrize("flag", [["--tracker", "beads"],
                                      ["--youtrack-project", "DEMO"]])
    def test_tracker_flags_with_all_are_refused(self, tmp_path, monkeypatch, flag):
        monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--all", str(tmp_path)] + flag)
        monkeypatch.setattr(bootstrap, "run_batch_upgrade", _explode)
        with pytest.raises(SystemExit) as e:
            bootstrap.main()
        assert e.value.code == 2

    def test_an_upgrade_checks_the_token_once(self, tmp_path, monkeypatch, capsys):
        monkeypatch.delenv("YOUTRACK_TOKEN", raising=False)
        assert _run_yt(tmp_path, monkeypatch) == 0
        capsys.readouterr()
        assert _run_yt(tmp_path, monkeypatch, upgrade=True) == 0
        out = capsys.readouterr().out
        assert out.count("YOUTRACK_TOKEN is not set") == 1
        assert out.count("claude mcp add") == 1

    def test_the_mcp_hint_has_a_powershell_line(self, tmp_path, monkeypatch, capsys):
        monkeypatch.delenv("YOUTRACK_TOKEN", raising=False)
        _run_yt(tmp_path, monkeypatch)
        out = capsys.readouterr().out
        assert "$env:YOUTRACK_TOKEN" in out
        assert "Bootstrapping beads" not in out



# The questions of a first install at a terminal: language first, then the
# tracker and shared memory in that language.

def _first_install(tmp_path, monkeypatch, argv=(), answers=(), person=True):
    """main() on an empty project; (prompts asked, lang installed, lang for shared memory)."""
    queue, asked, seen = list(answers), [], {}

    def fake_input(prompt=""):
        asked.append(prompt)
        return queue.pop(0) if queue else ""

    def record_lang(with_rules, lang, installer, **kwargs):
        seen.setdefault("lang", lang)

    _stub_heavy_steps(monkeypatch)
    monkeypatch.setattr(bootstrap, "copy_rules_and_skills", record_lang)
    monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: person)
    monkeypatch.setattr("builtins.input", fake_input if person else _explode)
    monkeypatch.setattr(bootstrap, "setup_shared_memory",
                        lambda flag, **kw: seen.setdefault("shared", kw) and 0)
    monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--project-dir", str(tmp_path),
                                      *argv])
    with pytest.raises(SystemExit) as exc:
        bootstrap.main()
    assert exc.value.code == 0
    return asked, seen.get("lang"), seen["shared"]["default_lang"]


class TestLanguageQuestion:
    def test_asked_first_and_the_answer_is_installed(self, tmp_path, monkeypatch, capsys):
        asked, lang, shared = _first_install(tmp_path, monkeypatch, answers=["2"])
        assert "1-2" in asked[0] and "English" in asked[0]
        assert lang == "ru" and shared == "ru"
        assert load_manifest(tmp_path)["lang"] == "ru"
        out = capsys.readouterr().out
        assert "Трекер задач" in out
        assert out.index("Русский") < out.index("Трекер задач")

    def test_enter_means_english(self, tmp_path, monkeypatch, capsys):
        asked, lang, _ = _first_install(tmp_path, monkeypatch, answers=[""])
        assert lang == "en"
        assert "Task tracker" in capsys.readouterr().out

    def test_nobody_to_ask_means_english(self, tmp_path, monkeypatch):
        _, lang, _ = _first_install(tmp_path, monkeypatch, person=False)
        assert lang == "en"

    def test_the_flag_is_the_answer(self, tmp_path, monkeypatch):
        asked, lang, _ = _first_install(tmp_path, monkeypatch, argv=["--lang", "ru"],
                                        answers=[""])
        assert lang == "ru"
        assert not any("English" in p for p in asked)

    def test_not_asked_on_a_second_install(self, tmp_path, monkeypatch):
        save_manifest(tmp_path, {"version": "3.5.0", "files": {}})
        asked, lang, _ = _first_install(tmp_path, monkeypatch, answers=[""] * 5)
        assert lang == "en"
        assert not any("English" in p for p in asked)


class TestQuestionsExplainThemselves:
    @pytest.mark.parametrize("lang, words", [
        ("en", ["Task tracker", "beads", "in the repository", "YouTrack", "YOUTRACK_TOKEN"]),
        ("ru", ["Трекер задач", "beads", "в самом репозитории", "YouTrack", "YOUTRACK_TOKEN"]),
    ])
    def test_tracker(self, monkeypatch, capsys, lang, words):
        asked = _answers(monkeypatch, "")
        assert bootstrap._ask_tracker(lang) == {"tracker": "beads"}
        out = capsys.readouterr().out
        assert all(w in out for w in words)
        assert "1-2" in asked[0]

    @pytest.mark.parametrize("lang, words, prompt", [
        ("en", ["beads CLI (bd) not found", "We would install it with"], "Install it now? [y/N]"),
        ("ru", ["Программа beads (bd) не найдена", "Установим её через"], "Установить сейчас? [y/N]"),
    ])
    def test_install_bd(self, monkeypatch, capsys, lang, words, prompt):
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        asked = _answers(monkeypatch, "")
        assert bootstrap._ask_to_install_bd("npm", ["npm", "i", "-g", "x"], lang) is False
        out = capsys.readouterr().out
        assert all(w in out for w in words)
        assert prompt in asked[0]

    def test_install_bd_takes_a_russian_yes(self, monkeypatch):
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: True)
        _answers(monkeypatch, "да")
        assert bootstrap._ask_to_install_bd("npm", ["npm"], "ru") is True

    def test_install_bd_nobody_here_in_russian(self, monkeypatch, capsys):
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: False)
        assert bootstrap._ask_to_install_bd("npm", ["npm"], "ru") is False
        out = capsys.readouterr().out
        assert "--install-beads" in out and "ничего не устанавливаем" in out

    def test_install_beads_passes_the_language_down(self, tmp_path, monkeypatch, capsys):
        _Machine().install(monkeypatch, someone_is_here=False)
        assert bootstrap.install_beads(tmp_path, lang="ru") is False
        assert "Программа beads (bd) не найдена" in capsys.readouterr().out

    def test_tracker_youtrack_prompts_follow_the_language(self, monkeypatch):
        asked = _answers(monkeypatch, "2", "https://yt.example", "DEMO")
        assert bootstrap._ask_tracker("ru") == {
            "tracker": "youtrack", "url": "https://yt.example", "project": "DEMO"}
        assert "Адрес YouTrack" in asked[1] and "DEMO" in asked[2]

    @pytest.mark.parametrize("lang, words", [
        ("en", ["Project memory (.memory/)", "~/.claude/CLAUDE.md",
                "Asked once per machine", "Connect an existing repository",
                f"<your login>/{bootstrap.SHARED_MEMORY_REPO}", "gh",
                "no copy and no sync", "--shared-memory"]),
        ("ru", ["Память проекта (.memory/)", "~/.claude/CLAUDE.md",
                "один раз на компьютер", "Подключить существующий репозиторий",
                f"<логин>/{bootstrap.SHARED_MEMORY_REPO}", "gh",
                "без копии и синхронизации", "--shared-memory"]),
    ])
    def test_shared_memory(self, monkeypatch, capsys, lang, words):
        asked = _answers(monkeypatch, "4")
        assert bootstrap._ask_shared_memory(lang) == ("never", None)
        out = capsys.readouterr().out
        missing = [w for w in words if w not in out]
        assert missing == []
        assert "1-4" in asked[0]

    def test_shared_memory_question_follows_the_language(self, config, monkeypatch, capsys):
        _FakeTools(monkeypatch)
        _answers(monkeypatch, "")
        assert _setup(None, interactive=True, default_lang="ru") == 0
        assert "Общая память" in capsys.readouterr().out


class TestNextStepsNameTheSkill:
    @pytest.mark.parametrize("project_only, name", [
        (True, "Run /claude-protocol:project-discovery"),
        (False, "Run /project-discovery"),
    ])
    def test_skill_name(self, tmp_path, monkeypatch, capsys, project_only, name):
        monkeypatch.setattr("builtins.input", _explode)
        monkeypatch.setattr(bootstrap, "_stdin_is_a_person", lambda: False)
        _stub_heavy_steps(monkeypatch)
        assert bootstrap.bootstrap_project(
            project_dir=tmp_path, project_name="Demo", with_rules=False,
            lang="en", force=False, upgrade=False, dry_run=False,
            project_only=project_only) == 0
        assert name in capsys.readouterr().out
