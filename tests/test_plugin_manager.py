import logging
import os
import sys
from unittest.mock import Mock

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'datamgmtnode'))

from datamgmtnode.services.plugin_manager import PluginManager


def make_manager(**plugins):
    manager = PluginManager(Mock(), 'plugins')
    manager.plugins.update(plugins)
    return manager


def test_shutdown_continues_after_a_plugin_raises(caplog):
    failing = Mock()
    failing.shutdown.side_effect = RuntimeError('disk busy')
    following = Mock()
    manager = make_manager(failing=failing, following=following)

    with caplog.at_level(logging.ERROR, logger='services.plugin_manager'):
        manager.shutdown_plugins()  # must not raise

    failing.shutdown.assert_called_once_with()
    following.shutdown.assert_called_once_with()
    assert 'failing' in caplog.text
    assert 'disk busy' in caplog.text


def test_shutdown_calls_every_plugin_once_when_none_raise(caplog):
    first, second = Mock(), Mock()
    manager = make_manager(first=first, second=second)

    with caplog.at_level(logging.ERROR, logger='services.plugin_manager'):
        manager.shutdown_plugins()

    first.shutdown.assert_called_once_with()
    second.shutdown.assert_called_once_with()
    assert caplog.text == ''
