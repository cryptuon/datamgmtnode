<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-dark.svg">
    <img src=".github/assets/banner-light.svg" alt="DataMgmt Node: enterprise data sharing over a Kademlia DHT with audit hashes anchored on EVM chains" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/cryptuon/datamgmtnode/actions/workflows/ci.yml"><img src="https://github.com/cryptuon/datamgmtnode/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/status-alpha-orange" alt="Status: alpha">
  <img src="https://img.shields.io/badge/token-none-lightgrey" alt="Token: none">
  <a href="https://github.com/cryptuon/datamgmtnode/issues?q=is%3Aopen+label%3A%22good+first+issue%22"><img src="https://img.shields.io/github/issues/cryptuon/datamgmtnode/good%20first%20issue?label=good%20first%20issues" alt="Good first issues"></a>
  <a href="https://github.com/cryptuon/datamgmtnode/discussions"><img src="https://img.shields.io/github/discussions/cryptuon/datamgmtnode" alt="Discussions"></a>
  <img src="https://img.shields.io/badge/python-3.11%20%7C%203.12-3776AB" alt="Python 3.11 | 3.12">
</p>

<p align="center">
  <a href="https://docs.cryptuon.com/datamgmtnode/">Docs</a> ·
  <a href="https://datamgmtnode.cryptuon.com/">Website</a> ·
  <a href="https://github.com/orgs/cryptuon/projects/1">Roadmap board</a> ·
  <a href="https://github.com/cryptuon/datamgmtnode/discussions">Discussions</a> ·
  <a href="CONTRIBUTING.md">Contributing</a> ·
  <a href="https://github.com/cryptuon/talent">Talent hub</a>
</p>

## What and why

DataMgmt Node is a Python node for sharing data between organisations: payloads are Fernet-encrypted before they go
into a **Kademlia DHT**, and a SHA-256 hash of each share is written to an **EVM chain** as a transaction memo, so the
record of the share is tamper-evident. It is a reference architecture for teams that need provenance for regulated
data or for the documents behind tokenized real-world assets (RWA), without trusting one party's editable audit log.
It is **alpha**: the building blocks work and are tested, but the full share-and-verify flow does not run end to end yet.

<p align="center"><img src=".github/assets/terminal.svg" alt="Terminal session: datamgmtnode key-manager and compliance tests passing" width="860"></p>

