import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'datamgmtnode'))

from services.plugin_manager import PluginManager, Plugin


class DummyNode:
    pass


def _write_plugin(path, content):
    with open(path, 'w') as f:
        f.write(content)


def test_load_initialize_and_shutdown_plugin(tmp_path):
    plugin_file = tmp_path / "hello_plugin.py"
    _write_plugin(
        plugin_file,
        """
from services.plugin_manager import Plugin

class HelloPlugin(Plugin):
    initialized = False
    shut_down = False

    def initialize(self):
        type(self).initialized = True
        self.node.plugin_seen = True

    def shutdown(self):
        type(self).shut_down = True
""",
    )

    node = DummyNode()
    manager = PluginManager(node, str(tmp_path))
    manager.load_plugins()

    assert "hello_plugin" in manager.plugins
    plugin = manager.plugins["hello_plugin"]
    assert isinstance(plugin, Plugin)
    assert plugin.__class__.initialized is True
    assert node.plugin_seen is True

    manager.shutdown_plugins()
    assert plugin.__class__.shut_down is True


def test_missing_plugin_dir_does_not_raise(tmp_path):
    node = DummyNode()
    missing = tmp_path / "nope"
    manager = PluginManager(node, str(missing))

    # Should not raise
    manager.load_plugins()

    assert manager.plugins == {}


def test_failing_plugin_does_not_block_others(tmp_path):
    bad = tmp_path / "a_bad_plugin.py"
    good = tmp_path / "b_good_plugin.py"
    _write_plugin(
        bad,
        """
class ABadPlugin:
    def __init__(self, node):
        raise RuntimeError('boom')
""",
    )
    _write_plugin(
        good,
        """
from services.plugin_manager import Plugin

class BGoodPlugin(Plugin):
    initialized = False

    def initialize(self):
        type(self).initialized = True
""",
    )

    node = DummyNode()
    manager = PluginManager(node, str(tmp_path))
    manager.load_plugins()

    assert "a_bad_plugin" not in manager.plugins
    assert "b_good_plugin" in manager.plugins
    assert manager.plugins["b_good_plugin"].__class__.initialized is True


def test_shutdown_continues_after_plugin_error(tmp_path):
    first = tmp_path / "a_first_plugin.py"
    second = tmp_path / "b_second_plugin.py"
    _write_plugin(
        first,
        """
from services.plugin_manager import Plugin

class AFirstPlugin(Plugin):
    shut_down = False

    def shutdown(self):
        type(self).shut_down = True
        raise RuntimeError('shutdown failed')
""",
    )
    _write_plugin(
        second,
        """
from services.plugin_manager import Plugin

class BSecondPlugin(Plugin):
    shut_down = False

    def shutdown(self):
        type(self).shut_down = True
""",
    )

    node = DummyNode()
    manager = PluginManager(node, str(tmp_path))
    manager.load_plugins()

    # Both loaded despite order; shutdown should not raise and should attempt both.
    manager.shutdown_plugins()

    assert manager.plugins["a_first_plugin"].__class__.shut_down is True
    assert manager.plugins["b_second_plugin"].__class__.shut_down is True
