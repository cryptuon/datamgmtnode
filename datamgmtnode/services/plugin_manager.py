import os
import logging

logger = logging.getLogger(__name__)


class Plugin:
    """Base class for DataMgmt Node plugins.

    Subclasses can override only the hooks they need; the defaults do nothing.
    """

    def __init__(self, node):
        self.node = node

    def initialize(self):
        """Called after the plugin is constructed."""

    def shutdown(self):
        """Called when the node stops."""


class PluginManager:
    def __init__(self, node, plugin_dir):
        self.node = node
        self.plugin_dir = plugin_dir
        self.plugins = {}

    def load_plugins(self):
        for filename in os.listdir(self.plugin_dir):
            if filename.endswith('.py') and not filename.startswith('__'):
                module_name = filename[:-3]
                try:
                    module = __import__(f'plugins.{module_name}', fromlist=[''])
                    plugin_class = getattr(module, f'{module_name.capitalize()}Plugin')
                    plugin = plugin_class(self.node)
                    self.plugins[module_name] = plugin
                    plugin.initialize()
                except Exception as e:
                    logger.error(f"Failed to load plugin {module_name}: {e}")

    def shutdown_plugins(self):
        # Shut every plugin down, even if an earlier one raises, so each can release its resources.
        for name, plugin in self.plugins.items():
            try:
                plugin.shutdown()
            except Exception as e:
                logger.error(f"Failed to shut down plugin {name}: {e}")

    def get_plugin(self, name):
        return self.plugins.get(name)
