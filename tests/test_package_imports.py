"""Issue #63: package-qualified imports — the modules import without top-level packages on sys.path."""

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_package_modules_import_in_a_fresh_process_without_pythonpath():
    """A fresh process (no PYTHONPATH, no test path hacks) can import the package modules
    without starting the node: the imports must resolve through ``datamgmtnode.*``."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    code = (
        "import datamgmtnode.main, datamgmtnode.services.node, "
        "datamgmtnode.blockchain.evm_blockchain_interface, "
        "datamgmtnode.network.p2p_network, datamgmtnode.api.internal_api, "
        "datamgmtnode.api.external_api, datamgmtnode.api.dashboard_api"
    )
    run = subprocess.run([sys.executable, "-c", code], cwd=str(REPO), env=env,
                         capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
