import os
import importlib.util
import logging

logger = logging.getLogger(__name__)


class Plugin:
    """Base class for DataMgmt Node plugins.

    Plugins placed in the configured plugin directory are discovered and loaded
    by :class:`PluginManager`. A plugin module should expose its class either as
    a module-level ``PLUGIN_CLASS`` attribute or by naming the class using the
    CamelCase form of the module name (for example ``hello_plugin.py`` defines
    ``HelloPlugin``).
    """

    def __init__(self, node):
        self.node = node

    def initialize(self):
        """Called when the plugin is loaded."""

    def shutdown(self):
        """Called when the node is stopping."""


class PluginManager:
    def __init__(self, node, plugin_dir):
        self.node = node
        self.plugin_dir = plugin_dir
        self.plugins = {}

    def _resolve_plugin_class(self, module, module_name):
        plugin_class = getattr(module, "PLUGIN_CLASS", None)
        if isinstance(plugin_class, type):
            return plugin_class

        class_name = "".join(part.capitalize() for part in module_name.split("_"))
        plugin_class = getattr(module, class_name, None)
        if isinstance(plugin_class, type):
            return plugin_class

        # Backward-compatible fallback for the previous naming rule.
        legacy_name = f"{module_name.capitalize()}Plugin"
        plugin_class = getattr(module, legacy_name, None)
        if isinstance(plugin_class, type):
            return plugin_class

        raise AttributeError(
            f"Plugin module '{module_name}' must define PLUGIN_CLASS or a "
            f"'{class_name}' class"
        )

    def load_plugins(self):
        if not os.path.isdir(self.plugin_dir):
            logger.info("Plugin directory '%s' not found; skipping plugin load", self.plugin_dir)
            return

        for filename in sorted(os.listdir(self.plugin_dir)):
            if not (filename.endswith(".py") and not filename.startswith("__")):
                continue
            module_name = filename[:-3]
            path = os.path.join(self.plugin_dir, filename)
            try:
                spec = importlib.util.spec_from_file_location(
                    f"datamgmtnode_plugin_{module_name}", path
                )
                if spec is None or spec.loader is None:
                    raise ImportError(f"Could not load spec for plugin '{module_name}'")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                plugin_class = self._resolve_plugin_class(module, module_name)
                plugin = plugin_class(self.node)
                self.plugins[module_name] = plugin
                plugin.initialize()
                logger.info("Loaded plugin '%s' from %s", module_name, path)
            except Exception as e:
                logger.error("Failed to load plugin %s: %s", module_name, e)

    def shutdown_plugins(self):
        for name, plugin in list(self.plugins.items()):
            try:
                plugin.shutdown()
            except Exception as e:
                logger.error("Failed to shut down plugin %s: %s", name, e)

    def get_plugin(self, name):
        return self.plugins.get(name)
