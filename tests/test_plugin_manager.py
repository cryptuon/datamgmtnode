import logging
import textwrap

from datamgmtnode.services.plugin_manager import PluginManager


def write_plugin(tmp_path, filename, source):
    (tmp_path / filename).write_text(textwrap.dedent(source), encoding="utf-8")


def test_loads_and_initializes_plugin_from_configured_directory(tmp_path):
    write_plugin(
        tmp_path,
        "alpha.py",
        """
        class AlphaPlugin:
            def __init__(self, node):
                self.node = node

            def initialize(self):
                self.node.append("alpha")

            def shutdown(self):
                pass
        """,
    )
    node = []
    manager = PluginManager(node, tmp_path)

    manager.load_plugins()

    assert node == ["alpha"]
    assert manager.get_plugin("alpha") is not None


def test_broken_plugins_do_not_prevent_other_plugins_loading(tmp_path, caplog):
    write_plugin(
        tmp_path,
        "broken.py",
        """
        class BrokenPlugin:
            def __init__(self, node):
                self.node = node

            def initialize(self):
                raise RuntimeError("boom")
        """,
    )
    write_plugin(tmp_path, "exploding.py", "raise RuntimeError('import boom')\n")
    write_plugin(
        tmp_path,
        "good.py",
        """
        class GoodPlugin:
            def __init__(self, node):
                self.node = node

            def initialize(self):
                self.node.append("good")
        """,
    )
    node = []
    manager = PluginManager(node, tmp_path)

    with caplog.at_level(logging.ERROR):
        manager.load_plugins()

    assert node == ["good"]
    assert set(manager.plugins) == {"good"}
    assert "Failed to load plugin broken" in caplog.text
    assert "Failed to load plugin exploding" in caplog.text


def test_missing_plugin_directory_is_logged_and_ignored(tmp_path, caplog):
    manager = PluginManager([], tmp_path / "missing")

    with caplog.at_level(logging.WARNING):
        manager.load_plugins()

    assert manager.plugins == {}
    assert "Plugin directory does not exist" in caplog.text
