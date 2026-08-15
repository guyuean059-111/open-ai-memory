"""CLI smoke tests - exercise the real argument parser end to end."""

import os
import re

import pytest

from oaim.cli import main


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def _run(*argv):
        return main(list(argv))

    return _run


def _extract_id(out: str) -> str:
    match = re.search(r"stored \w+ memory (\w+)", out)
    assert match, f"no id in output: {out!r}"
    return match.group(1)


def test_init_then_stats(run):
    assert run("init") == 0
    assert run("stats") == 0


def test_add_recall_list_show_delete(run, capsys):
    run("init")
    assert run("add", "user prefers pnpm over npm", "--type", "preference", "--tags", "workflow,node") == 0
    first_id = _extract_id(capsys.readouterr().out)
    assert run("add", "api listens on 8080", "--namespace", "ops") == 0

    assert run("recall", "pnpm") == 0
    assert "prefers pnpm" in capsys.readouterr().out

    assert run("list") == 0
    assert "api listens" in capsys.readouterr().out

    assert run("show", first_id) == 0
    shown = capsys.readouterr().out
    assert "prefers pnpm" in shown
    assert "workflow" in shown  # tags shown

    assert run("delete", first_id) == 0
    assert run("stats") == 0
    assert "total" in capsys.readouterr().out


def test_export_import_roundtrip(run, tmp_path):
    run("init")
    run("add", "something durable", "--type", "fact")
    export_file = str(tmp_path / "memories.json")
    assert run("export", "--format", "json", "--out", export_file) == 0
    assert os.path.exists(export_file)

    assert run("import", export_file) == 0  # duplicates skipped
    assert run("stats") == 0


def test_empty_add_fails(run):
    run("init")
    assert run("add", "") != 0


def test_invalid_type_rejected(run, capsys):
    run("init")
    with pytest.raises(SystemExit):
        main(["add", "x", "--type", "bogus"])


def test_doctor(run, capsys):
    run("init")
    assert run("doctor") in (0, 1)
    assert "python" in capsys.readouterr().out


def test_agent_config_shell(run, capsys):
    assert run("agent-config", "shell") == 0
    assert "remember()" in capsys.readouterr().out


def test_unknown_command_fails():
    with pytest.raises(SystemExit):
        main(["frobnicate"])
