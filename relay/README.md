# Swarmbly relay (beta) · Relé de Swarmbly

**Language / Idioma:** English · [Español (resumen)](#español-resumen) · Operators: [hosting guide](deploy/HOSTING.md) · Operadores: [guía de alojamiento](deploy/HOSTING.md#español)

A small rendezvous and byte-splicing service for a Swarmbly trusted circle.
One member (usually the circle owner) runs it on a host with a public address;
the other members keep one outbound TLS connection to it.  The relay:

- proves each node's Ed25519 key with a fresh signed challenge;
- checks both sides of a pair against the signed circle manifest it holds;
- accepts each new signed manifest version from the owner over that
  authenticated connection (D-023), so a revocation takes effect at once;
- splices the two TCP streams byte-for-byte.

The nodes' own TLS 1.3 session and channel-bound handshake run **through** the
splice.  The relay sees who talks to whom, when, and how many bytes; it never
sees plaintext and it never stores payload.

Status: **beta-ready** (T13.2): operator enrolment codes replace the manual
first-manifest copy for a project-hosted relay, the deploy kit adds compose,
systemd, `init.sh` and a loopback health/status endpoint, and
`bench/run_offlan.py` runs the off-LAN test.  SwarmblyApp 0.9.0b1 sets it up
from the circle card (**Set relay…**, **Test and save…**), registers, pairs and
pushes manifests through it.  A relay is deployed on a Raspberry Pi; the first
circle between two real networks is still to be run (roadmap, phase 2).  See
[`docs/internal/spikes/T10.5_relay_design.md`](../docs/internal/spikes/T10.5_relay_design.md)
for the protocol, threat model, deployment checklist and open questions.


<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="../docs/figures/relay_animated_dark.svg"><img alt="Animated diagram: the owner's signed manifest reaches the relay; an encrypted fragment goes from the owner through the relay to a member on another network and back; the relay splices bytes and stores nothing; a non-member is refused." src="../docs/figures/relay_animated_light.svg" width="820"></picture></p>

## Roles and what the relay stores

- **Operator:** decides which circles the relay serves.  They issue a
  one-time enrolment code per circle with `python -m relay.admin`; the owner's
  App presents it with the circle's first signed manifest over the normal
  authenticated registration.  The relay never creates a circle from an
  unsigned network message.  Placing the first signed file in the `--manifest`
  directory by hand still works as a fallback.
- **Owner:** holds the circle's Ed25519 key.  After the code (or the operator's
  file) bootstraps the circle, the owner pushes every newer signed manifest
  over a normal registered connection.
- **Member:** registers and pairs; a member cannot push a manifest.

The relay keeps the current manifest in memory and its signed JSON file in
the operator directory (so a restart keeps it), plus in-memory per-member
counters.  Logs are metadata only: circle id prefix, node id prefix, version,
member counts, close reason and time.  They never contain payloads, signatures
or the member list.  D-023 recommends keeping them for 7 days.

## Run

```bash
python -m pip install "cryptography>=41"

# A self-signed certificate is enough: members pin its SHA-256 in the manifest.
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 \
  -keyout key.pem -out fullchain.pem -days 365 -nodes -subj "/CN=swarmbly-relay"

python -m relay.server \
  --manifest /etc/swarmbly-relay/circles \
  --state /etc/swarmbly-relay/state/operator-state.json \
  --cert fullchain.pem --key key.pem \
  --host 0.0.0.0 --port 8765 \
  --status-host 127.0.0.1 --status-port 8766
```

`--manifest` may be repeated and may name a JSON file or a directory of
`*.json` manifests.  The relay reloads changed files before each registration
and pair request; a malformed edit is logged and ignored.  The directory that
holds a circle file must be writable by the relay user: an owner push
atomically replaces that file.  `--state` defaults to `operator-state.json`
next to the first manifest path.  If the state file does not exist, the old
`unknown_circle` refusal is kept and no code can be used until the operator
issues one.

Default limits: 4 concurrent splices per member, 2 GiB forwarded per member
per UTC day, 300 s idle timeout, 30 s pair timeout, 10 s registration timeout,
30 manifest pushes per owner per UTC hour, a 48 KiB maximum manifest, and 8
failed enrolment-code attempts per source per 15 minutes.  Change them with
`--max-splices`, `--bytes-per-day`, `--idle-timeout`, `--pair-timeout`,
`--register-timeout`, `--manifest-pushes-per-hour`, `--max-manifest-bytes`,
`--max-code-failures` and `--code-failure-window`.

