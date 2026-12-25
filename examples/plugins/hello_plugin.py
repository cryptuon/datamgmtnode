"""Minimal example plugin for DataMgmt Node."""

import logging

from datamgmtnode.services.plugin_manager import Plugin

logger = logging.getLogger(__name__)


class Hello_pluginPlugin(Plugin):
    """Logs when the node loads it and when it shuts down."""

    def initialize(self):
        logger.info("Hello plugin initialized")

    def shutdown(self):
        logger.info("Hello plugin shutting down")
