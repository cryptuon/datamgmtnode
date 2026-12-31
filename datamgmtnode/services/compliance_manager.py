import hashlib
import json
import re

from hexbytes import HexBytes
from web3 import Web3


def _event_memo(event_type: str, event_data: object) -> str:
    encoded = json.dumps(event_data, sort_keys=True, separators=(',', ':'))
    event_hash = hashlib.sha256(encoded.encode('utf-8')).hexdigest()
    if event_type == 'data_share' and isinstance(event_data, dict) and 'data_hash' in event_data:
        return f"data_share:{event_data['data_hash']}:{event_hash}"
    return f"{event_type}:{event_hash}"


def _read_memo(tx) -> str:
    if tx['to'] != '0x' + '0' * 40:
        return ''
    try:
        return HexBytes(tx['input']).decode('utf-8')
    except UnicodeDecodeError:
        return ''


class ComplianceManager:
    def __init__(self, blockchain_interface):
        self.blockchain = blockchain_interface

    def update_blockchain_interface(self, new_blockchain_interface):
        self.blockchain = new_blockchain_interface

    def record_compliance_event(self, event_type, event_data):
        memo = _event_memo(event_type, event_data)
        tx_data = {
            'from': self.blockchain.account.address,
            'to': self.blockchain.w3.to_checksum_address('0x' + '0' * 40),  # Zero address
            'data': self.blockchain.w3.to_hex(text=memo)
        }
        tx_hash = self.blockchain.send_transaction(tx_data)
        return tx_hash

    def verify_compliance(self, event_type, event_data):
        if event_type == 'data_share' and isinstance(event_data, str):
            pattern = re.compile(rf'data_share:{re.escape(event_data)}:[0-9a-f]{{64}}')
        else:
            pattern = re.compile(re.escape(_event_memo(event_type, event_data)))
        latest_block = self.blockchain.w3.eth.get_block('latest')
        for i in range(latest_block['number'], max(0, latest_block['number'] - 1000), -1):
            block = self.blockchain.w3.eth.get_block(i, full_transactions=True)
            for tx in block['transactions']:
                if pattern.fullmatch(_read_memo(tx)):
                    return True
        return False

    def get_compliance_history(self, filters=None):
        # Retrieve compliance events from the blockchain based on optional filters
        # This is a simplified version and might need to be adjusted based on your specific blockchain setup
        events = []
        latest_block = self.blockchain.w3.eth.get_block('latest')
        for i in range(latest_block['number'], max(0, latest_block['number'] - 1000), -1):
            block = self.blockchain.w3.eth.get_block(i, full_transactions=True)
            for tx in block['transactions']:
                memo = _read_memo(tx)
                if ':' in memo:
                    event_type, event_hash = memo.split(':', 1)
                    if event_type == 'data_share':
                        event_hash = event_hash.rsplit(':', 1)[-1]
                    if filters is None or event_type in filters:
                        events.append({
                            'type': event_type,
                            'hash': event_hash,
                            'block': i,
                            'tx_hash': Web3.to_hex(HexBytes(tx['hash']))
                        })
        return events
