import base64
import hashlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import aiohttp.web
import pytest
from aiohttp.test_utils import TestClient, TestServer

from datamgmtnode.api.dashboard_api import DashboardAPI
from datamgmtnode.api.external_api import ExternalAPI
from datamgmtnode.dashboard.event_bus import EventType
from datamgmtnode.services.content_id import cid_for_bytes
from datamgmtnode.services.node import Node

HELLO_CID = 'bafkreibm6jg3ux5qumhcn2b3flc3tyu6dmlb4xa7u5bf44yegnrjhc4yeq'
HELLO_HASH = '2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824'
RECIPIENT = '0x' + '1' * 40


def test_cid_for_hello_matches_ipfs():
    assert cid_for_bytes(b'hello') == HELLO_CID


def test_cid_encodes_raw_sha256_multihash():
    cid = cid_for_bytes(b'hello')
    assert cid.startswith('b')
    encoded = cid[1:].upper()
    raw = base64.b32decode(encoded + '=' * (-len(encoded) % 8))
    assert raw[:4] == bytes((0x01, 0x55, 0x12, 0x20))
    assert raw[4:] == hashlib.sha256(b'hello').digest()


def test_cid_is_deterministic_and_payload_specific():
    assert cid_for_bytes(b'hello') == cid_for_bytes(b'hello')
    assert cid_for_bytes(b'hello') != cid_for_bytes(b'world')


def make_node():
    node = object.__new__(Node)
    node.config = SimpleNamespace(node_signature='sig', node_id='node1')
    node.authorization_module = Mock()
    node.authorization_module.authorize_transfer.return_value = True
    node.data_manager = Mock()
    node.p2p_network = SimpleNamespace(send_data=AsyncMock())
    node.compliance_manager = Mock()
    node.compliance_manager.record_compliance_event.return_value = 'tx1'
    node.event_bus = Mock()
    node.event_bus.publish = AsyncMock()
    return node


@pytest.mark.asyncio
async def test_share_data_records_hash_and_cid_in_events():
    node = make_node()
    tx_hash = await node.share_data('hello', RECIPIENT)

    assert tx_hash == 'tx1'
    node.data_manager.store_data.assert_called_once_with(HELLO_HASH, 'hello')
    node.p2p_network.send_data.assert_awaited_once_with(HELLO_HASH, 'hello')
    _, event_data = node.compliance_manager.record_compliance_event.call_args.args
    assert event_data['data_hash'] == HELLO_HASH
    assert event_data['cid'] == HELLO_CID
    event = node.event_bus.publish.call_args.args[0]
    assert event.type is EventType.DATA_SHARED
    assert event.data['data_hash'] == HELLO_HASH
    assert event.data['cid'] == HELLO_CID


def test_hash_and_cid_use_stored_bytes():
    node = make_node()
    assert node._hash_data(b'hello') == HELLO_HASH
    assert node._hash_data('hello') == HELLO_HASH
    assert node._content_id(b'hello') == HELLO_CID
    assert node._content_id('hello') == HELLO_CID


async def share_response(app, path, headers=None):
    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        response = await client.post(
            path, json={'data': 'hello', 'recipient': RECIPIENT}, headers=headers or {}
        )
        return response.status, await response.json()
    finally:
        await client.close()


def mock_share_node(**config):
    node = Mock()
    node.config = SimpleNamespace(node_id='node1', api_key='s3cret', **config)
    node.share_data = AsyncMock(return_value='tx1')
    node._hash_data = lambda data: hashlib.sha256(data.encode()).hexdigest()
    node._content_id = lambda data: cid_for_bytes(data.encode())
    return node


@pytest.mark.asyncio
async def test_external_share_data_response_includes_cid():
    node = mock_share_node()
    api = ExternalAPI(node)
    app = aiohttp.web.Application(middlewares=[api.error_middleware])
    app.router.add_post('/share_data', api.share_data)

    status, body = await share_response(app, '/share_data', {'X-API-Key': 's3cret'})

    assert status == 201
    assert body['tx_hash'] == 'tx1'
    assert body['data_hash'] == HELLO_HASH
    assert body['cid'] == HELLO_CID


@pytest.mark.asyncio
async def test_dashboard_share_data_response_includes_cid():
    node = mock_share_node()
    api = DashboardAPI(node, event_bus=Mock())
    app = aiohttp.web.Application(middlewares=[api._error_middleware])
    app.router.add_post('/api/share_data', api._handle_share_data)

    status, body = await share_response(app, '/api/share_data')

    assert status == 201
    assert body['tx_hash'] == 'tx1'
    assert body['data_hash'] == HELLO_HASH
    assert body['cid'] == HELLO_CID
