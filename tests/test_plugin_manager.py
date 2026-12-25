import logging
import sys
from pathlib import Path
from unittest.mock import Mock

from datamgmtnode.services.plugin_manager import Plugin, PluginManager


def make_manager(**plugins):
    manager = PluginManager(Mock(), 'plugins')
    manager.plugins.update(plugins)
    return manager


def test_shutdown_continues_after_a_plugin_raises(caplog):
    failing = Mock()
    failing.shutdown.side_effect = RuntimeError('disk busy')
    following = Mock()
    manager = make_manager(failing=failing, following=following)

    with caplog.at_level(logging.ERROR, logger='datamgmtnode.services.plugin_manager'):
        manager.shutdown_plugins()  # must not raise

    failing.shutdown.assert_called_once_with()
    following.shutdown.assert_called_once_with()
    assert 'failing' in caplog.text
    assert 'disk busy' in caplog.text


def test_shutdown_calls_every_plugin_once_when_none_raise(caplog):
    first, second = Mock(), Mock()
    manager = make_manager(first=first, second=second)

    with caplog.at_level(logging.ERROR, logger='datamgmtnode.services.plugin_manager'):
        manager.shutdown_plugins()

    first.shutdown.assert_called_once_with()
    second.shutdown.assert_called_once_with()
    assert caplog.text == ''


def test_hello_example_plugin_follows_discovery_and_lifecycle(monkeypatch, caplog):
    examples = Path(__file__).resolve().parent.parent / 'examples'
    monkeypatch.syspath_prepend(str(examples))
    sys.modules.pop('plugins.hello_plugin', None)
    sys.modules.pop('plugins', None)
    try:
        node = Mock()
        manager = PluginManager(node, str(examples / 'plugins'))
        with caplog.at_level(logging.INFO, logger='plugins.hello_plugin'):
            manager.load_plugins()

        plugin = manager.get_plugin('hello_plugin')
        assert plugin is not None
        assert type(plugin).__name__ == 'Hello_pluginPlugin'
        assert isinstance(plugin, Plugin)
        assert plugin.node is node
        assert 'Hello plugin initialized' in caplog.text

        caplog.clear()
        with caplog.at_level(logging.INFO, logger='plugins.hello_plugin'):
            manager.shutdown_plugins()
        assert 'Hello plugin shutting down' in caplog.text
    finally:
        sys.modules.pop('plugins.hello_plugin', None)
        sys.modules.pop('plugins', None)
