"""Issue #65: the datamgmtnode console command."""

import logging
import os
import subprocess
import sys
import tomllib
from pathlib import Path

from datamgmtnode import main

REPO = Path(__file__).resolve().parent.parent


def test_pyproject_registers_the_console_command():
    with open(REPO / "pyproject.toml", "rb") as f:
        pyproject = tomllib.load(f)
    assert pyproject["tool"]["poetry"]["scripts"]["datamgmtnode"] == "datamgmtnode.main:cli"


def test_help_exits_without_starting_a_node():
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    for key in ("PRIVATE_KEY", "API_KEY", "KEY_MASTER_PASSWORD", "BLOCKCHAIN_URL", "INITIAL_PEERS", "NODE_SIGNATURE"):
        env.pop(key, None)
    run = subprocess.run([sys.executable, "-m", "datamgmtnode.main", "--help"], cwd=str(REPO),
                         env=env, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    for option in ("--tui", "--no-dashboard", "--api-url"):
        assert option in run.stdout


def test_cli_reports_a_keyboard_interrupt(monkeypatch, caplog):
    def interrupted(coro):
        coro.close()
        raise KeyboardInterrupt

    monkeypatch.setattr(main.asyncio, "run", interrupted)
    with caplog.at_level(logging.INFO, logger="datamgmtnode.main"):
        main.cli()
    assert "Interrupted by user" in caplog.text
