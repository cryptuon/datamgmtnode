import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import aiohttp.web
import pytest
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'datamgmtnode'))

from datamgmtnode.api.external_api import ExternalAPI

DATA_HASH = 'a' * 64


def make_api(api_key):
    node = Mock()
    node.config = SimpleNamespace(node_id='node1', api_key=api_key)
    node.get_shared_data = AsyncMock(return_value='payload')
    return ExternalAPI(node), node


async def make_client(api):
    app = aiohttp.web.Application(middlewares=[api.error_middleware])
    app.router.add_get('/data/{data_hash}', api.get_data)
    client = TestClient(TestServer(app))
    await client.start_server()
    return client


@pytest.mark.parametrize('configured,sent', [
    (None, None),          # nothing configured, nothing sent: used to be allowed
    (None, 'node1'),       # node_id is public and must not work as a credential
    ('s3cret', None),      # key configured, header missing
    ('s3cret', 'wrong'),   # wrong key
    ('s3cret', 'node1'),
])
def test_verify_api_access_denies(configured, sent):
    api, _ = make_api(configured)
    assert api._verify_api_access(sent) is False


def test_verify_api_access_accepts_configured_key():
    api, _ = make_api('s3cret')
    assert api._verify_api_access('s3cret') is True


@pytest.mark.asyncio
async def test_get_data_without_key_is_401():
    api, node = make_api(None)
    client = await make_client(api)
    try:
        resp = await client.get(f'/data/{DATA_HASH}')
        assert resp.status == 401
        node.get_shared_data.assert_not_called()
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_get_data_with_key_is_200():
    api, node = make_api('s3cret')
    client = await make_client(api)
    try:
        resp = await client.get(f'/data/{DATA_HASH}', headers={'X-API-Key': 's3cret'})
        assert resp.status == 200
        assert (await resp.json())['data'] == 'payload'
    finally:
        await client.close()
