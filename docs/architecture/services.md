---
title: Bundled services
type: architecture
status: active
owner: R4
updated: 2026-11-22
covers:
  - deploy/compose/
  - deploy/config/
  - deploy/third-party/
  - tools/licence_gate.py
tags: [4ce, architecture, deploy]
---

# Bundled services

The services 4CE talks to over the network. Each runs unmodified as its own container; 4CE's code never imports them (see [licences](licences.md)).

| Service | Version | Licence | Used for |
| --- | --- | --- | --- |
| PostgreSQL | 18.6 | PostgreSQL | State, cases, the ledger, the job queue ([jobs](jobs.md)), full-text search, row-level security |
| Redis | 8.10.2 | AGPL-3.0 (of its three options) | Live events, short caches, locks, the sign-in rate limit ([live state](live.md)). Jobs and run state stay in PostgreSQL, so a Redis restart loses no work. |
| MinIO | `RELEASE.2025-10-15T17-29-55Z`, built from source | AGPL-3.0 | Originals, page renders, deliverables, pack bundles |
| Prometheus | 3.15.0 | Apache-2.0 | Operations metrics |
| Grafana | 13.2.3 (OSS) | AGPL-3.0 | Operations dashboards for admins, later reached through the 4CE login |
| ClamAV | 1.5.5 | GPL-2.0-only | The malware scan of uploaded documents ([knowledge](knowledge.md#malware-scanning)) |

## Running them

```
just services  # build MinIO the first time, start everything, wait until healthy
just down      # stop everything; the data volumes are kept
```

Both read `.env` (copy [`.env.example`](../../.env.example) and replace every `change-me`; `just setup` does it with fresh secrets); the stack refuses to start without its passwords. `just services` publishes each service on `127.0.0.1` only: PostgreSQL 5432, Redis 6379, MinIO 9000 (console 9001), Prometheus 9090, Grafana 3000, clamd 3310.

The server uses PostgreSQL only when `FOURCE_DATABASE_URL` names it, and Redis only when `FOURCE_REDIS_URL` is set (both commented out in [`.env.example`](../../.env.example)); without them it runs on SQLite ([database](database.md)) and live state stays in the process ([live state](live.md)).

## How they are set up

- **[`deploy/compose/core.yml`](../../deploy/compose/core.yml)** is the stack itself. Every service sits on an internal network with no route out, runs with a read-only root file system, drops every Linux capability (adding back only what an entrypoint needs to hand its data folder to an unprivileged user, and none for ClamAV), cannot gain privileges, and has a health check. Pulled images are pinned by digest.
- **[`deploy/compose/dev.yml`](../../deploy/compose/dev.yml)** publishes the ports for development. Publishing needs a second, non-internal network, which also gives the services a route out, so it never ships in an appliance.
- **Nothing phones home.** Grafana's usage reporting, update and plugin checks, feedback links, news feed, Gravatar, external snapshots, plugin preinstalls, plugin signing-key downloads and plugin installs from its UI are off; MinIO's update check and call-home are off.
- **Configuration** lives in `deploy/config/<service>/`: Prometheus's scrape list, Grafana's provisioned Prometheus data source, PostgreSQL's app-role script, the MinIO build, and clamd's `clamd.conf`.
- **PostgreSQL's app role.** `deploy/config/postgres/10-app-role.sh` runs once on a new data volume and creates `fource_app` from `FOURCE_POSTGRES_APP_PASSWORD`: not a superuser and unable to bypass row-level security. The server connects as it; migrations run as the owner (`FOURCE_DATABASE_ADMIN_URL`). A volume created before this script has no app role; `just test-postgres` creates it, or run the script's `CREATE ROLE` line with `docker compose --env-file .env -f deploy/compose/core.yml exec postgres psql -U fource -d fource`.

## MinIO

MinIO's community edition is archived and publishes source only, so [`minio.dockerfile`](../../deploy/config/minio/minio.dockerfile) builds the last release from its upstream tag, unmodified, and fails if the tag no longer points at the recorded commit. That release gets no security patches: it is for development. The patch source for pilots is ADR-0025's decision; the options are compared in [MinIO patch source](../research/minio-patch-source.md).

4CE uses MinIO when `FOURCE_STORAGE=s3` ([file storage](storage.md)): it keeps one bucket (`FOURCE_S3_BUCKET`, `fource` by default), which `just migrate` creates when it is missing. In development 4CE connects with MinIO's root credentials, because compose gives MinIO `FOURCE_S3_ACCESS_KEY` and `FOURCE_S3_SECRET_KEY` as its root user and password; per-purpose keys and bucket policies are a WP-F-10 follow-up. CI's MinIO job builds this same image and runs `just test-minio` against it.

## ClamAV

clamd takes a file over TCP and says whether it matches a signature. 4CE speaks to it with a client of its own ([knowledge](knowledge.md#malware-scanning)) and uses it unmodified ([ADR-0049](../adr/0049-ingest-and-malware-scanning.md)).

- **Image:** `clamav/clamav-debian`, because `clamav/clamav:1.5.5` is published for `linux/amd64` alone and the Debian image has `arm64` too.
- **Only clamd runs,** as the image's `clamav` user with no added capability. Compose sets the entrypoint to `clamd` itself: the image's own entrypoint changes file owners and waits for a Unix socket, which a read-only root and a TCP-only clamd don't allow. So freshclam and the milter never start.
- **Signatures are as fresh as the pinned image.** There is no data volume and nothing updates them on a server; each 4CE update pins a newer image and brings newer ones.
- **Limits** are in [`clamd.conf`](../../deploy/config/clamav/clamd.conf), which `core/knowledge`'s tests hold to 4CE's settings. A file over a limit is reported, never passed in part.
- **No authentication:** clamd answers whoever reaches its port, so it is on the internal network only, and on `127.0.0.1` in development.
- **Health:** clamd's `PING`, after a start period of 120 s while the signatures load.

## The third-party bundle

`deploy/third-party/<image name>/` holds each service's `LICENSE` and `NOTICE` (from upstream, at the exact commit; ClamAV's differ, below), `VERSION` (the image in use, then the upstream version) and `SOURCE` (the upstream tag, commit and source archive). `just licences` fails when a service has no image name, when an image has no complete folder, when `VERSION` doesn't name the image in use, when a pulled image isn't pinned by digest, when a built image's build file records no `ARG <NAME>_COMMIT=` or its `SOURCE` doesn't record that commit, or when a folder belongs to no service.

The gate has no exception for a commercially licensed library. PyMuPDF runs only in `deploy/pdf-helper/`, a program of 4CE's own that is not a bundled service ([licences](licences.md#the-policy)).

**ClamAV's folder** is `clamav-debian/`. Its `LICENSE` is the GPL version 2 as the Free Software Foundation publishes it and its `NOTICE` is 4CE's own: neither was taken from ClamAV's source, so comparing `LICENSE` with the tag's `COPYING.txt`, and the `NOTICE`'s copyright line, which names Cisco without years, with the source's own notices, is still to do. The licences of the libraries ClamAV bundles (its `COPYING/` folder) are not in the folder.

## Measured

On 2026-10-12, on the Debian laptop (Docker 26.1.5), with a `.env` of random passwords:

- `docker compose config` accepts the merged files, and refuses to start without the passwords.
- `just dev` (the name `just services` had then) pulled the images, built MinIO from source and reported all five containers healthy; `just down` stopped them.
- PostgreSQL answered `select version()` with 18.6; Redis answered `PONG` with the password and `WRONGPASS` without it; `minio --version` reported `RELEASE.2025-10-15T17-29-55Z` at commit `9e49d5e7`; Prometheus's `/-/ready` returned 200 and reported revision `5241a27f`; Grafana's `/api/health` reported 13.2.3, and an anonymous dashboard request got 401.

On 2026-12-27, on Windows 11 (Docker 29.9.3's client, no daemon running), for ClamAV: `docker buildx imagetools inspect` listed `clamav/clamav:1.5.5` for `linux/amd64` alone and `clamav/clamav-debian:1.5.5` for `amd64`, `arm64` and `ppc64le`, and `docker compose config` accepted the merged files. The image was not pulled, so the service has never been started. Unverified: that clamd starts read-only with no capability and passes its health check, its start time and memory, and that the EICAR test string is refused through the stack.

Unverified: the stack on Windows (WSL2) and macOS (Lima), and that the internal network has no route out when `dev.yml` is left off.

## Decisions

[ADR-0023](../adr/0023-third-party-services.md) (third-party services), [ADR-0049](../adr/0049-ingest-and-malware-scanning.md) (ClamAV); ADR-0025 (MinIO and its patch source) is open.
