"""CIDv1 (raw codec, sha2-256 multihash) content identifiers for stored payloads."""

import base64
import hashlib

_CID_VERSION = 0x01
_RAW_CODEC = 0x55
_SHA2_256 = 0x12


def cid_for_bytes(data: bytes) -> str:
    """Return the base32 CIDv1 (raw, sha2-256) for a payload."""
    digest = hashlib.sha256(data).digest()
    cid_bytes = bytes((_CID_VERSION, _RAW_CODEC, _SHA2_256, len(digest))) + digest
    return 'b' + base64.b32encode(cid_bytes).decode('ascii').rstrip('=').lower()
