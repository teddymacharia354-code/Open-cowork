from __future__ import annotations

import os
from pathlib import Path

import pytest

from tools import files
from tools._core import STATE, run_cmd


def test_shell_control_operators_are_blocked_before_execution(tmp_path, monkeypatch):
    marker = tmp_path / "should-not-exist"
    monkeypatch.setattr(STATE, "dry_run", False)
    res = run_cmd(f"echo safe; touch {marker}", tool="test", cwd=str(tmp_path), shell=True)
    assert not res["ok"]
    assert res.get("blocked")
    assert not marker.exists()


@pytest.mark.parametrize("command", [
    "echo $(touch /tmp/open-cowork-shell-injection)",
    "echo `touch /tmp/open-cowork-shell-injection`",
    "echo safe > /tmp/open-cowork-shell-injection",
])
def test_shell_substitution_and_redirection_are_blocked(command):
    res = run_cmd(command, tool="test", shell=True)
    assert not res["ok"]
    assert res.get("blocked")


def test_shell_input_executes_argv_without_a_shell(tmp_path, monkeypatch):
    import tools._core as core

    seen = {}
    class Completed:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def fake_run(argv, **kwargs):
        seen["argv"] = argv
        seen["shell"] = kwargs["shell"]
        return Completed()

    monkeypatch.setattr(core.subprocess, "run", fake_run)
    monkeypatch.setattr(STATE, "dry_run", False)
    res = run_cmd("printf 'hello world'", tool="test", cwd=str(tmp_path), shell=True)
    assert res["ok"]
    assert seen["argv"] == ["printf", "hello world"]
    assert seen["shell"] is False


def test_protected_path_check_blocks_system_descendants(tmp_path):
    assert files._protected(Path("/etc/ssh/sshd_config"))
    assert files._protected(Path("/usr/local/bin"))
    assert files._protected(Path("/"))


def test_home_project_paths_remain_writable():
    project_file = Path.home() / "open-cowork-project" / "README.md"
    assert files._protected(project_file) is None


def test_create_and_edit_refuse_protected_paths(monkeypatch):
    monkeypatch.setattr(STATE, "dry_run", False)
    created = files.create_file("/etc/open-cowork-test", "unsafe")
    edited = files.edit_file("/etc/hosts", content="unsafe")
    assert not created["ok"] and created.get("blocked")
    assert not edited["ok"] and edited.get("blocked")


def test_copy_and_move_refuse_protected_destinations(tmp_path):
    src = tmp_path / "safe.txt"
    src.write_text("safe")
    copied = files.copy_path(str(src), "/etc/open-cowork-copy")
    moved = files.move_path(str(src), "/etc/open-cowork-move")
    assert not copied["ok"] and copied.get("blocked")
    assert not moved["ok"] and moved.get("blocked")
    assert src.read_text() == "safe"


def test_symlink_into_protected_tree_is_blocked(tmp_path):
    link = tmp_path / "etc-link"
    try:
        link.symlink_to("/etc", target_is_directory=True)
    except OSError:
        pytest.skip("symlink creation unavailable")
    assert files._protected(link / "hosts")

def test_other_users_home_directories_are_protected():
    home = Path.home().resolve()
    other_home = Path("/home/other-user/.ssh/authorized_keys")
    if home == Path("/home/other-user"):
        pytest.skip("test path is the current user's home")
    assert files._protected(other_home)
