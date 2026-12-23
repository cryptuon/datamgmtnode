import logging

from services.plugin_manager import Plugin

logger = logging.getLogger(__name__)


class HelloPlugin(Plugin):
    """Minimal example plugin.

    Place this file in your configured PLUGIN_DIR to load it.
    """

    def initialize(self):
        logger.info("HelloPlugin initialized for node %s", getattr(self.node, "config", None))

    def shutdown(self):
        logger.info("HelloPlugin shut down")
