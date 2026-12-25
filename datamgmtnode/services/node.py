import asyncio
import time
import hashlib
import sqlite3
import logging
import re
import os
import ipaddress
from datamgmtnode.blockchain.evm_blockchain_interface import EVMBlockchainInterface
from datamgmtnode.services.data_manager import DataManager
from datamgmtnode.services.token_manager import TokenManager
from datamgmtnode.services.payment_processor import PaymentProcessor
from datamgmtnode.services.compliance_manager import ComplianceManager
from datamgmtnode.services.content_id import cid_for_bytes
from datamgmtnode.services.authorisation import AuthorizationModule
from datamgmtnode.services.plugin_manager import PluginManager
from datamgmtnode.services.key_manager import KeyManager
from datamgmtnode.network.p2p_network import P2PNetwork
from datamgmtnode.api.internal_api import InternalAPI
from datamgmtnode.api.external_api import ExternalAPI
from datamgmtnode.api.dashboard_api import DashboardAPI
from datamgmtnode.dashboard.event_bus import EventBus, Event, EventType

logger = logging.getLogger(__name__)

class ConfigurationError(Exception):
    """Raised when configuration validation fails."""
    pass


# Configuration class
class NodeConfig:
    SUPPORTED_BLOCKCHAIN_TYPES = ['evm']
    ETH_ADDRESS_PATTERN = re.compile(r'^0x[a-fA-F0-9]{40}$')

    def __init__(self, blockchain_type, blockchain_url, private_key, native_token_address,
                 db_path, sqlite_db_path, p2p_port, plugin_dir, node_id, node_signature,
                 initial_peers, data_dir=None, api_key=None, trusted_proxies=None,
                 internal_api_host='localhost', internal_api_port=8080,
                 external_api_host='0.0.0.0', external_api_port=8081,
                 contracts_dir='./contracts'):
        self.blockchain_type = blockchain_type
        self.blockchain_url = blockchain_url
        self.private_key = private_key
        self.native_token_address = native_token_address
        self.db_path = db_path
        self.sqlite_db_path = sqlite_db_path
        self.p2p_port = p2p_port
        self.plugin_dir = plugin_dir
        self.node_id = node_id
        self.node_signature = node_signature
        self.initial_peers = initial_peers
        self.data_dir = data_dir or './data'
        # Shared secret for the external API (X-API-Key header). If unset, the
        # external API rejects all data requests.
        self.api_key = api_key or None
        # IPs or CIDRs whose forwarded headers are trusted (reverse proxies).
        self.trusted_proxies = list(trusted_proxies or [])
        self.internal_api_host = internal_api_host
        self.internal_api_port = internal_api_port
        self.external_api_host = external_api_host
        self.external_api_port = external_api_port
        self.contracts_dir = contracts_dir or './contracts'

    def validate(self):
        """Validate configuration and raise ConfigurationError if invalid."""
        errors = []

        # Validate blockchain type
        if self.blockchain_type not in self.SUPPORTED_BLOCKCHAIN_TYPES:
            errors.append(f"Unsupported blockchain_type: {self.blockchain_type}. "
                          f"Supported: {self.SUPPORTED_BLOCKCHAIN_TYPES}")

        # Validate blockchain URL
        if not self.blockchain_url:
            errors.append("blockchain_url is required")
        elif not self.blockchain_url.startswith(('http://', 'https://', 'ws://', 'wss://')):
            errors.append("blockchain_url must start with http://, https://, ws://, or wss://")

        # Validate private key: 32-byte hex, with or without 0x. Never log the value.
        if self.private_key:
            key_hex = self.private_key[2:] if self.private_key.startswith(('0x', '0X')) else self.private_key
            if not re.fullmatch(r'[0-9a-fA-F]{64}', key_hex):
                errors.append(
                    "private_key must be a 32-byte hex string "
                    "(64 hex characters, with or without 0x)"
                )

        # Validate native token address
        if self.native_token_address and not self.ETH_ADDRESS_PATTERN.match(self.native_token_address):
            errors.append(f"Invalid native_token_address format: {self.native_token_address}")

        # Validate ports
        for port_name in ('p2p_port', 'internal_api_port', 'external_api_port'):
            port = getattr(self, port_name)
            if not isinstance(port, int) or not (1 <= port <= 65535):
                errors.append(f"{port_name} must be an integer between 1 and 65535, got: {port}")

        # Validate node_id
        if not self.node_id or not isinstance(self.node_id, str):
            errors.append("node_id is required and must be a string")
        elif len(self.node_id) > 100:
            errors.append("node_id must be 100 characters or less")
        elif self.node_id == 'node1':
            logger.warning("NODE_ID is set to the default 'node1'. Choose a unique ID for this node.")

        # Validate paths - create directories if they don't exist
        for path_name, path_val in [('db_path', self.db_path), ('data_dir', self.data_dir)]:
            if path_val:
                try:
                    os.makedirs(path_val, exist_ok=True)
                except OSError as e:
                    errors.append(f"Cannot create {path_name} directory '{path_val}': {e}")

        # Validate sqlite_db_path directory
        if self.sqlite_db_path:
            sqlite_dir = os.path.dirname(self.sqlite_db_path)
            if sqlite_dir:
                try:
                    os.makedirs(sqlite_dir, exist_ok=True)
                except OSError as e:
                    errors.append(f"Cannot create sqlite_db_path directory '{sqlite_dir}': {e}")

        # Validate initial_peers: Kademlia peers are UDP host:port pairs.
        # Accept a legacy http(s):// prefix for compatibility, but a port is
        # always required — a URL without one is silently dropped downstream.
        if self.initial_peers:
            for peer in self.initial_peers:
                clean = re.sub(r'^https?://', '', peer)
                host, sep, port = clean.rpartition(':')
                if not sep or not host or not port.isdigit() or not (1 <= int(port) <= 65535):
                    errors.append(
                        f"Invalid peer address: {peer}. Expected host:port "
                        f"(e.g. 127.0.0.1:8001)"
                    )

        # Validate trusted proxies format
        for proxy in self.trusted_proxies:
            try:
                ipaddress.ip_network(proxy, strict=False)
            except ValueError:
                errors.append(f"Invalid trusted_proxies entry: {proxy}. Must be an IP or CIDR")

        if errors:
            raise ConfigurationError("Configuration validation failed:\n  - " + "\n  - ".join(errors))

        return True

