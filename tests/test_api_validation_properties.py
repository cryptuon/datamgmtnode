import os
import sys

from hypothesis import given, strategies as st

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'datamgmtnode'))

from datamgmtnode.api.validation import (
    ValidationError,
    ValidatedShareDataRequest,
    ValidatedTransferRequest,
    validate_amount,
    validate_data,
    validate_eth_address,
    validate_filters,
    validate_hash,
    validate_share_data_request,
    validate_string,
    validate_transfer_request,
)


JSON_SCALARS = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(),
    st.floats(allow_nan=True, allow_infinity=True),
    st.text(),
)
JSON_VALUES = st.recursive(
    JSON_SCALARS,
    lambda children: st.one_of(
        st.lists(children, max_size=5),
        st.dictionaries(st.text(max_size=20), children, max_size=5),
    ),
    max_leaves=10,
)


@given(JSON_VALUES)
def test_validate_eth_address(value):
    try:
        result = validate_eth_address(value)
    except ValidationError:
        return
    assert isinstance(result, str)
    assert len(result) == 42 and result.startswith("0x")


@given(JSON_VALUES)
def test_validate_amount(value):
    try:
        result = validate_amount(value)
    except ValidationError:
        return
    assert isinstance(result, int) and not isinstance(result, bool)
    assert 0 < result <= 10 ** 30


@given(JSON_VALUES)
def test_validate_data(value):
    try:
        result = validate_data(value)
    except ValidationError:
        return
    assert isinstance(result, str)
    assert 0 < len(result) <= 1024 * 1024


@given(JSON_VALUES)
def test_validate_string(value):
    try:
        result = validate_string(value, "field")
    except ValidationError:
        return
    assert isinstance(result, str)
    assert 0 < len(result) <= 10000


@given(JSON_VALUES)
def test_validate_hash(value):
    try:
        result = validate_hash(value)
    except ValidationError:
        return
    assert isinstance(result, str)
    assert len(result) == 64 and all(c in "0123456789abcdef" for c in result)


@given(JSON_VALUES)
def test_validate_filters(value):
    try:
        result = validate_filters(value)
    except ValidationError:
        return
    assert result is None or (
        isinstance(result, list)
        and all(isinstance(f, str) and f for f in result)
    )


@given(JSON_VALUES)
def test_validate_transfer_request(value):
    try:
        result = validate_transfer_request(value)
    except ValidationError:
        return
    assert isinstance(result, ValidatedTransferRequest)
    assert 0 < result.amount <= 10 ** 30


@given(JSON_VALUES)
def test_validate_share_data_request(value):
    try:
        result = validate_share_data_request(value)
    except ValidationError:
        return
    assert isinstance(result, ValidatedShareDataRequest)
    if result.payment_amount is not None:
        assert 0 < result.payment_amount <= 10 ** 30