## Manifest view

The App owns `swarmbly_app/p2p/circles.py`; the relay only needs a signed
manifest it can verify with the owner's Ed25519 key.  This shape works:

```json
{
  "circle_id": "circle-3f2a",
  "version": 4,
  "owner": "<owner node_id: base64url Ed25519 public key>",
  "members": [
    "<node_id>",
    {"node_id": "<node_id>", "name": "Ada"}
  ],
  "expires_at": "2027-05-01T00:00:00Z",
  "relay": {
    "host": "relay.example.org",
    "port": 8765,
    "tls_cert_sha256": "<lowercase hex SHA-256 of the relay certificate DER>"
  }
}
```

The signature covers the canonical JSON of the manifest object (sorted keys,
compact separators, UTF-8).  It travels either as
`{"manifest": {...}, "sig": "<base64url>"}` or with `sig` inside the manifest.
The parser accepts `owner_node_id`/`owner_key`, string or object members,
`expiry`/`expires`, and `rendezvous`/`relay`; unknown fields are ignored.
Expired manifests are refused.

## Operator enrolment code (protocol v2)

The project-hosted relay serves several circles, so the operator does not copy
files for each new one.  Issue a one-time code:

```bash
python -m relay.admin --state /etc/swarmbly-relay/state/operator-state.json \
  issue-code --label "Familia" --ttl 72h --max-members 20
python -m relay.admin --state /etc/swarmbly-relay/state/operator-state.json list
python -m relay.admin --state /etc/swarmbly-relay/state/operator-state.json \
  revoke <code-id>
```

`--state` may be omitted when `--manifest` names the manifest directory; the
default is `operator-state.json` next to it.  `issue-code` prints the
plaintext code **once**; only `sha256:<hex>` is stored, together with the
label, expiry, optional member cap and use/revocation timestamps.  The file is
mode 0600 and is written with an atomic replace under a sibling lock file.

The code is a bearer token: give it to the owner over a private channel.  The
owner's App connects normally and sends:

```json
{"type": "register", "v": 2, "circle_id": "...", "node_id": "<owner>",
 "enrolment_code": "swe1_<id>_<secret>"}
```

For a circle the relay does not hold, a valid code gets the normal challenge;
the signature proves the owner key.  The relay then answers
`registered` with `"bootstrap_required": true`, and the client sends:

```json
{"type": "bootstrap_manifest", "v": 2, "manifest": {"manifest": {}, "sig": "..."}}
```

The relay verifies the signature, requires the document's owner to be the
registered node, checks the member cap, writes the signed file atomically,
marks the code used and replies:

```json
{"type": "bootstrap_ack", "v": 2, "circle_id": "...", "version": 1,
 "member_count": 2, "code_id": "..."}
```

Refusals use `bootstrap_refused` with a stable code (`bad_signature`,
`expired`, `owner_mismatch`, `circle_mismatch`, `too_many_members`,
`too_large`, `code_unusable`, `circle_exists`, `persist_failed`,
`code_rate_limited`, `not_bootstrap`).  A failed validation leaves the code
unused so the owner can retry on the same registered connection; a failed file
write releases it.  A code can create exactly one circle: once used, revoked
or expired it is refused, and a circle that already exists can only be changed
by the owner's push below.

Protocol v2 is additive: a version 1 client never sends `enrolment_code` or
`bootstrap_manifest` and keeps registering and pairing; a version 1 relay
would answer the new message with `unknown_message`, not break framing.
Failed code attempts are rate-limited per source IP in memory (8 in 15
minutes by default), and the same limiter counts failed bootstrap manifests.
The code never appears in a log; only its short id does.

## Pairing and open small circles (protocol v3)

Version 3 lets two people connect their Apps with a short one-time code
instead of an invitation plus an operator code (App 0.10).

**Pairing rendezvous** (`relay/rendezvous.py`).  A connection may start with
`{"type": "rendezvous", "v": 3, "slot": <64 hex>, "role": "host"|"guest"}`
instead of `register`.  The host opens the slot and waits (15 minutes by
default, `--pairing-ttl`); one guest may join it; the relay then forwards up
to 8 small JSON messages (16 KiB each) per side and forgets the slot.  The
relay never sees the code: the Apps derive the slot from it with scrypt and
authenticate every message with a key derived from the same code, so the
relay cannot read the code, forge a message or change one.  Nothing is
written to disk.  A guest with a wrong, used or expired code (`no_such_code`)
counts as a failed code attempt for its source address (same limiter as
enrolment codes); a source may hold 4 open codes and open 30 per hour.

