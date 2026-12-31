import pytest
import os
import tempfile

from datamgmtnode.services.node import NodeConfig, ConfigurationError


class TestNodeConfigValidation:
    """Tests for NodeConfig validation."""

    def get_valid_config(self, **overrides):
        """Get a valid config dict with optional overrides."""
        defaults = {
            'blockchain_type': 'evm',
            'blockchain_url': 'https://mainnet.infura.io/v3/test',
            'private_key': '0x' + '1' * 64,
            'native_token_address': '0x0000000000000000000000000000000000000000',
            'db_path': tempfile.mkdtemp(),
            'sqlite_db_path': os.path.join(tempfile.mkdtemp(), 'test.db'),
            'p2p_port': 8000,
            'plugin_dir': './plugins',
            'node_id': 'test_node',
            'node_signature': 'test_signature',
            'initial_peers': [],
            'data_dir': tempfile.mkdtemp()
        }
        defaults.update(overrides)
        return defaults

    def test_valid_config(self):
        config_dict = self.get_valid_config()
        config = NodeConfig(**config_dict)
        assert config.validate() is True

    def test_trusted_proxies_accepts_ips_and_cidrs(self):
        config = NodeConfig(
            **self.get_valid_config(trusted_proxies=['127.0.0.1', '10.0.0.0/8'])
        )
        assert config.validate() is True
        assert config.trusted_proxies == ['127.0.0.1', '10.0.0.0/8']

    def test_invalid_trusted_proxy_is_reported(self):
        config = NodeConfig(**self.get_valid_config(trusted_proxies=['not-an-ip']))
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'trusted_proxies' in str(exc.value)

    def test_default_node_id_warns(self, caplog):
        config = NodeConfig(**self.get_valid_config(node_id='node1'))
        assert config.validate() is True
        assert 'NODE_ID' in caplog.text and 'node1' in caplog.text

    def test_invalid_blockchain_type(self):
        config_dict = self.get_valid_config(blockchain_type='solana')
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'blockchain_type' in str(exc.value)

    def test_missing_blockchain_url(self):
        config_dict = self.get_valid_config(blockchain_url='')
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'blockchain_url is required' in str(exc.value)

    def test_invalid_blockchain_url_protocol(self):
        config_dict = self.get_valid_config(blockchain_url='ftp://example.com')
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'http' in str(exc.value)

    def test_valid_blockchain_url_protocols(self):
        for url in ['http://example.com', 'https://example.com',
                    'ws://example.com', 'wss://example.com']:
            config_dict = self.get_valid_config(blockchain_url=url)
            config = NodeConfig(**config_dict)
            assert config.validate() is True

    def test_invalid_native_token_address(self):
        config_dict = self.get_valid_config(native_token_address='not_an_address')
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'native_token_address' in str(exc.value)

    def test_valid_native_token_address_null(self):
        # Empty string should pass (some chains might not use this)
        config_dict = self.get_valid_config(native_token_address='')
        config = NodeConfig(**config_dict)
        # Empty string passes the regex check (it doesn't match the pattern but isn't checked)
        assert config.validate() is True

    def test_invalid_port_too_low(self):
        config_dict = self.get_valid_config(p2p_port=0)
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'p2p_port' in str(exc.value)

    def test_invalid_port_too_high(self):
        config_dict = self.get_valid_config(p2p_port=70000)
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'p2p_port' in str(exc.value)

    def test_invalid_port_not_int(self):
        config_dict = self.get_valid_config(p2p_port='8000')
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'p2p_port' in str(exc.value)

    def test_valid_port_boundaries(self):
        for port in [1, 80, 8080, 65535]:
            config_dict = self.get_valid_config(p2p_port=port)
            config = NodeConfig(**config_dict)
            assert config.validate() is True

    def test_api_and_contracts_defaults(self):
        config = NodeConfig(**self.get_valid_config())
        assert config.internal_api_host == 'localhost'
        assert config.internal_api_port == 8080
        assert config.external_api_host == '0.0.0.0'
        assert config.external_api_port == 8081
        assert config.contracts_dir == './contracts'

    @pytest.mark.parametrize('field', ['internal_api_port', 'external_api_port'])
    @pytest.mark.parametrize('port', [0, 70000, '8080'])
    def test_invalid_api_ports(self, field, port):
        config = NodeConfig(**self.get_valid_config(**{field: port}))
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert field in str(exc.value)

    @pytest.mark.parametrize('field', ['internal_api_port', 'external_api_port'])
    def test_valid_api_ports_and_contracts_dir(self, field):
        config = NodeConfig(
            **self.get_valid_config(
                **{field: 65535, 'contracts_dir': '/srv/contracts'}
            )
        )
        assert config.validate() is True
        assert getattr(config, field) == 65535
        assert config.contracts_dir == '/srv/contracts'

    def test_load_config_reads_api_and_contracts_env(self, monkeypatch):
        from datamgmtnode.main import load_config

        monkeypatch.setenv('INTERNAL_API_HOST', '127.0.0.1')
        monkeypatch.setenv('INTERNAL_API_PORT', '9000')
        monkeypatch.setenv('EXTERNAL_API_HOST', '127.0.0.2')
        monkeypatch.setenv('EXTERNAL_API_PORT', '9001')
        monkeypatch.setenv('CONTRACTS_DIR', '/srv/contracts')
        config = load_config()
        assert config.internal_api_host == '127.0.0.1'
        assert config.internal_api_port == 9000
        assert config.external_api_host == '127.0.0.2'
        assert config.external_api_port == 9001
        assert config.contracts_dir == '/srv/contracts'

    def test_load_config_invalid_api_port_fails_validation(self, monkeypatch):
        from datamgmtnode.main import load_config

        monkeypatch.setenv('INTERNAL_API_PORT', 'not-a-port')
        config = load_config()
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'internal_api_port' in str(exc.value)

    def test_missing_node_id(self):
        config_dict = self.get_valid_config(node_id='')
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'node_id' in str(exc.value)

    def test_node_id_too_long(self):
        config_dict = self.get_valid_config(node_id='x' * 101)
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'node_id' in str(exc.value)
        assert '100 characters' in str(exc.value)

    def test_invalid_peer_url(self):
        config_dict = self.get_valid_config(
            initial_peers=['http://valid.com', 'ftp://invalid.com']
        )
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'ftp://invalid.com' in str(exc.value)

    def test_valid_peer_urls(self):
        config_dict = self.get_valid_config(
            initial_peers=['http://peer1.com:8000', 'https://peer2.com:8001']
        )
        config = NodeConfig(**config_dict)
        assert config.validate() is True

    def test_valid_host_port_peer(self):
        config_dict = self.get_valid_config(initial_peers=['127.0.0.1:8001'])
        config = NodeConfig(**config_dict)
        assert config.validate() is True

    def test_peer_without_port_is_rejected(self):
        config_dict = self.get_valid_config(initial_peers=['http://peer1.example.com'])
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'host:port' in str(exc.value)
        assert 'peer1.example.com' in str(exc.value)

    def test_invalid_private_key(self):
        config_dict = self.get_valid_config(private_key='your_private_key_here')
        config = NodeConfig(**config_dict)
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        assert 'private_key' in str(exc.value)

    def test_valid_private_key_without_0x(self):
        config_dict = self.get_valid_config(private_key='a' * 64)
        config = NodeConfig(**config_dict)
        assert config.validate() is True

    def test_empty_peers_list_is_valid(self):
        config_dict = self.get_valid_config(initial_peers=[])
        config = NodeConfig(**config_dict)
        assert config.validate() is True

    def test_data_dir_created(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            new_dir = os.path.join(tmpdir, 'new_data_dir')
            config_dict = self.get_valid_config(data_dir=new_dir)
            config = NodeConfig(**config_dict)
            config.validate()
            assert os.path.exists(new_dir)

    def test_db_path_created(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            new_dir = os.path.join(tmpdir, 'new_db')
            config_dict = self.get_valid_config(db_path=new_dir)
            config = NodeConfig(**config_dict)
            config.validate()
            assert os.path.exists(new_dir)

    def test_sqlite_db_dir_created(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            sqlite_path = os.path.join(tmpdir, 'subdir', 'test.db')
            config_dict = self.get_valid_config(sqlite_db_path=sqlite_path)
            config = NodeConfig(**config_dict)
            config.validate()
            assert os.path.exists(os.path.dirname(sqlite_path))

    def test_multiple_errors_reported(self):
        config = NodeConfig(
            blockchain_type='invalid',
            blockchain_url='',
            private_key='',
            native_token_address='invalid',
            db_path='/tmp/test',
            sqlite_db_path='/tmp/test.db',
            p2p_port=0,
            plugin_dir='./plugins',
            node_id='',
            node_signature='',
            initial_peers=['ftp://bad.url'],
            data_dir='/tmp'
        )
        with pytest.raises(ConfigurationError) as exc:
            config.validate()
        error_msg = str(exc.value)
        # Should contain multiple errors
        assert 'blockchain_type' in error_msg
        assert 'blockchain_url' in error_msg
        assert 'p2p_port' in error_msg
        assert 'node_id' in error_msg


class TestNodeConfigDefaults:
    """Tests for NodeConfig defaults."""

    def test_data_dir_default(self):
        config = NodeConfig(
            blockchain_type='evm',
            blockchain_url='https://example.com',
            private_key='key',
            native_token_address='0x0000000000000000000000000000000000000000',
            db_path='/tmp/db',
            sqlite_db_path='/tmp/test.db',
            p2p_port=8000,
            plugin_dir='./plugins',
            node_id='node1',
            node_signature='sig',
            initial_peers=[]
        )
        assert config.data_dir == './data'

    def test_data_dir_explicit(self):
        config = NodeConfig(
            blockchain_type='evm',
            blockchain_url='https://example.com',
            private_key='key',
            native_token_address='0x0000000000000000000000000000000000000000',
            db_path='/tmp/db',
            sqlite_db_path='/tmp/test.db',
            p2p_port=8000,
            plugin_dir='./plugins',
            node_id='node1',
            node_signature='sig',
            initial_peers=[],
            data_dir='/custom/data'
        )
        assert config.data_dir == '/custom/data'
