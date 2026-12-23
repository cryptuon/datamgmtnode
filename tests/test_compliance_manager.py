import hashlib
import json
import pytest
import sys
import os
from unittest.mock import Mock
from web3 import Web3

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'datamgmtnode'))

from api.dashboard_api import DashboardAPI
from api.external_api import ExternalAPI
from services.compliance_manager import ComplianceManager


class TestComplianceManager:
    @pytest.fixture
    def compliance_manager(self, mock_blockchain):
        """Create a ComplianceManager instance with mock blockchain."""
        return ComplianceManager(mock_blockchain)

    def test_init(self, compliance_manager, mock_blockchain):
        """Test ComplianceManager initialization."""
        assert compliance_manager.blockchain == mock_blockchain

    def test_record_compliance_event(self, compliance_manager):
        """Test recording a compliance event."""
        event_type = 'data_share'
        event_data = {'data_hash': 'abc123', 'recipient': '0xUser'}

        tx_hash = compliance_manager.record_compliance_event(event_type, event_data)

        assert tx_hash is not None
        compliance_manager.blockchain.send_transaction.assert_called_once()

    def test_record_compliance_event_structure(self, compliance_manager):
        """Test that compliance event transaction is structured correctly."""
        event_type = 'data_share'
        event_data = {'key': 'value'}

        compliance_manager.record_compliance_event(event_type, event_data)

        call_args = compliance_manager.blockchain.send_transaction.call_args
        tx_data = call_args[0][0]

        assert 'from' in tx_data
        assert 'to' in tx_data
        assert 'data' in tx_data

    @pytest.mark.asyncio
    async def test_verify_data_round_trip(self, compliance_manager, mock_blockchain):
        data_hash = 'ab' * 32
        event = {'timestamp': 123, 'recipient': '0xUser', 'data_hash': data_hash,
                 'payment_tx_hash': None}
        compliance_manager.record_compliance_event('data_share', event)
        tx = mock_blockchain.send_transaction.call_args.args[0]
        mock_blockchain.w3.eth.get_block.return_value = {
            'number': 1,
            'transactions': [{'to': tx['to'], 'input': bytes.fromhex(tx['data'][2:]),
                              'hash': b'abc'}]
        }

        node = Mock(compliance_manager=compliance_manager)
        request = Mock(match_info={'data_hash': data_hash})
        response = await ExternalAPI(node).verify_data(request)
        assert json.loads(response.text)['verified'] is True
        response = await DashboardAPI(node, Mock())._handle_verify_data(request)
        assert json.loads(response.text)['verified'] is True
        assert not compliance_manager.verify_compliance('data_share', 'cd' * 32)

        canonical = (f'{{"data_hash":"{data_hash}","payment_tx_hash":null,'
                     '"recipient":"0xUser","timestamp":123}')
        digest = hashlib.sha256(canonical.encode()).hexdigest()
        assert Web3.to_text(hexstr=tx['data']) == f'data_share:{data_hash}:{digest}'
        assert compliance_manager.verify_compliance('data_share', dict(reversed(event.items())))
        assert compliance_manager.get_compliance_history()[0]['hash'] == digest

    def test_legacy_share_digest_is_not_a_data_hash(self, compliance_manager, mock_blockchain):
        digest = 'ab' * 32
        mock_blockchain.w3.eth.get_block.return_value = {
            'number': 1,
            'transactions': [{
                'to': '0x' + '0' * 40,
                'input': Web3.to_hex(text=f'data_share:{digest}'),
                'hash': b'abc'
            }]
        }
        assert not compliance_manager.verify_compliance('data_share', digest)
        assert compliance_manager.get_compliance_history()[0]['hash'] == digest

    def test_update_blockchain_interface(self, compliance_manager):
        """Test updating blockchain interface."""
        new_blockchain = Mock()
        compliance_manager.update_blockchain_interface(new_blockchain)
        assert compliance_manager.blockchain == new_blockchain

    def test_verify_compliance_not_found(self, compliance_manager):
        """Test verification when event is not found."""
        # Mock empty blocks
        mock_block = {'number': 100, 'transactions': []}
        compliance_manager.blockchain.w3.eth.get_block.return_value = mock_block

        result = compliance_manager.verify_compliance('data_share', 'nonexistent')

        assert result is False

    def test_get_compliance_history_empty(self, compliance_manager):
        """Test getting compliance history when empty."""
        mock_block = {'number': 100, 'transactions': []}
        compliance_manager.blockchain.w3.eth.get_block.return_value = mock_block

        history = compliance_manager.get_compliance_history()

        assert history == []

    def test_get_compliance_history_with_filters(self, compliance_manager):
        """Test getting compliance history with filters."""
        mock_block = {'number': 100, 'transactions': []}
        compliance_manager.blockchain.w3.eth.get_block.return_value = mock_block

        history = compliance_manager.get_compliance_history(filters=['data_share'])

        assert isinstance(history, list)
