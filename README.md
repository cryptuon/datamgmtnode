# DataMgmt Node

[![CI](https://github.com/cryptuon/datamgmtnode/actions/workflows/ci.yml/badge.svg)](https://github.com/cryptuon/datamgmtnode/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/cryptuon/datamgmtnode)](LICENSE)

**[🌐 Site](https://datamgmtnode.cryptuon.com/) · [📚 Docs](https://docs.cryptuon.com/datamgmtnode/) · [🗺️ Roadmap](./ROADMAP.md) · [🔬 Cryptuon Research](https://github.com/cryptuon)**

Enterprise data-sharing node in Python: encrypted payloads over a Kademlia DHT, audit hashes anchored on EVM chains.

DataMgmt Node combines an **EVM-compatible blockchain**, a **Kademlia DHT peer-to-peer network**, and **Fernet encryption** into a reference architecture for auditable data sharing. Each data share is hashed and written to the chain as a transaction memo, so the record of that share is tamper-evident. That is the kind of provenance tokenized real-world assets (RWA) and regulated data need. The project is Alpha: see [Current status](#current-status-december-2026) for what works today and what does not yet.

Python · EVM · MIT-licensed.

## Why this matters in 2026

The 2026 enterprise-blockchain conversation has moved past "put a database on a chain." The pressure now is **verifiable provenance**: proving *where data came from, who touched it, and that it hasn't been altered* — without handing everything to a single centralized platform.

- **RWA tokenization needs a paper trail.** A tokenized bond, invoice, carbon credit, or property title is only as trustworthy as the off-chain data backing it. DataMgmt Node is designed to let the documents, valuations, and attestations behind a token be shared under encryption while their integrity is anchored on-chain, so a token's underlying data has a tamper-evident lineage. RWA-specific integrations are planned (see [`ROADMAP.md`](./ROADMAP.md)), not built.
- **Regulated data sharing is a compliance problem, not just a storage problem.** Healthcare, financial-services, and supply-chain data must be shared across organizational boundaries *and* leave an audit trail that survives disputes and examinations. Recording a SHA-256 hash of each compliance event on-chain turns "trust our logs" into "verify the hash."
- **Centralized audit logs can be edited by their owner.** The party that controls the log controls the truth. Anchoring event hashes to an EVM chain removes that single point of trust — logs become append-only and independently verifiable.
- **Decentralized ≠ ungoverned.** DataMgmt Node pairs a P2P data layer with encryption-at-rest, key rotation, and on-chain compliance recording, so decentralization and governance coexist.

The system is Alpha-stage (see [`ROADMAP.md`](./ROADMAP.md) for the production path). Today it is a reference architecture for provenance-first data sharing. Several pieces still need work before the full share-and-verify flow runs end to end; they are listed below and tracked as issues.

## Current status (December 2026)

Works today, with unit tests run in CI:

- Kademlia DHT networking with peer persistence, health checks, peer exchange and re-bootstrap.
- Fernet encryption of payloads before they enter the DHT, with PBKDF2-protected, versioned keys on disk.
- Writing compliance-event hashes to an EVM chain as transaction memos.
- Internal, external and dashboard HTTP APIs with input validation and rate limiting, plus a Terminal UI.

Known gaps (help welcome):

- `share_data` rejects requests on a fresh node because the authorization model is unfinished ([#4](https://github.com/cryptuon/datamgmtnode/issues/4)).
- Payloads are encrypted with the sending node's own key, so a recipient cannot decrypt them yet, and the local LevelDB copy is plaintext ([#7](https://github.com/cryptuon/datamgmtnode/issues/7)).
- `verify_data` cannot confirm a share yet, and history lookups only scan the latest 1,000 blocks ([#6](https://github.com/cryptuon/datamgmtnode/issues/6)).
- The dashboard API (port 8082) has no authentication; keep it off public networks ([#5](https://github.com/cryptuon/datamgmtnode/issues/5)).
- The payment flow and custom-token issuance are incomplete ([#8](https://github.com/cryptuon/datamgmtnode/issues/8), [#9](https://github.com/cryptuon/datamgmtnode/issues/9)).

All open work: [issues](https://github.com/cryptuon/datamgmtnode/issues) and the [roadmap board](https://github.com/orgs/cryptuon/projects/1).

**Token:** none. This project has no token, and none is planned. Its token features handle ERC-20s you bring or issue yourself; none of them is a DataMgmt Node token.

## Features

- **EVM blockchain integration** — anchor compliance events (and, once [#8](https://github.com/cryptuon/datamgmtnode/issues/8) lands, settle token payments) on any EVM-compatible chain (Ethereum L1 or, recommended, an L2 like Base/Polygon/Arbitrum — see [`ROADMAP.md`](./ROADMAP.md)).
- **Kademlia DHT P2P network** — decentralized key-value storage with automatic peer discovery, peer-exchange, health monitoring, and re-bootstrap. No central data server.
- **Encryption in the DHT** — data is encrypted with Fernet (AES-128-CBC + HMAC) before it enters the DHT. Today the key is the sending node's own key; recipient decryption is in progress ([#7](https://github.com/cryptuon/datamgmtnode/issues/7)). Encryption keys are themselves encrypted at rest with a master password via PBKDF2-HMAC-SHA256 (480,000 iterations) and support **versioned rotation**.
- **On-chain audit trail** — each data share is SHA-256 hashed and written on-chain as a transaction memo. `get_compliance_history` lists recent events; `verify_data` lookups are being fixed ([#6](https://github.com/cryptuon/datamgmtnode/issues/6)).
- **Token & payment layer** (in progress) — balance queries and transfers for the native token and registered ERC-20s; per-share payments and custom token issuance are not finished ([#8](https://github.com/cryptuon/datamgmtnode/issues/8), [#9](https://github.com/cryptuon/datamgmtnode/issues/9)).
- **Persistent local storage** — LevelDB (via `plyvel`) for node data, SQLite for structured records.
- **Plugin system** — extend node behavior without forking core.
- **Multiple interfaces** — internal API, external API, a web dashboard API, and a built-in Terminal UI (`--tui`).

## Prerequisites

- Python 3.11+
- [Poetry](https://python-poetry.org/) (recommended) or pip
- An EVM RPC endpoint (Infura, Alchemy, or your own node — an L2 endpoint is recommended, see the roadmap)

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/cryptuon/datamgmtnode.git
   cd datamgmtnode
   ```

2. Install dependencies with Poetry:
   ```bash
   poetry install
   ```

   > On some platforms `plyvel` (LevelDB) requires the LevelDB system library. On Debian/Ubuntu: `apt-get install libleveldb-dev`. On macOS: `brew install leveldb`.

## Configuration

Configuration is loaded from environment variables. Copy the template and edit it:

```bash
cp .env.example .env
```

Key settings in `.env`:

```bash
# Security — protects encryption keys at rest
KEY_MASTER_PASSWORD=your-strong-master-password-here

# Blockchain — an L2 RPC is recommended for production (see ROADMAP.md)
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

# External API key: clients send it as the X-API-Key header.
# If unset, the external data endpoints reject every request.
API_KEY=
```

See `.env.example` for the full list of options.

## Usage

Run the tests:

```bash
poetry run pytest tests/ -v
```

Start the node (server mode):

```bash
poetry run python datamgmtnode/main.py
```

On startup the node exposes:

- **Internal API:** `http://localhost:8080`
- **External API:** `http://0.0.0.0:8081`
- **Dashboard API:** `http://localhost:8082` (disable with `--no-dashboard`)
- **P2P port:** `8000` (configurable)

Launch the Terminal UI instead of server mode:

```bash
poetry run python datamgmtnode/main.py --tui
```

## API Endpoints

### Internal API

- `GET /balance/{address}` — get the token balance of an address
- `POST /transfer` — transfer tokens

### External API

All external data endpoints require the `X-API-Key` header to match `API_KEY`.

- `POST /share_data` — encrypt and share data across the P2P network
- `GET /verify_data/{data_hash}` — verify the integrity of shared data
- `GET /compliance_history` — retrieve recent on-chain compliance/audit events

## Extending Functionality

Add new features via plugins in the `plugins/` directory. Each plugin is a Python module exposing a class that hooks into the node's plugin manager.

## Security Considerations

- Store `PRIVATE_KEY` and `KEY_MASTER_PASSWORD` in a secrets manager or HSM — never commit them. See [`ROADMAP.md`](./ROADMAP.md#cheapest-path-to-production) for key-management guidance.
- Serve all API endpoints over HTTPS in production. Set `API_KEY` for the external API, and do not expose the dashboard API (port 8082) until it has authentication ([#5](https://github.com/cryptuon/datamgmtnode/issues/5)).
- Set `KEY_MASTER_PASSWORD`; without it, keys fall back to a built-in default password ([#10](https://github.com/cryptuon/datamgmtnode/issues/10)).
- `KeyManager` stores versioned keys, but rotation is not wired into the node yet ([#25](https://github.com/cryptuon/datamgmtnode/issues/25)); do not rotate keys on a node holding data you need.
- Keep dependencies patched; run a security audit before handling real regulated data.

## Roadmap & Production Path

DataMgmt Node is **Alpha**. Before it touches regulated or asset-backing data in production, read [`ROADMAP.md`](./ROADMAP.md) — it covers the vision, milestones, and a concrete **[cheapest path to production](./ROADMAP.md#cheapest-path-to-production)** (which EVM L2 to anchor on, key management, compliance controls, and DHT reliability).

## Contributing

Contributions are welcome. Start with [`CONTRIBUTING.md`](./CONTRIBUTING.md) and [`AGENTS.md`](./AGENTS.md) (commands, layout, conventions). Issues labelled [`good first issue`](https://github.com/cryptuon/datamgmtnode/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) and [`agent-ready`](https://github.com/cryptuon/datamgmtnode/issues?q=is%3Aissue+is%3Aopen+label%3Aagent-ready) are scoped with file pointers; questions go to [Discussions](https://github.com/cryptuon/datamgmtnode/discussions). Report vulnerabilities privately (see [`SECURITY.md`](./SECURITY.md)).

## Contributors

Thanks to everyone who has contributed. Pick an issue labelled [`good first issue`](https://github.com/cryptuon/datamgmtnode/issues?q=is%3Aopen+label%3A%22good+first+issue%22)
or browse the [roadmap board](https://github.com/orgs/cryptuon/projects/1) to join them.

[![Contributors](https://contrib.rocks/image?repo=cryptuon/datamgmtnode)](https://github.com/cryptuon/datamgmtnode/graphs/contributors)

See the [org-wide contributors wall](https://github.com/cryptuon/.github/blob/main/CONTRIBUTORS.md).

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

## Part of Cryptuon Research

`datamgmtnode` is one of [20 open-source blockchain-infrastructure projects](https://www.cryptuon.com/projects) from **[Cryptuon Research](https://www.cryptuon.com)** — blockchain theory, shipped as protocols.

**Related projects:** [SolanaVault](https://solanavault.cryptuon.com/) · [Switchboard](https://switchboard.cryptuon.com/) · [blockchain-compression](https://blockchain-compression.cryptuon.com/)

Docs: [docs.cryptuon.com/datamgmtnode](https://docs.cryptuon.com/datamgmtnode/) · Contact: [contact@cryptuon.com](mailto:contact@cryptuon.com)
