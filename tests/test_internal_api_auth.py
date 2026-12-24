import os
import sys
from unittest.mock import Mock, patch

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'datamgmtnode'))

from datamgmtnode.api.internal_api import InternalAPI

ADDRESS = '0x' + '1' * 40
PAYLOADS = {
    '/transfer': {'from': ADDRESS, 'to': '0x' + '2' * 40, 'amount': 1, 'token': ADDRESS},
    '/tokens': {'address': ADDRESS, 'abi': [{'type': 'function'}]},
}


@pytest_asyncio.fixture
async def internal_api():
    node = Mock()
    node.config.api_key = 's3cret'
    node.payment_processor.process_payment.return_value = (True, 'tx')
    api = InternalAPI(node)
    with patch('aiohttp.web.TCPSite.start'):
        await api.start()
    try:
        async with TestClient(TestServer(api.runner.app)) as client:
            yield client, node
    finally:
        await api.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize('path', PAYLOADS)
@pytest.mark.parametrize('configured,sent,content_type,status', [
    ('s3cret', None, 'application/json', 401),
    ('s3cret', 'wrong', 'application/json', 401),
    (None, 's3cret', 'application/json', 401),
    ('s3cret', None, 'text/plain', 415),
    ('s3cret', 's3cret', 'text/plain', 415),
])
async def test_post_denied(internal_api, path, configured, sent, content_type, status):
    client, node = internal_api
    node.config.api_key = configured
    headers = {'Content-Type': content_type}
    if sent:
        headers['X-API-Key'] = sent
    response = await client.post(path, json=PAYLOADS[path], headers=headers)
    assert response.status == status
    assert 'error' in await response.json()
    node.payment_processor.process_payment.assert_not_called()
    node.token_manager.add_supported_token.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize('path,status', [('/transfer', 200), ('/tokens', 201)])
async def test_post_allowed(internal_api, path, status):
    client, node = internal_api
    headers = {'X-API-Key': 's3cret', 'Content-Type': 'application/json; charset=utf-8'}
    response = await client.post(path, json=PAYLOADS[path], headers=headers)
    assert response.status == status
    assert (await response.json())['success'] is True


@pytest.mark.asyncio
async def test_health_without_key(internal_api):
    client, _ = internal_api
    response = await client.get('/health')
    assert response.status == 200
