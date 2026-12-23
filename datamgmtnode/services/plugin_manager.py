import importlib.util
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


class PluginManager:
    def __init__(self, node, plugin_dir):
        self.node = node
        self.plugin_dir = Path(plugin_dir)
        self.plugins = {}

    def load_plugins(self):
        if not self.plugin_dir.is_dir():
            logger.warning(
                "Plugin directory does not exist: %s", self.plugin_dir
            )
            return

        for plugin_path in sorted(self.plugin_dir.glob("*.py")):
            if plugin_path.name.startswith("__"):
                continue
            module_name = plugin_path.stem
            try:
                plugin = self._load_plugin(plugin_path)
                plugin.initialize()
            except Exception:
                logger.exception("Failed to load plugin %s", module_name)
                continue
            self.plugins[module_name] = plugin

    def _load_plugin(self, plugin_path):
        module_name = plugin_path.stem
        spec = importlib.util.spec_from_file_location(module_name, plugin_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load plugin from {plugin_path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
        except Exception:
            sys.modules.pop(module_name, None)
            raise
        class_name = "".join(
            part.capitalize() for part in module_name.split("_") if part
        ) + "Plugin"
        plugin_class = getattr(module, class_name)
        return plugin_class(self.node)

    def shutdown_plugins(self):
        for name, plugin in self.plugins.items():
            try:
                plugin.shutdown()
            except Exception:
                logger.exception("Failed to shut down plugin %s", name)

    def get_plugin(self, name):
        return self.plugins.get(name)