class Node:
    def __init__(self, config, enable_dashboard: bool = True):
        self.config = config
        self.key_manager = KeyManager(config.data_dir)
        self.blockchain_interface = self._init_blockchain_interface()
        self.db_connection = self._init_database()
        self.data_manager = DataManager(config.db_path)
        self.token_manager = TokenManager(self.blockchain_interface, config.native_token_address)
        self.payment_processor = PaymentProcessor(self.blockchain_interface, self.token_manager)
        self.compliance_manager = ComplianceManager(self.blockchain_interface)
        self.authorization_module = AuthorizationModule(self.db_connection)
        self.p2p_network = P2PNetwork(self, config.p2p_port, config.initial_peers, config.data_dir)
        self.plugin_manager = PluginManager(self, config.plugin_dir)
        self.internal_api = InternalAPI(
            self,
            trusted_proxies=config.trusted_proxies,
            host=config.internal_api_host,
            port=config.internal_api_port,
        )
        self.external_api = ExternalAPI(
            self,
            trusted_proxies=config.trusted_proxies,
            host=config.external_api_host,
            port=config.external_api_port,
        )

        # Initialize event bus for real-time dashboard updates
        self.event_bus = EventBus()

        # Initialize dashboard API (TUI and web interface)
        self.enable_dashboard = enable_dashboard
        if enable_dashboard:
            self.dashboard_api = DashboardAPI(self, self.event_bus)
        else:
            self.dashboard_api = None

        # Status update task handle
        self._status_update_task = None

        # Initialize secure key management
        self.cipher_suite = self.key_manager.initialize()
        logger.info(f"Encryption key initialized (version {self.key_manager.current_version})")

    def _init_blockchain_interface(self):
        if self.config.blockchain_type == 'evm':
            return EVMBlockchainInterface(
                self.config.blockchain_url,
                self.config.private_key,
                contracts_dir=self.config.contracts_dir,
            )
        else:
            raise ValueError(f"Unsupported blockchain type: {self.config.blockchain_type}")

    def _init_database(self):
        conn = sqlite3.connect(self.config.sqlite_db_path)
        conn.execute('''CREATE TABLE IF NOT EXISTS authorized_users
                        (user_id TEXT PRIMARY KEY, public_key TEXT)''')
        conn.commit()
        return conn

    async def start(self):
        if not self.blockchain_interface.connect():
            raise ConnectionError("Failed to connect to the blockchain")

        self.plugin_manager.load_plugins()

        # Start core services
        services = [
            self.p2p_network.start(),
            self.internal_api.start(),
            self.external_api.start()
        ]

        # Add dashboard API if enabled
        if self.enable_dashboard and self.dashboard_api:
            services.append(self.dashboard_api.start())

        await asyncio.gather(*services)

        # Publish node started event
        await self.event_bus.publish(Event(
            type=EventType.NODE_STARTED,
            data={'node_id': self.config.node_id}
        ))

        # Start periodic status updates for dashboard
        self._status_update_task = asyncio.create_task(self._status_update_loop())

    async def stop(self):
        """Stop all node components with proper error handling."""
        errors = []

        # Publish stopping event
        try:
            await self.event_bus.publish(Event(
                type=EventType.NODE_STOPPING,
                data={'node_id': self.config.node_id}
            ))
        except Exception as e:
            logger.error(f"Error publishing stop event: {e}")

        # Cancel status update task
        if self._status_update_task:
            self._status_update_task.cancel()
            try:
                await self._status_update_task
            except asyncio.CancelledError:
                pass

        # Stop APIs first (they depend on other services)
        try:
            await self.internal_api.stop()
        except Exception as e:
            logger.error(f"Error stopping internal API: {e}")
            errors.append(e)

        try:
            await self.external_api.stop()
        except Exception as e:
            logger.error(f"Error stopping external API: {e}")
            errors.append(e)

        # Stop dashboard API
        if self.dashboard_api:
            try:
                await self.dashboard_api.stop()
            except Exception as e:
                logger.error(f"Error stopping dashboard API: {e}")
                errors.append(e)

        # Stop P2P network
        try:
            await self.p2p_network.stop()
        except Exception as e:
            logger.error(f"Error stopping P2P network: {e}")
            errors.append(e)

        # Shutdown plugins
        try:
            self.plugin_manager.shutdown_plugins()
        except Exception as e:
            logger.error(f"Error shutting down plugins: {e}")
            errors.append(e)

        # Disconnect blockchain
        try:
            self.blockchain_interface.disconnect()
        except Exception as e:
            logger.error(f"Error disconnecting blockchain: {e}")
            errors.append(e)

        # Close databases
        try:
            self.db_connection.close()
        except Exception as e:
            logger.error(f"Error closing SQLite connection: {e}")
            errors.append(e)

        try:
            self.data_manager.close()
        except Exception as e:
            logger.error(f"Error closing data manager: {e}")
            errors.append(e)

        if errors:
            logger.warning(f"Node stopped with {len(errors)} error(s)")

    def change_blockchain(self, new_blockchain_type, new_blockchain_url, new_private_key):
        self.blockchain_interface.disconnect()
        self.config.blockchain_type = new_blockchain_type
        self.config.blockchain_url = new_blockchain_url
        self.config.private_key = new_private_key
        self.blockchain_interface = self._init_blockchain_interface()
        if not self.blockchain_interface.connect():
            raise ConnectionError("Failed to connect to the new blockchain")
        self.token_manager.update_blockchain_interface(self.blockchain_interface)
        self.payment_processor.update_blockchain_interface(self.blockchain_interface)
        self.compliance_manager.update_blockchain_interface(self.blockchain_interface)

    def get_native_token_address(self):
        return self.config.native_token_address
    
    async def share_data(self, data, recipient, payment_token=None, payment_amount=None):
        data_hash = self._hash_data(data)
        cid = self._content_id(data)

        if not self.authorization_module.authorize_transfer(data_hash, self.config.node_signature, self.config.node_id):
            raise ValueError("Unauthorized data transfer")

        tx_hash = None
        if payment_token and payment_amount:
            success, tx_hash = self.payment_processor.process_payment(
                recipient, self.blockchain_interface.account.address,
                payment_amount, payment_token
            )
            if not success:
                # Publish transfer failed event
                await self.event_bus.publish(Event(
                    type=EventType.TRANSFER_FAILED,
                    data={
                        'recipient': recipient,
                        'amount': str(payment_amount),
                        'token': payment_token,
                        'reason': 'Payment processing failed'
                    }
                ))
                raise ValueError("Payment failed")

            # Publish transfer completed event
            await self.event_bus.publish(Event(
                type=EventType.TRANSFER_COMPLETED,
                data={
                    'tx_hash': tx_hash,
                    'from': self.blockchain_interface.account.address,
                    'to': recipient,
                    'amount': str(payment_amount),
                    'token': payment_token
                }
            ))

        self.data_manager.store_data(data_hash, data)
        await self.p2p_network.send_data(data_hash, data)

        event_data = {
            'data_hash': data_hash,
            'cid': cid,
            'recipient': recipient,
            'payment_tx_hash': tx_hash if payment_token else None,
            'timestamp': int(time.time())
        }
        compliance_tx_hash = self.compliance_manager.record_compliance_event('data_share', event_data)

        # Publish data shared event
        await self.event_bus.publish(Event(
            type=EventType.DATA_SHARED,
            data={
                'data_hash': data_hash,
                'cid': cid,
                'recipient': recipient,
                'compliance_tx_hash': compliance_tx_hash,
                'timestamp': int(time.time())
            }
        ))

        return compliance_tx_hash

    async def _status_update_loop(self):
        """Periodically publish status updates for dashboard."""
        while True:
            try:
                await asyncio.sleep(10)  # Update every 10 seconds

                # Publish health update
                blockchain_connected = self.blockchain_interface.w3 is not None
                p2p_running = self.p2p_network.is_running

                await self.event_bus.publish(Event(
                    type=EventType.HEALTH_UPDATE,
                    data={
                        'status': 'healthy' if (blockchain_connected and p2p_running) else 'degraded',
                        'components': {
                            'blockchain': 'connected' if blockchain_connected else 'disconnected',
                            'p2p_network': 'running' if p2p_running else 'stopped',
                            'encryption': 'initialized'
                        }
                    }
                ))

                # Publish network stats update
                await self.event_bus.publish(Event(
                    type=EventType.NETWORK_STATS_UPDATE,
                    data=self.p2p_network.get_network_stats()
                ))

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Status update error: {e}")

    def _data_bytes(self, data):
        return bytes(data) if isinstance(data, (bytes, bytearray)) else str(data).encode()

    def _hash_data(self, data):
        return hashlib.sha256(self._data_bytes(data)).hexdigest()

    def _content_id(self, data):
        return cid_for_bytes(self._data_bytes(data))

    def encrypt_data(self, data):
        return self.cipher_suite.encrypt(str(data).encode()).decode()

    def decrypt_data(self, encrypted_data):
        return self.cipher_suite.decrypt(encrypted_data.encode()).decode()

    async def on_data_received(self, data_hash, data):
        """Handle incoming data from the P2P network."""
        logger.info(f"Received data with hash: {data_hash}")

        # Publish data received event for dashboard
        await self.event_bus.publish(Event(
            type=EventType.DATA_RECEIVED,
            data={
                'data_hash': data_hash,
                'timestamp': int(time.time())
            }
        ))

    async def get_shared_data(self, data_hash):
        # First, try to get the data from local storage
        data = self.data_manager.get_data(data_hash)
        if data is None:
            # If not found locally, try to fetch from the P2P network
            data = await self.p2p_network.get_data(data_hash)
            if data:
                # If found on the network, store it locally for future use
                self.data_manager.store_data(data_hash, data)
        return data