**Open small circles** (`--open-circles N`, off by default).  A `register`
without an enrolment code for a circle the relay does not serve is answered
with `bootstrap_required` when N > 0; the next frame must be
`bootstrap_manifest` (within the registration timeout), signed by the
registered node, listing at most N members.  Later pushes to that circle stay
capped at N (`too_many_members`).  A source address may start 3 open circles
per day (`--open-circles-per-source`) and the relay serves at most 200
(`--open-circles-max`); refusals answer `open_limit`.  The circle id, its cap
and the time are kept in `open-circles.json` next to the operator state; no
node id, address or name.  Operator codes keep working for larger circles.
The service unit in `deploy/` enables `--open-circles 5`.

Version 3 is additive: version 1 and 2 clients never send `rendezvous` and
keep registering, bootstrapping with codes and pairing as before.

## Owner push (D-023)

Once the operator has bootstrapped a circle, its owner keeps the relay current
by pushing each new signed version over a registered connection:

```json
{"type": "manifest_update", "v": 1, "manifest": {"manifest": {}, "sig": "..."}}
```

`manifest` is the complete signed document the App already produces; the relay
does not change that format.  The relay accepts a push only when all of these
hold:

- the connection is registered for the document's `circle_id`;
- the circle is already served (a code or the operator's file bootstrapped it);
- the **held** manifest's owner is the registered node (the new document's
  `owner` is never used for authority, and an owner change is refused);
- the document's Ed25519 signature verifies with `relay/manifest.py`;
- `version` is strictly greater than the held version;
- the manifest is unexpired and inside the size bound;
- the owner is under its hourly push limit.

On success the relay atomically writes the signed document over the circle's
file, installs it in memory, closes every registration and every splice of
members that disappeared from the manifest, and replies:

```json
{"type": "manifest_ack", "v": 1, "circle_id": "...", "version": 5,
 "member_count": 12}
```

A refusal is explicit and leaves the connection registered, so a fixed push can
follow:

| Code | Meaning |
|---|---|
| `unknown_circle` | the relay does not serve that circle yet |
| `circle_mismatch` | the connection is registered for another circle |
| `not_owner` | the registered node is not the held manifest's owner |
| `owner_change_refused` | the document names a different owner |
| `bad_signature` | unsigned, malformed, or the signature does not verify |
| `expired` | the pushed manifest has expired |
| `stale_version` | the version is equal to or lower than the held one |
| `too_large` | the document exceeds `--max-manifest-bytes` |
| `rate_limited` | the per-owner hourly push limit is exhausted |
| `persist_failed` | the file could not be written; memory is unchanged |

A frame above the relay's control-frame read bound (128 KiB by default) is not
buffered; the connection is closed with `bad_frame`.  The manifest bound is the
useful one.

## Health and status

The public port speaks the binary relay protocol, so health is a separate
loopback HTTP endpoint (`--status-host 127.0.0.1 --status-port 8766`, 0
disables it).  It never returns node ids, member lists, signatures or payload:

```bash
curl -fsS http://127.0.0.1:8766/healthz
python -m relay.status --port 8766          # human summary
python -m relay.status --port 8766 --json   # same metadata as JSON
```

`/status` carries uptime, `circles_served`, `members_connected`,
`splices_active`, the protocol version and one entry per circle with a
12-character circle prefix, version and member count.  The compose healthcheck
uses `/healthz`; the port is not published.

## Client

```python
from relay.client import RelayAddress, RelayClient

client = RelayClient(address, circle_id, node_id, identity.sign)
await client.connect()                 # TLS to the relay, registered

# Owner, first circle only: present the operator code and the signed manifest.
owner = RelayClient(address, circle_id, node_id, identity.sign,
                    enrolment_code=code)
await owner.connect(manifest=signed_manifest)   # bootstrap_ack on .bootstrap_ack

# Owner only: push the complete signed manifest document.
ack = await client.push_manifest(signed_manifest)   # manifest_ack dict
# On refusal it raises RelayRefused with .code, e.g. "stale_version".

stream = await client.pair(peer_id)    # or: await client.accept_pair()
# stream.read / stream.write / stream.readexactly / stream.drain
```