<sub>Recorded from the real test suite (`.github/assets/terminal.json`). The key-rotation tests cover `KeyManager` itself; the node does not use rotation yet ([#25](https://github.com/cryptuon/datamgmtnode/issues/25)).</sub>

## Status (December 2026)

**Works today** (unit tests run in CI on Python 3.11 and 3.12):

- Kademlia DHT networking with peer persistence, health checks, peer exchange and re-bootstrap.
- Fernet encryption of payloads before they enter the DHT, with PBKDF2-protected, versioned keys on disk.
- Writing compliance-event hashes to an EVM chain as transaction memos.
- Internal, external and dashboard HTTP APIs with input validation and rate limiting, a Vue dashboard and a Terminal UI.

**Known gaps** (help welcome):

- `share_data` rejects requests on a fresh node because the authorization model is unfinished ([#4](https://github.com/cryptuon/datamgmtnode/issues/4)).
- `verify_data` and compliance history only scan the latest 1,000 blocks.
- The dashboard API (port 8082) has no authentication; keep it off public networks ([#5](https://github.com/cryptuon/datamgmtnode/issues/5)).
- The payment flow and custom-token issuance are incomplete; `contracts/ERC20Token.json` has empty bytecode ([#8](https://github.com/cryptuon/datamgmtnode/issues/8), [#9](https://github.com/cryptuon/datamgmtnode/issues/9)).

**Encryption limitations** (read before putting real data in it):

- Payloads are encrypted with the **sending node's own key**, and there is no key exchange yet, so a recipient cannot decrypt what it receives ([#7](https://github.com/cryptuon/datamgmtnode/issues/7)).
- The node's local LevelDB copy of shared data is stored **in plaintext**; only the DHT copy is encrypted ([#7](https://github.com/cryptuon/datamgmtnode/issues/7)).
- With `ALLOW_INSECURE_DEV_KEYS=1` and no `KEY_MASTER_PASSWORD`, keys on disk use a public default password ([#10](https://github.com/cryptuon/datamgmtnode/issues/10)).
- `KeyManager` stores versioned keys, but rotation is not wired into the node and the node encrypts with the current key directly; rotating today would orphan existing data ([#25](https://github.com/cryptuon/datamgmtnode/issues/25)).
- The on-chain memo is a plain SHA-256 of the payload (no salt), and the same hash is the public DHT key. Anyone can fetch the ciphertext by hash, and anyone who can guess a low-entropy payload can confirm it against the chain.
- Fernet is AES-128-CBC with HMAC-SHA256. There is no HSM or KMS integration; keys live on the node's disk.

All open work: [issues](https://github.com/cryptuon/datamgmtnode/issues) and the [roadmap board](https://github.com/orgs/cryptuon/projects/1).

**Token:** none. This project has no token, and none is planned. Its token features handle ERC-20s you bring or issue yourself; none of them is a DataMgmt Node token.

## How it works

```mermaid
sequenceDiagram
    autonumber
    participant C as Client (X-API-Key)
    participant API as api/external_api.py
    participant N as services/node.py
    participant A as services/authorisation.py
    participant K as services/key_manager.py
    participant L as services/data_manager.py (LevelDB)
    participant D as network/p2p_network.py (Kademlia DHT)
    participant CM as services/compliance_manager.py
    participant E as blockchain/evm_blockchain_interface.py
    C->>API: POST /share_data
    API->>N: share_data(data, recipient)
    N->>A: authorize_transfer (unfinished, issue 4)
    N->>L: store plaintext copy (issue 7)
    N->>D: send_data(hash, data)
    D->>K: encrypt with node's own Fernet key
    D-->>D: DHT set(hash, ciphertext)
    N->>CM: record_compliance_event(data_share)
    CM->>E: tx memo data_share:data_hash:event_hash to zero address
    E-->>N: compliance tx hash
    N-->>C: tx hash
    Note over C,E: verify_data checks for the data hash in the last 1,000 blocks
    Note over N,K: Recipient decryption via key exchange is planned (issue 7)
```

The dashboard API (`api/dashboard_api.py`, REST and WebSocket), the Vue dashboard in `web/` and the Textual UI in
`datamgmtnode/tui/` read node state through the same `Node` object. Plugins are loaded from `plugins/` by
`services/plugin_manager.py`. Payments go through `services/payment_processor.py` and `services/token_manager.py`
(in progress, [#8](https://github.com/cryptuon/datamgmtnode/issues/8)).

## Features

| Feature | Status | Link |
|---|---|---|
| Kademlia DHT P2P network: peer persistence, health checks, peer exchange, re-bootstrap | ✅ works | [`network/p2p_network.py`](datamgmtnode/network/p2p_network.py) |
| Fernet encryption of DHT payloads; keys PBKDF2-HMAC-SHA256 (480,000 iterations) encrypted at rest | ✅ works | [`services/key_manager.py`](datamgmtnode/services/key_manager.py) |
| On-chain audit memo on any EVM chain | ✅ works | [`services/compliance_manager.py`](datamgmtnode/services/compliance_manager.py) |
| Internal, external (API key) and dashboard APIs with validation and rate limiting | ✅ works | [`datamgmtnode/api/`](datamgmtnode/api) |
| Terminal UI (`--tui`) and Vue 3 web dashboard | ✅ works | [`datamgmtnode/tui/`](datamgmtnode/tui), [`web/`](web) |
| LevelDB (via `plyvel`) and SQLite local storage | ✅ works | [`services/data_manager.py`](datamgmtnode/services/data_manager.py) |
| Plugin system | ✅ works | [`services/plugin_manager.py`](datamgmtnode/services/plugin_manager.py) |
| End-to-end `share_data` on a fresh node | 🚧 in progress | [#4](https://github.com/cryptuon/datamgmtnode/issues/4) |
| `verify_data` lookup of a recent share memo | ✅ works | [API endpoints](#api-endpoints) |
| Recipient decryption and encrypted local storage | 🚧 in progress | [#7](https://github.com/cryptuon/datamgmtnode/issues/7) |
| Dashboard API authentication | 🚧 in progress | [#5](https://github.com/cryptuon/datamgmtnode/issues/5) |
| Key rotation wired into the node | 🚧 in progress | [#25](https://github.com/cryptuon/datamgmtnode/issues/25) |
| Per-share token payments and custom ERC-20 issuance | 🚧 in progress | [#8](https://github.com/cryptuon/datamgmtnode/issues/8), [#9](https://github.com/cryptuon/datamgmtnode/issues/9) |
| L2 anchoring guidance, RWA integrations | 📋 planned | [`ROADMAP.md`](ROADMAP.md) |

## Quick start

Prerequisites: Python 3.11 or 3.12, [Poetry](https://python-poetry.org/), the LevelDB system library (for `plyvel`),
and Node 22 if you want to build the web dashboard. For a local chain, [anvil](https://book.getfoundry.sh/anvil/) works;
never point it at a funded mainnet wallet.

```bash
git clone https://github.com/cryptuon/datamgmtnode.git
cd datamgmtnode

sudo apt-get install libleveldb-dev           # macOS: brew install leveldb
poetry install --with dev --without docs
poetry run pytest tests/ -v                   # what CI runs

cd web && npm install && npm run build && cd ..   # optional: Vue dashboard (CI job "dashboard")
```

Run a node:

```bash
cp .env.example .env      # set KEY_MASTER_PASSWORD, API_KEY and a local RPC in BLOCKCHAIN_URL
poetry run datamgmtnode          # server mode
poetry run datamgmtnode --tui    # Terminal UI
```

On startup the node exposes the internal API on `http://localhost:8080`, the external API on `http://0.0.0.0:8081`,
the dashboard API on `http://localhost:8082` (disable with `--no-dashboard`) and the P2P port `8000` (configurable).

## Project layout

```text
datamgmtnode/        node package (installed as the datamgmtnode command)
  main.py            entry point, .env loading, --tui / --no-dashboard
  services/          node, key_manager, compliance_manager, authorisation, data_manager,
                     token_manager, payment_processor, plugin_manager
  blockchain/        BlockchainInterface ABC and the web3.py EVM implementation
  network/           Kademlia DHT server, peer health and peer exchange
  api/               aiohttp internal / external / dashboard APIs, validation, rate limiting
  dashboard/         event bus feeding the dashboard API
  tui/               Textual terminal UI
web/                 Vue 3 dashboard (scripts/build_dashboard.py copies the build in)
contracts/           contract artifacts (ERC20Token.json; bytecode missing, #9)
plugins/             drop-in plugin modules (empty by default)
tests/               pytest, one module per service, no network or real keys
documentation/       MkDocs source for docs.cryptuon.com/datamgmtnode
website/             Astro marketing site
deploy/, Dockerfile  hosted-site deployment
```

## Contributing

DataMgmt Node is small enough to learn in an afternoon, and most open issues are scoped with file pointers and
"Done when" criteria.

- Start with a [good first issue](https://github.com/cryptuon/datamgmtnode/issues?q=is%3Aopen+label%3A%22good+first+issue%22)
  or an [`agent-ready`](https://github.com/cryptuon/datamgmtnode/issues?q=is%3Aopen+label%3Aagent-ready) issue.
- See everything in flight on the [roadmap board](https://github.com/orgs/cryptuon/projects/1).
- Ask questions and propose ideas in [Discussions](https://github.com/cryptuon/datamgmtnode/discussions).
- Read [`AGENTS.md`](AGENTS.md) (commands, layout, conventions) and [`CONTRIBUTING.md`](CONTRIBUTING.md) (PR flow).
- Looking for longer-term involvement? See the [talent hub](https://github.com/cryptuon/talent).
- Report vulnerabilities privately (see [`SECURITY.md`](SECURITY.md)).

Cryptuon Research is community-driven, with no company behind it; mainnet deployments and any token happen only by
community consensus (see the [charter](https://github.com/cryptuon/.github/blob/main/CHARTER.md)).

### Contributors

Thanks to everyone who has contributed.

[![Contributors](https://contrib.rocks/image?repo=cryptuon/datamgmtnode)](https://github.com/cryptuon/datamgmtnode/graphs/contributors)

See the [org-wide contributors wall](https://github.com/cryptuon/.github/blob/main/CONTRIBUTORS.md).

## Reference

### Configuration

Configuration is loaded from environment variables. Copy the template with `cp .env.example .env` and set `KEY_MASTER_PASSWORD` before starting the node. Startup fails if the password is missing or empty.

For local development only, set `ALLOW_INSECURE_DEV_KEYS=1` and leave `KEY_MASTER_PASSWORD` empty to use the public default password. This also opens older key files created with that default. A configured password always takes precedence.

```bash
# Security: protects encryption keys at rest
KEY_MASTER_PASSWORD=your-strong-master-password-here

# Blockchain: an L2 RPC is recommended for production (see ROADMAP.md)
BLOCKCHAIN_TYPE=evm
BLOCKCHAIN_URL=https://mainnet.infura.io/v3/YOUR-PROJECT-ID
PRIVATE_KEY=your_private_key_here
NATIVE_TOKEN_ADDRESS=0x0000000000000000000000000000000000000000

# Storage
DB_PATH=./data/nodedb
SQLITE_DB_PATH=./data/sqlite.db

# P2P network
P2P_PORT=8000
INITIAL_PEERS=http://peer1.example.com,http://peer2.example.com

# Node identity
NODE_ID=node1
NODE_SIGNATURE=your_node_signature_here

# API key: clients send it as the X-API-Key header.
# If unset, internal POSTs and external data requests are rejected.
API_KEY=
```

See `.env.example` for the full list of options.

### API endpoints

Internal API (`localhost:8080`):

- `GET /balance/{address}`: token balance of an address
- `POST /transfer`: transfer tokens

External API (`0.0.0.0:8081`; all data endpoints require the `X-API-Key` header to match `API_KEY`):

- `POST /share_data`: encrypt and share data across the P2P network
- `GET /verify_data/{data_hash}`: look up a recent share memo by payload hash
- `GET /compliance_history`: recent on-chain compliance/audit events

Each share writes a UTF-8 memo `data_share:<data_hash>:<event_hash>` to the zero address.
The payload hash is visible on-chain. The event hash is the lowercase SHA-256 hex digest of the
UTF-8 bytes of `json.dumps(event_data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)`.
The event contains `data_hash`, `recipient`, `payment_tx_hash` (or `null`) and `timestamp`.

`verified: true` means a matching memo was found. This lookup does not authenticate the sender
or check the payload contents. Older `data_share:<event_hash>` memos remain visible in history
but lack the payload hash needed for lookup.

Full reference: [API docs](https://docs.cryptuon.com/datamgmtnode/user-guide/api-reference/).

### Extending with plugins

Add a Python module to `plugins/` exposing a `<Name>Plugin` class; `services/plugin_manager.py` loads it at startup
(directory configurable with `PLUGIN_DIR`).

### Security considerations

- Store `PRIVATE_KEY` and `KEY_MASTER_PASSWORD` in a secrets manager or HSM; never commit them. See [`ROADMAP.md`](ROADMAP.md#cheapest-path-to-production) for key-management guidance.
- On the internal API (localhost:8080), `POST /transfer` and `POST /tokens` require `Content-Type: application/json` and an `X-API-Key` header matching `API_KEY`. `GET /health` remains open.
- Serve all API endpoints over HTTPS in production. Set `API_KEY` for the external API, and do not expose the dashboard API (port 8082) until it has authentication ([#5](https://github.com/cryptuon/datamgmtnode/issues/5)).
- Keep `ALLOW_INSECURE_DEV_KEYS` unset outside local development.
- Do not rotate keys on a node holding data you need ([#25](https://github.com/cryptuon/datamgmtnode/issues/25)).
- Keep dependencies patched; run a security audit before handling real regulated data.

### Why this matters in 2026

The enterprise-blockchain conversation has moved past "put a database on a chain" to **verifiable provenance**:
proving where data came from, who touched it, and that it has not been altered, without handing everything to one
centralized platform.

- **RWA tokenization needs a paper trail.** A tokenized bond, invoice, carbon credit or property title is only as trustworthy as the off-chain data behind it. DataMgmt Node is designed to share those documents under encryption while anchoring their integrity on-chain. RWA-specific integrations are planned (see [`ROADMAP.md`](ROADMAP.md)), not built.
- **Regulated data sharing is a compliance problem, not just a storage problem.** Healthcare, financial-services and supply-chain data must cross organisational boundaries and leave an audit trail that survives disputes. Recording a SHA-256 hash of each compliance event on-chain turns "trust our logs" into "verify the hash".
- **Centralized audit logs can be edited by their owner.** Anchoring event hashes to an EVM chain makes them append-only and independently verifiable.

### Roadmap and production path

DataMgmt Node is **alpha**. Before it touches regulated or asset-backing data, read [`ROADMAP.md`](ROADMAP.md): it
covers the vision, milestones and a concrete [cheapest path to production](ROADMAP.md#cheapest-path-to-production)
(which EVM L2 to anchor on, key management, compliance controls and DHT reliability).

## License

MIT; see [LICENSE](LICENSE).

---

<p align="center">
  Part of <a href="https://www.cryptuon.com">Cryptuon Research</a>: one of
  <a href="https://www.cryptuon.com/projects">20 open-source blockchain-infrastructure projects</a>.<br>
  Related: <a href="https://solanavault.cryptuon.com/">SolanaVault</a> ·
  <a href="https://switchboard.cryptuon.com/">Switchboard</a> ·
  <a href="https://blockchain-compression.cryptuon.com/">blockchain-compression</a><br>
  Docs: <a href="https://docs.cryptuon.com/datamgmtnode/">docs.cryptuon.com/datamgmtnode</a> ·
  Contact: <a href="mailto:contact@cryptuon.com">contact@cryptuon.com</a> · MIT licensed
</p>
