import os
import sys
from unittest.mock import Mock

import pytest
import rlp
from eth_account import Account
from eth_account.typed_transactions import TypedTransaction
from hexbytes import HexBytes

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'datamgmtnode'))

from datamgmtnode.blockchain.evm_blockchain_interface import EVMBlockchainInterface


@pytest.fixture
def iface():
    # Throwaway key generated per test run; never funded, never used on a network.
    acct = Account.create()
    interface = EVMBlockchainInterface('http://127.0.0.1:1', acct.key.hex())
    interface.account = acct
    interface.w3 = Mock()
    interface.w3.eth.chain_id = 31337
    interface.w3.eth.get_block.return_value = {}
    # Use the real eth-account signer so the SignedTransaction attribute name
    # matches whatever eth-account version is installed.
    interface.w3.eth.account = Account
    interface.w3.eth.send_raw_transaction.return_value = HexBytes(b'\x12' * 32)
    return interface


def test_send_transaction_signs_and_returns_prefixed_hash(iface):
    tx = {
        'to': iface.account.address,
        'value': 0,
        'gas': 21000,
        'gasPrice': 1,
        'nonce': 0,
        'chainId': 31337,
    }

    tx_hash = iface.send_transaction(tx)

    assert tx_hash == '0x' + '12' * 32
    raw = iface.w3.eth.send_raw_transaction.call_args[0][0]
    assert isinstance(raw, (bytes, bytearray))
    assert len(raw) > 0


def test_send_transaction_fills_missing_fields(iface):
    iface.w3.eth.get_transaction_count.return_value = 7
    iface.w3.eth.estimate_gas.return_value = 21000
    iface.w3.eth.gas_price = 2

    tx = {'to': iface.account.address, 'value': 0}
    iface.send_transaction(tx)

    assert tx['nonce'] == 7
    assert tx['gas'] == 21000
    assert tx['gasPrice'] == 2

    raw = iface.w3.eth.send_raw_transaction.call_args.args[0]
    # Legacy tx RLP: [nonce, gasPrice, gas, to, value, data, v, r, s]
    v = int.from_bytes(rlp.decode(bytes(raw))[6], 'big')
    assert (v - 35) // 2 == 31337  # EIP-155 encodes chain ID in v
    assert Account.recover_transaction(raw) == iface.account.address


@pytest.mark.parametrize('base_fee, fees', [(0, {'gasPrice': 1}), (100, {})])
def test_send_transaction_uses_dynamic_fees(iface, base_fee, fees):
    iface.w3.eth.get_block.return_value = {'baseFeePerGas': base_fee}
    iface.w3.eth.max_priority_fee = 3
    tx = {'to': iface.account.address, 'gas': 21000, 'nonce': 0, **fees}

    iface.send_transaction(tx)

    iface.w3.eth.get_block.assert_called_once_with('latest')
    raw = iface.w3.eth.send_raw_transaction.call_args.args[0]
    signed = TypedTransaction.from_bytes(HexBytes(raw)).as_dict()
    assert signed['type'] == 2
    assert signed['chainId'] == 31337
    assert signed['maxPriorityFeePerGas'] == 3
    assert signed['maxFeePerGas'] == 2 * base_fee + 3
    assert 'gasPrice' not in tx
    assert Account.recover_transaction(raw) == iface.account.address


def test_send_transaction_rejects_wrong_chain(iface):
    tx = {'to': iface.account.address, 'gas': 21000, 'nonce': 0,
          'gasPrice': 1, 'chainId': 42}
    with pytest.raises(ValueError, match='chainId'):
        iface.send_transaction(tx)
    iface.w3.eth.send_raw_transaction.assert_not_called()