The relay certificate is pinned with the SHA-256 from the manifest; the pin is
checked before any registration frame is sent.

## Tests

```bash
python -m pytest -q relay/tests
```

The suite covers the signed challenge, replayed registration, non-member
refusal, pairing, both-direction splicing, a real TLS 1.3 session through the
splice, the limits, and the assertion that the relay's captured bytes and logs
do not contain the inner plaintext.  For owner push it covers acceptance and
persistence across a restart, stale/equal versions, a non-owner and a forged
signature, an owner change, an unknown circle, an expired and an oversized
manifest, revocation closing a registration and an open splice immediately,
the hourly rate limit, and the metadata-only log.  For enrolment it covers
code hashing and expiry, the CLI, a valid bootstrap and persistence, no
code/invalid/revoked/expired codes, a forged manifest, owner and member-cap
checks, a second bootstrap, per-source rate limiting and the health/status
snapshot.  See `relay/tests/test_bootstrap.py`, `test_enrolment.py` and
`test_health.py`.

`bench/run_offlan.py --loopback` runs the off-LAN flow on one machine and is
covered by `tests/test_offlan.py` in CI with canned answers.

## Deployment

- `deploy/compose.yaml` — relay + `circles/`, `state/` and read-only `tls/`
  bind mounts, a loopback healthcheck, logging rotation and a read-only
  container.  `deploy/init.sh` creates the certificate, prints the pin and the
  address line for the App, and shows the `issue-code` command.
- `deploy/swarmbly-relay.service` — hardened systemd unit.  `circles/` and
  `state/` are writable; `tls/` stays read-only; the status port is loopback.
- `Dockerfile` — image; build from the repository root:
  `docker build -f relay/Dockerfile -t swarmbly-relay .`
- Port 8765/TCP by default.  Members connect outbound, so the relay host needs
  no inbound ports other than this one.
- Keep the metadata logs for 7 days by default (D-023), make sure the relay
  user owns or can write `circles/` and `state/`, and back up both.  Keep
  `tls/key.pem` out of off-host backups unless they are encrypted.
- [`deploy/HOSTING.md`](deploy/HOSTING.md) is the EN/ES operator guide: small
  VPS, firewall, updates, retention, backups and what the operator can and
  cannot see.

## License

AGPL-3.0-only, the same licence as the umbrella.  See `../LICENSE`.

---

## Español (resumen)

Un servicio pequeño de encuentro y empalme de bytes para un círculo de confianza de Swarmbly. Lo ejecuta un miembro (normalmente el dueño del círculo) o el proyecto durante la beta, en un host con una dirección pública; los demás miembros mantienen una conexión TLS saliente hacia él. El relé:

| Hace | No hace |
|---|---|
| Comprueba la clave Ed25519 de cada nodo con un desafío firmado nuevo | Leer el contenido: el TLS 1.3 de los nodos va de punta a punta a través del empalme |
| Comprueba ambos lados de un par contra el manifiesto firmado del círculo | Crear un círculo desde un mensaje de red sin firmar |
| Acepta cada versión nueva del manifiesto que envía el dueño (D-023), así una revocación vale al instante | Guardar contenido: solo el manifiesto firmado y contadores en memoria |
| Da de alta un círculo con un código de un solo uso del operador (`python -m relay.admin issue-code`) | Registrar más que metadatos: prefijos de ids, versión, bytes, tiempos |

**Estado:** listo para la beta (T13.2). SwarmblyApp 0.9.0b1 lo configura desde la tarjeta del círculo (**Configurar relay…**, **Probar y guardar…**). Hay un relé desplegado en una Raspberry Pi; el primer círculo entre dos redes reales es la fase 2 de la [hoja de ruta](../docs/ROADMAP.md#ahora-cuatro-fases-hasta-la-beta-pública). Para operarlo: [guía de alojamiento](deploy/HOSTING.md#español). Para probarlo con dos computadoras: [pruebas P2P, prueba C](../SwarmblyApp/docs/P2P_TESTING.md#5-prueba-c-dos-redes-a-través-del-relé-de-un-círculo). El protocolo, el modelo de amenazas y las preguntas abiertas están en [`docs/internal/spikes/T10.5_relay_design.md`](../docs/internal/spikes/T10.5_relay_design.md) (en inglés).

