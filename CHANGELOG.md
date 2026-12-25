# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

No version has been tagged yet. The node currently provides:

### Added

- Payloads are identified by a CIDv1 (raw, sha2-256) alongside the existing hex digest; `share_data` responses and compliance events include the `cid` (#42).
- Kademlia DHT networking with peer persistence, health checks, peer exchange and re-bootstrap.
- Fernet encryption of payloads before they enter the DHT, with PBKDF2-protected, versioned keys on disk.
- Compliance-event hashes written to an EVM chain as transaction memos.
- Internal, external and dashboard HTTP APIs with input validation and rate limiting, a web dashboard and a Terminal UI (`--tui`).
- Plugin system for extending node behaviour.
- GitHub Actions CI for the pytest suite and the dashboard build.

### Fixed

- Stopping the node shuts down every plugin even if one of them raises, and logs the failing plugin (#69).
- The external API key check fails closed.
- Transactions are signed with the locked `eth-account` version.
- The dashboard build includes `terser`, which its Vite minify setting requires.

[Unreleased]: https://github.com/cryptuon/datamgmtnode/commits/main
