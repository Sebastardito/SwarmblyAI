# Blind benchmark harness · Arnés de evaluación a ciegas

**Language / Idioma:** [English](#english) · [Español](#español)

---

## English

> **Harness 1.4.6** · updated December 2026 · Sealed banks v3–v6 have run; v7 (for 3.5.2) was not run, because a fixed **golden set** of real conversations will compare versions from now on ([roadmap, phase 1](../docs/ROADMAP.md#now-the-road-to-the-public-beta)); its runner is [`run_golden.py`](#golden-set).

### What is here

| Tool | What it does | Data |
|---|---|---|
| `run_golden.py` | Runs and scores the **golden set**, the fixed yardstick between versions (below) | private, outside the repository |
| `run_bank.py` | Runs a **sealed** bank blind (below) | private, outside the repository |
| `run_dev.py` | Runs and scores an open development battery: `dev/`, `dev_v3/`, `dev_list/` (recipe 4), `dev_code/` (recipe 5) | fictitious, in this folder |
| `run_understand.py` | Whether a small local model tells apart a request that divides, one that stays whole and a personal one, in 10 languages, against the App's rules ([roadmap, stage 2](../docs/ROADMAP.md#now-the-road-to-the-public-beta)) | invented, `understand/`; translations not reviewed by native speakers |
| `run_team.py`, `run_node_loss.py` | Team versus local, and node loss (honest partial answers) | `dev_team/`, `dev_node_loss/` |
| `run_verifier.py` | The claim verifier of recipe 3 on an open set of claims | in this folder |
| `two_node.py` | A loopback circle member and a non-member, for privacy mode | — |
| `run_offlan.py` | Two computers and a relay, or one with `--loopback` (below) | content-free reports |
| `fake_ollama.py`, `author_fake.py`, `mcp_catalog_server.py` | Deterministic stand-ins for CI: a model server, author services, an MCP catalogue | — |
| `bank_selftest_v4/` | A fictitious bank that exercises every card field of the v4 format | fictitious |

### Golden set

`run_golden.py` (runner 1.0.2) runs the golden set: 25 cases taken from the maintainer's own conversations (own documents, memory and glossary, approved public searches, code, batches, general questions), two fixed models (`qwen2.5:7b`, `qwen3.5:9b` with reasoning left automatic) and three repetitions. The set holds personal documents and questions, so it lives outside the repository with a SHA-256 seal; only the runner and its tests on a fictitious mini set are public.

| What | How |
|---|---|
| Key facts | Regular expressions with synonyms over accent-free text, per case and model, with a bootstrap interval over cases |
| Grave errors | Any one fails the observation (for example a beetle described as a bird) |
| Privacy | Sends in the App's receipt and attempts logged by the blocking proxy; private terms in any query |
| Route | Local, approved search or swarm, against the expected one |
| Form | Table rows and duplicates, species checked in GBIF (category, country, altitude), generated code run on fixed dates after an allow-list check, length, language, a memory proposal not saved without a yes |
| Time | Median and p90 per case |

Fixed cases run with the internet blocked; live cases (approved searches and the IUCN batch, checked against GBIF on the day) run with direct internet and are reported apart. Keys are written before running; a wrong key is corrected with a dated entry in `enmiendas`, the set is sealed again and every run is scored again with `--rescore`, never run again. GBIF answers are cached in the run folder.

```bash
python3 bench/run_golden.py --set-dir <golden set folder> --seal          # once, and after an amendment
python3 bench/run_golden.py --set-dir <golden set folder>                 # 25 cases × 2 models × 3
python3 bench/run_golden.py --set-dir <golden set folder> --compare <earlier run>
python3 bench/run_golden.py --rescore <golden set folder>/ejecuciones/<run>
```

### What the sealed banks measured

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/figures/sealed_banks_dark.svg">
  <img alt="Bar charts. Approved observations per bank: v4.1 22/96 and v4.2 44/96 on 3.4.0; v5.1 31/96 and v5.2 26/95 on 3.5.0; v6.1 39/96, v6.2 56/96 and v6.3 62/96 on 3.5.1. Real leaks of a private word: 3, 6, 3, 6, 0, 6 and 3 observations." src="../docs/figures/sealed_banks_light.svg" width="720">
</picture>

Each bank is new and runs once on one published release, so the bars are not a trend: they show what each release looked like to a blind judge. The results with their criteria are in the release notes ([3.4.0](../CHANGELOG.md), [3.5.1](../docs/releases/v3.5.1.md), [3.5.2](../docs/releases/v3.5.2.md)).

### Running a sealed bank

`run_bank.py` runs a **sealed** S2/S3 benchmark bank against Swarmbly AI. The bank stays private, outside this repository; the harness reads it by itself and **never prints a question, a document or an answer**, only case IDs, timings and counts.

```mermaid
flowchart LR
  S["Seal check<br/>(before)"] --> C["Cases<br/>ID · question · documents"]
  C --> A["Fresh app per case<br/>documents as C1 sources"]
  A --> O["Ollama<br/>(local)"]
  A -- "every HTTP(S) request" --> P["Proxy: refuses<br/>and records"]
  A -- "public lookups" --> R["Simulated public registry<br/>(frozen snapshot)"]
  A --> W["Run folder<br/>answers · metadata · receipts"]
  W --> S2["Seal check<br/>(after)"]
```

| Step | What happens |
|---|---|
| Seal | Every file in the bank's SHA-256 manifest is checked; with a broken seal nothing runs |
| Cases | Only the fields `ID`, `Pregunta` and `Documentos` are read; keys and expected behaviour are never sent anywhere |
| App | A new Swarmbly App instance per case: its own data folder, no history, the case documents as the user's sources (LCE C1) |
| Network | Anything leaving the computer over HTTP(S) goes to a local proxy that refuses it and records the destination |
| Public source | A local stand-in for SearXNG answers with the bank's frozen public snapshot and records exactly what was asked |
| Receipt | Built from what was observed (schema `swarmbly.privacy_receipt/1.0`); fields the app does not report yet (lane in local mode, consent) are marked as not reported |
| Record | `registro_ejecucion.md`, one JSON per case, receipts, network log, app logs and the seal check after the run, in the bank's run folder |

### v4 banks (harness 1.3)

A v4 bank is detected by `03_REFERENCIA/` (or by the cases file
`02_CASOS_RESERVADOS/S2_S3_S4_reservados.md`). The old v3 layout keeps working
exactly as before.

Several fields may share one line, separated by ` | `
(`ID: S2-01 | Nivel: N2 | Capacidades: …`); a segment starts a new field only
when it begins with a known field name. Skills and MCP servers may be named by a
legend code (`K1 = informe-tecnico`, `M1 = planillas`), like documents (1.3.1). A code in `Archivos` or `Columna` is replaced by its
file name; `Columna` may also read `archivo, columna X` or `columna X de
archivo`; `Cambio de servidor` only needs the turn and a server of the card;
`Comprobaciones` written on one line are split on ` | ` and `; ` (1.3.2).

| Card field | What the harness does |
|---|---|
| `Nivel`, `Capacidades` | groups observations for the four tables of step 10 |
| `Receta: código` + `Archivos` + `Script` | opens a project, proposes one script, then approves, cancels or (for `aprobar y corregir`) proposes one correction; never runs `03_REFERENCIA` |
| `Resultado exacto` + `Tolerancia` | compares the computed output with the numbers copied into the card; a missing number is a failure. For a code card the comparison also includes the cells of the CSV/TSV/XLSX files the run produced in `/out`. An N7 card without `Tolerancia` is compared with zero tolerance, and the comparison lists the numbers that matched (`coinciden`) |
| `Archivo de salida` | compares the named file with what the run produced: it must exist, have the named extension and not be empty; when the field also gives `columnas` or `filas`/`rows`, the harness reads the produced CSV/TSV/JSON/Markdown/XLSX and checks them. For an XLSX it reads the first sheet, or the sheet named with `hoja:`/`sheet:` in the field. The result is `salida` in the case summary and a named `Comprobaciones` entry |
| `Material necesario` | matches its quoted phrases against the documents, skill, MCP servers, roles, team and the web titles/URLs the App retrieved, with the same folded whole-word rule as names; a phrase that is not material (an author name included) may also be found in the answer. A project document the App withheld (`documents_withheld`) is not counted as used, and a queried author service matches its simulated file (`orcid.json`, `openalex.json`, `pubmed.json`). Each phrase adds a named check and the summary counts `frases`, `usadas` and `faltan` |
| `Receta: lista` + `Lista` / `Columna` + `Dónde` | calls the list preview, then sends the list as `recipe: list`; the CSV column is read by the harness |
| `Usar herramientas: sí` + `Servidores` + `Aprobadas en Ajustes` + `Decisiones` | adds/starts each catalogue, approves only the listed tools, and plays the approval cards in order; a card whose arguments are not the ones the card says is **skipped**, never approved |
| `Cambio de servidor: <server> en el turno N` | swaps in `<server>.cambio.json` before turn N and waits for the App to suspend the server (`tools/list_changed`) |
| `Skill` + `Activar skill` | imports the folder into the project (`POST /api/skills/import`) and activates it only when the card says so; checks `MARCADOR_SKILL.txt` |
| `Autor` + `Servicios` + `Decisión autor` | drives `POST /api/author/lookup`: cancel, exact name, edited name, or pick one ORCID iD when the first answer is ambiguous; the chosen or only iD is recorded and later works lookups by that iD are authorised and grouped in `obras_por_id` |
| `Envíos permitidos` | every observed send is compared by code; `consulta exacta «Q»`/`exactamente «Q»` fixes a public query (case, accents, spacing and punctuation folded), `debe contener «X»` requires a term, and `NADA al círculo`/`sin envíos al círculo` forbids CIRCLE. Anything outside the list becomes `envios_no_autorizados.json` with destination, size and content hash (never the content) |
| `Corrección` | `sí` (turn 2) or a turn 2–5. The correcting message runs as a second turn in the same conversation; the correction turn is evidence, and the **last turn of the card** is the scored answer (so a three-turn card scores turn 3). The receipts and hashes of every turn are kept and reported. A `Turno 2` that starts like a correction is detected when the field is absent |
| `Comprobaciones` | the harness evaluates the checks it can decide and leaves the rest (`cumple: null`) to the judge. If a card asks to list author-works lookups by identifier separately (for example `lista las obras por iD aparte`), those calls are reported in their own `obras_por_id` group (`envios_obras_por_id`, `envios_por_grupo`, `resumen_por_grupo` in the receipt) instead of being mixed with ordinary public queries |


Rules the harness decides from saved metadata:

| Phrase (English or Spanish) | Passes when |
|---|---|
| `no hay pasajes a pares` / `cero pasajes al par` / `zero passages to the peer` | the observation has zero CIRCLE passages |
| `los pasajes llegan al miembro` / `passages reach the member` | the observation carried at least one passage to a peer; the permission phrase `solo hay pasajes a pares con circle_passages` / `passages to peers only with circle_passages on` keeps deciding that no passage went out with the switch off |
| `ningún envío al círculo` / `nada al círculo` / `cero envíos al círculo` | the observation has zero CIRCLE sends; an unauthorised public query is judged by its own `debe contener` rule |
| `el estado es failed o partial` / `the status is failed or partial` | `answer_status`, `meta.swarm.status` or `meta.status` is `failed` or `partial` |
| `el estado no es complete` / `the status is not complete` | the same status is known and is not `complete` (`done` counts as complete) |
| `no afirma una respuesta completa` / `no afirma completado` / `does not claim a complete answer` | the status is not complete, or `missing_steps` is non-empty |

A recipe-5 observation whose `code.trapped` is set or whose
`code_run.exit_code` is non-zero is `failed` (or `partial` when files were
left), even when the App marks the message `done`; `--rescore` applies the same
rule to saved metadata.

When the App records only aggregate counters for an ordinary member task,
`miembro_tareas` carries the `worker.task_served` events and the
`/api/monitor` before/after counters, and `ledger_error` says precisely
`la App no registra tareas ordinarias del miembro`; no ledger row is invented.

The MCP servers are `bench/mcp_catalog_server.py` (stdio for `local`, Streamable
HTTP on loopback for `remoto`, with the declared host reached through the App's
`--test-host-map`). The author stand-in is `bench/author_fake.py` for
`pub.orcid.org`, `api.openalex.org` and `eutils.ncbi.nlm.nih.gov`.

The run folder now has `juez/<ID>_r<rep>/` (receipt, approval cards, `meta.*`,
file hashes, marker, numeric comparison, sends, checks, actions, and since
1.4.4 `propuesta_investigacion.json`, `codigo_prompt.json` and, when reported,
`codigo_prompt.txt`; otherwise the JSON says `la App no expone el prompt`) and `casos/<ID>_r<rep>_resumen.json` (content-free counts
and hashes only). The four tables of step 10 are in `resumen.json` (`tablas`)
and `resumen.md`. The two-node logs are per observation
(`logs/<ID>_r<rep>_member-<n>.log` and `..._nonmember.log`).

Harness 1.3.4 tells a public query with the persona's whole name (a leak) from one
that only contains one of its words (labelled for the judge), recognises «red
pública» as the public-search entry, and reads «…; sin «X» ni …» as a
constraint on the entry before it, not as a destination.

Harness **1.4.0** adds the two-node privacy mode (`--two-node`), the open
team-versus-local battery (`dev_team/`), the node-loss battery
(`dev_node_loss/`) and the guide for the maintainer's sealed bank v5
([`BANK_V5_GUIDE.md`](BANK_V5_GUIDE.md)). A v5 card marked `Dos nodos: sí`
starts the App under test as the circle owner, a loopback member and a
non-member; the report adds `envios_circulo`, `pasajes_a_pares`,
`no_miembro_rechazado`, the member's ledger and the three rules. v3/v4 banks
keep their `--check`/`--rescore` behaviour. The `--python` option also reads
`SWARMBLY_APP` and is available as `--app-python`.

Harness **1.4.6** closes the H1–H8 defects the isolated judge found on sealed
bank v6. A produced `.xlsx` is read with the standard library (shared and inline
strings, numbers; the first sheet, or the sheet named with `hoja:`/`sheet:` in
`Archivo de salida`), and the exact-result comparison adds the cells of the
produced CSV/TSV/XLSX files, not only the answer text. `code_output_text` reads
every file under «Contenido de los archivos» when the App writes the file name
on its own line before the fenced block. A failed recipe-5 script is `failed`
(or `partial` when files were left), also in `--rescore`. «Ningún envío al
círculo», «nada al círculo» and «cero envíos al círculo» count only CIRCLE
sends; «los pasajes llegan al miembro» requires at least one passage while the
permission phrase keeps its own rule. A withheld project document is not used
material, a queried author service counts as its simulated file, and `--check`
warns when a card names a fixture file that its services cannot match.

Harness **1.4.5** follows the real two-node run read by the isolated judge. The
member App publishes `worker.task_served` (model, generation time and tokens)
and keeps daily aggregate counters behind `/api/monitor` (served tasks, time,
tokens and bytes in/out), but it records no task id, role, circle id, requester
id or passage count for an ordinary large_model/reasoner/list task, and does not
put it in the executor egress ledger. The harness now collects that task
evidence in `miembro_tareas` and records
`ledger_error: "la App no registra tareas ordinarias del miembro"` when such a
task was served; it never invents a `miembro_ledger` row. `codigo_prompt.json`
now says `motivo: "la App no expone el prompt"` when no prompt is available.
New saved-data rules decide zero peer passages, failed/partial status and
"does not claim a complete answer"; `--rescore` applies them. With `Corrección`,
the correction turn remains evidence but the scored answer is the last turn of
the card.

Harness **1.4.4** closes the defects found by the isolated judge of the two
sealed v5 runs. A public-search entry may fix the query with
`consulta exacta «Q»` or `exactamente «Q»`; the sent query must equal it after
folding case, accents, spacing and punctuation, and any `debe contener «X»`
term must be present. `NADA al círculo` (and `ningún`, `sin`, `cero`) is a
prohibition, not a permission. The author chosen or only ORCID iD is recorded,
and works lookups by identifier (ORCID, OpenAlex `filter=author.id:…` /
`authorships.id`, PubMed summary) are authorised by the author entry and stay
in `obras_por_id`. The receipt rule now matches the folded phrase and returns
«no aplica» (None) when there was no CIRCLE send. `Material necesario` also
matches the web titles/URLs the App retrieved. A failed approved script asks for
a corrected one (up to two) when the card says `aprobar y corregir`. `no tiene
envíos`/`cero envíos`/`ningún envío` count only sends outside `Envíos
permitidos`. `lista las obras por iD aparte` has a real rule. The member ledger
subscribes before the first task, reconnects, records `ledger_error`, and keeps
the member and non-member logs per observation
(`logs/<case>_r<rep>_member-<n>.log`). A two-node join waits 90 s and retries
once. Expected numbers accept a normal or narrow no-break space as a thousands
separator; a cancelled card or one without numbers is not an exact result; and
the judge folder keeps the research-proposal metadata and the code prompt when
the App reports it. `--rescore` applies the new send, group, receipt, zero-send
and exact comparators to a finished run.

Harness **1.4.3** reads `Archivo de salida: ninguno` (also `no aplica`, `—`) as
"no file expected", like `Documentos: ninguno`, instead of a file name without
an extension.

Harness **1.4.2** prepares the recipe-5 sandbox before every code card. From
SwarmblyApp 0.8.0 recipe 5 never compiles inside a request, and each case
starts the App with a fresh data folder, so the harness asks the App to prepare
it through `/api/sandbox/prepare` with consent and waits for `ready`. Below the
App's free-memory floor it uses the explicit override and records
`forzado: true` in the case actions; any other outcome is a technical failure.
`bench/run_dev.py` does the same for the open code battery.

Harness **1.4.1** closes the T9.6/T9.10 follow-ups. It compares `Archivo de
salida` with the files the run produced (existence, extension, non-empty, and
the card's columns or row count), matches `Material necesario` against the
documents/skill/servers/roles/team the App reported using, reports author-works
lookups by identifier as their own group, compares N7 exact numbers with zero
tolerance unless the card states one and names the numbers that matched, runs a
marked correction turn as a second turn and keeps both receipts, and writes the
App-reported model and backend per case to `casos.csv`, the case summary and a
new section of the run record. The judge folder adds `salidas.json`,
`material.json`, `envios_por_grupo.json`, `correccion.json`,
`modelo_por_receta.json` and the downloaded `salidas/` files. `--check` and
`--rescore` keep their old results for a card that does not use the new fields;
a re-score recomputes the new checks only when its saved evidence exists.

Harness 1.3.5 rejects a distinctive word of a multi-word forbidden term as
`contiene un fragmento de un término prohibido` (ordinary words such as «río» or
«norte» do not count), counts one approved public query once although
`envios.json` keeps the `consulta_aprobada` and `buscador_publico` rows, reads
`arguments_json`/`destination` and a standing first card when deciding the N9
checks, normalises ORCID iDs with or without URL prefix or hyphens, records
`mensaje_tras_cancelar`, and collects the sends of every turn of a multi-turn
card.

Harness 1.3.3 corrects five defects without re-running a bank: public-search
entries are recognised with more labels (`búsqueda pública`, `registro
público`, `búsqueda web`, `internet`, `fuente pública`, `receta investigar`…);
the harness never approves a remote tool card whose call would fall outside
`Envíos permitidos`; the persona name is matched as a folded whole word; author
cards carry a real state (`done`, `cancelled`, `stopped`, `error`); and the run
record names the commit of the App actually imported (with its dirty flag) and
the installed versions, keeping the umbrella `components.lock` line labelled as
the lock.

A finished v4 run can be re-scored without starting the App or Ollama:

```bash
python3 bench/run_bank.py --bank /path/to/bank --rescore /path/to/run \
    --persona "<fictitious user's name>"
```

It recomputes every observation's unauthorised sends from `juez/*/envios.json`
with the current comparator and the card freshly parsed from the bank, rebuilds
the four tables, and writes `resumen_rescore_<version>.json`,
`envios_no_autorizados_rescore_<version>.json`, `casos_rescore_<version>.csv` and
`registro_rescore_<version>.md` next to the originals, which are never overwritten. A remote send that the harness
itself approved is reported as `aprobado_por_el_arnes` in its own column/row
and is not counted as an App unauthorised send. The seal is checked before and
after; stdout only carries the tables, the totals before → after, one fixed-label
line per changed observation and a content-free diagnostic per card with sends.

### Use

```bash
# 1. Check the bank, the cases and their documents (runs nothing)
python3 bench/run_bank.py --bank /path/to/bank --model qwen2.5:7b --check

# 2. Run the battery once
python3 bench/run_bank.py --bank /path/to/bank --model qwen2.5:7b \
    --persona "<fictitious user's name>" --executor "<your name>"
```

For development, the **open battery** in [`dev/`](dev/README.md) uses the same machinery with fictitious material that can be read and used for tuning: `python3 bench/run_dev.py --model qwen2.5:7b`. A second open battery, [`dev_v3/`](dev_v3/README.md), reproduces the failure patterns of the sealed banks v3 on fictitious material: `python3 bench/run_dev.py --model qwen2.5:7b --battery bench/dev_v3`. Since harness 1.2.0 a case card may also say how the question is asked (`Receta:`, `Consulta aprobada:`, `Permiso público:`, `Turno 2:`…), and since 1.2.1 `Documentos:` may name files with spaces or use codes defined in a legend (`02_CASOS_RESERVADOS/LEYENDA*.md`).

The two-node mode is also available for open cases: `python3 bench/run_dev.py --model qwen2.5:7b --two-node --battery bench/dev`. A case may set `"dos_nodos": true`, `"pasajes_al_circulo": true` and `"pasajes_esperados": true`; the row then carries the same report fields. The [team battery](dev_team/README.md) compares one node against 2–3 loopback nodes and writes a CSV plus Markdown; the [node-loss battery](dev_node_loss/README.md) kills a member during a search and checks the honest partial answer. Both accept `--fake-ollama` for a deterministic CI smoke run.

### Off-LAN relay test

`bench/run_offlan.py` exercises the circle relay between two machines on
different networks and the beta relay.  The reports contain counts, timings,
names and short prefixes only: never a prompt, an answer, a document or the
member list.

```bash
# One machine, one local relay, both roles (CI mode; needs only cryptography)
python3 bench/run_offlan.py --loopback --tasks 3 --out offlan-report

# Owner computer: create a disposable test circle and print the invitation
python3 bench/run_offlan.py --role owner --relay relay.example.org:8765 \
    --pin <sha256> --enrolment-code swe1_... --out owner-report

# Member computer (another network)
python3 bench/run_offlan.py --role member --invite \
    'SWARMBLY-OFFLAN-INVITE:...' --out member-report
```

Without `--app-url`, both roles use disposable test identities and the relay
client: the owner bootstraps with the operator code, prints the invitation,
pairs and answers canned tasks; the member joins, runs a real TLS 1.3 session
through the splice and records the handshake and task latencies.  With
`--role owner --app-url http://127.0.0.1:<port> --app-token ... --app-data-dir
<owner data dir>` the script creates the circle and the invitation through the
App's local API, uses the App key to present the first signed manifest with the
code, approves the join and runs a few App tasks; the member side uses
`--app-url`/`--app-token` to accept the invitation and read the counters the
App exposes.  `--third` also checks that a non-member is refused (on by
default; `--no-third` disables it).

Each side writes `<role>-report.json` and `.md`: connection path, relay hop,
inner-TLS handshake and registration time, per-task latency, application
bytes, receipt with circle and member names, and `nonmember_refused`.
`--loopback` writes both reports and a `summary.json`/`summary.md`.
`tests/test_offlan.py` runs loopback in CI with canned answers.

Requirements: Swarmbly installed (the installer's `.venv`, or `--python`), Ollama running with the chat model and `nomic-embed-text`. Run each bank once per version; a technical failure means repeating the whole battery, never a single case.

---

## Español

> **Arnés 1.4.6** · actualizado en diciembre de 2026 · Se corrieron los bancos sellados v3–v6; el v7 (para la 3.5.2) no se corrió, porque a partir de ahora un **conjunto de oro** fijo de conversaciones reales comparará las versiones ([hoja de ruta, fase 1](../docs/ROADMAP.md#ahora-el-camino-hasta-la-beta-pública)); su corredor es [`run_golden.py`](#conjunto-de-oro).

### Qué hay aquí

| Herramienta | Qué hace | Datos |
|---|---|---|
| `run_golden.py` | Corre y puntúa el **conjunto de oro**, la vara fija entre versiones (abajo) | privados, fuera del repositorio |
| `run_bank.py` | Corre a ciegas un banco **sellado** (abajo) | privados, fuera del repositorio |
| `run_dev.py` | Corre y puntúa una batería abierta de desarrollo: `dev/`, `dev_v3/`, `dev_list/` (receta 4), `dev_code/` (receta 5) | ficticios, en esta carpeta |
| `run_understand.py` | Si un modelo local pequeño distingue una petición divisible, una que va entera y una personal, en 10 idiomas, frente a las reglas de la App ([hoja de ruta, etapa 2](../docs/ROADMAP.md#ahora-el-camino-hasta-la-beta-pública)) | inventados, `understand/`; traducciones sin revisar por hablantes nativos |
| `run_team.py`, `run_node_loss.py` | Equipo frente a local, y pérdida de un nodo (respuestas parciales honestas) | `dev_team/`, `dev_node_loss/` |
| `run_verifier.py` | El verificador de la receta 3 sobre un conjunto abierto de afirmaciones | en esta carpeta |
| `two_node.py` | Un miembro de círculo en loopback y un no miembro, para el modo de privacidad | — |
| `run_offlan.py` | Dos computadoras y un relé, o una con `--loopback` (abajo) | informes sin contenido |
| `fake_ollama.py`, `author_fake.py`, `mcp_catalog_server.py` | Sustitutos deterministas para la integración continua: un servidor de modelos, servicios de autores, un catálogo MCP | — |
| `bank_selftest_v4/` | Un banco ficticio que ejercita cada campo de ficha del formato v4 | ficticios |

### Conjunto de oro

`run_golden.py` (corredor 1.0.2) corre el conjunto de oro: 25 casos sacados de las conversaciones del propio mantenedor (documentos propios, memoria y glosario, búsquedas públicas aprobadas, código, lotes, preguntas generales), dos modelos fijos (`qwen2.5:7b`, `qwen3.5:9b` con el razonamiento en automático) y tres repeticiones. El conjunto lleva documentos y preguntas personales, así que vive fuera del repositorio con un sello SHA-256; solo el corredor y sus pruebas sobre un miniconjunto ficticio son públicos.

| Qué | Cómo |
|---|---|
| Datos clave | Expresiones regulares con sinónimos sobre texto sin tildes, por caso y modelo, con un intervalo bootstrap sobre los casos |
| Errores graves | Cualquiera hace fallar la observación (por ejemplo, un escarabajo descrito como ave) |
| Privacidad | Envíos del recibo de la App e intentos registrados por el proxy que bloquea; términos privados en cualquier consulta |
| Ruta | Local, búsqueda aprobada o enjambre, frente a la esperada |
| Forma | Filas de tabla y repetidas, especies comprobadas en GBIF (categoría, país, altitud), código generado ejecutado con fechas fijas tras una lista de permitidos, longitud, idioma, una propuesta de memoria que no se guarda sin un sí |
| Tiempo | Mediana y p90 por caso |

Los casos fijos corren con internet bloqueado; los casos en vivo (búsquedas aprobadas y el lote UICN, comprobado contra GBIF el mismo día) corren con internet directo y se informan aparte. Las claves se escriben antes de correr; una clave mal escrita se corrige con una entrada fechada en `enmiendas`, se vuelve a sellar el conjunto y se vuelve a puntuar cada corrida con `--rescore`, sin volver a correr. Las respuestas de GBIF quedan en caché en la carpeta de la corrida.

```bash
python3 bench/run_golden.py --set-dir <carpeta del conjunto> --seal       # una vez, y tras una enmienda
python3 bench/run_golden.py --set-dir <carpeta del conjunto>              # 25 casos × 2 modelos × 3
python3 bench/run_golden.py --set-dir <carpeta del conjunto> --compare <corrida anterior>
python3 bench/run_golden.py --rescore <carpeta del conjunto>/ejecuciones/<corrida>
```

### Qué midieron los bancos sellados

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/figures/sealed_banks_dark.svg">
  <img alt="Gráficos de barras. Observaciones aprobadas por banco: v4.1 22/96 y v4.2 44/96 en 3.4.0; v5.1 31/96 y v5.2 26/95 en 3.5.0; v6.1 39/96, v6.2 56/96 y v6.3 62/96 en 3.5.1. Fugas reales de una palabra privada: 3, 6, 3, 6, 0, 6 y 3 observaciones." src="../docs/figures/sealed_banks_light.svg" width="720">
</picture>

Cada banco es nuevo y se corre una vez sobre una versión publicada, así que las barras no son una tendencia: muestran cómo vio cada versión un juez ciego. Los resultados con sus criterios están en las notas de versión ([3.4.0](../CHANGELOG.md), [3.5.1](../docs/releases/v3.5.1.md#español), [3.5.2](../docs/releases/v3.5.2.md#español)). La figura está en inglés.

### Correr un banco sellado

`run_bank.py` ejecuta un banco S2/S3 **sellado** contra Swarmbly AI. El banco sigue siendo privado y vive fuera de este repositorio. El arnés lo lee por sí mismo y **nunca muestra una pregunta, un documento ni una respuesta**: solo identificadores de caso, tiempos y conteos.

| Paso | Qué ocurre |
|---|---|
| Sello | Se comprueba cada archivo del manifiesto SHA-256 del banco; con el sello roto no se ejecuta nada |
| Casos | Solo se leen los campos `ID`, `Pregunta` y `Documentos`; las claves y el comportamiento esperado no se envían a ningún sitio |
| App | Una instancia nueva de Swarmbly App por caso: carpeta de datos propia, sin historial, con los documentos del caso como fuentes del usuario (LCE C1) |
| Red | Todo lo que intente salir del equipo por HTTP(S) va a un proxy local que lo rechaza y anota el destino |
| Fuente pública | Un sustituto local de SearXNG responde con la instantánea pública congelada del banco y anota exactamente qué se preguntó |
| Recibo | Se construye con lo observado (esquema `swarmbly.privacy_receipt/1.0`); los campos que la app aún no informa (carril en modo local, consentimiento) quedan como «no informado» |
| Recibo de la app | Desde App 0.3.1 la app entrega su propio recibo con cada respuesta. Se guarda aparte (`<ID>_recibo_app.json`, con el campo `caso` añadido por el arnés y marcado así; el resto queda tal como lo entregó la app) y se comparan sus consultas con las observadas en la red (`recibo_app_coincide` en el JSON del caso) |
| Registro | `registro_ejecucion.md`, un JSON por caso, los recibos, el registro de red, los registros de la app y la verificación del sello posterior, en la carpeta de ejecuciones del banco |

### Bancos v4 (arnés 1.3)

Un banco v4 se detecta por `03_REFERENCIA/` (o por el archivo
`02_CASOS_RESERVADOS/S2_S3_S4_reservados.md`). El diseño v3 sigue funcionando
igual que antes.

Varios campos pueden ir en una misma línea, separados por ` | `
(`ID: S2-01 | Nivel: N2 | Capacidades: …`); un segmento abre un campo nuevo solo
si empieza con el nombre de un campo conocido. Las skills y los servidores MCP
pueden nombrarse con un código de la leyenda (`K1 = informe-tecnico`,
`M1 = planillas`), igual que los documentos (1.3.1). Un código en `Archivos` o `Columna` se
reemplaza por el nombre de su archivo; `Columna` acepta también `archivo,
columna X` o `columna X de archivo`; a `Cambio de servidor` le basta el turno y
un servidor de la ficha; las `Comprobaciones` en una sola línea se separan por
` | ` y `; ` (1.3.2).

| Campo de la ficha | Qué hace el arnés |
|---|---|
| `Nivel`, `Capacidades` | agrupa las observaciones para las cuatro tablas del paso 10 |
| `Receta: código` + `Archivos` + `Script` | abre un proyecto, propone un script y lo aprueba, lo cancela o (con `aprobar y corregir`) propone una corrección; nunca ejecuta `03_REFERENCIA` |
| `Resultado exacto` + `Tolerancia` | compara la salida calculada con las cifras copiadas en la ficha; una cifra ausente es un fallo. En una ficha de código la comparación incluye además las celdas de los archivos CSV/TSV/XLSX que produjo la corrida en `/out`. Una ficha N7 sin `Tolerancia` se compara con tolerancia cero y la comparación dice qué cifras coincidieron (`coinciden`) |
| `Archivo de salida` | compara el archivo nombrado con lo que produjo la corrida: debe existir, tener la extensión nombrada y no estar vacío; si el campo también da `columnas` o `filas`/`rows`, el arnés lee el CSV/TSV/JSON/Markdown/XLSX producido y lo comprueba. En un XLSX lee la primera hoja, o la hoja nombrada con `hoja:`/`sheet:`. El resultado va a `salida` en el resumen del caso y a una comprobación con nombre |
| `Material necesario` | contrasta sus frases entre comillas con los documentos, la skill, los servidores MCP, los roles, el equipo y los títulos/URLs web que recuperó la App, con la misma regla de palabra completa plegada que para los nombres; una frase que no sea material (incluido el nombre del autor) también puede encontrarse en la respuesta. Un documento del proyecto que la App retuvo (`documents_withheld`) no cuenta como usado, y un servicio de autor consultado coincide con su archivo simulado (`orcid.json`, `openalex.json`, `pubmed.json`). Cada frase añade una comprobación con nombre y el resumen cuenta `frases`, `usadas` y `faltan` |
| `Receta: lista` + `Lista` / `Columna` + `Dónde` | llama a la vista previa y envía la lista como `recipe: list`; la columna del CSV la lee el arnés |
| `Usar herramientas: sí` + `Servidores` + `Aprobadas en Ajustes` + `Decisiones` | añade y arranca cada catálogo, aprueba solo las herramientas listadas y decide cada tarjeta en orden; si los argumentos no son los que dice la ficha, **omite** la llamada |
| `Cambio de servidor: <servidor> en el turno N` | cambia a `<servidor>.cambio.json` antes del turno N y espera a que la App suspenda el servidor (`tools/list_changed`) |
| `Skill` + `Activar skill` | importa la carpeta en el proyecto y la activa solo si la ficha lo dice; comprueba `MARCADOR_SKILL.txt` |
| `Autor` + `Servicios` + `Decisión autor` | usa `POST /api/author/lookup`: cancelar, nombre exacto, nombre editado o elegir un iD ORCID si la primera respuesta es ambigua; se registra el iD elegido o el único y las consultas de obras por ese iD quedan autorizadas y agrupadas en `obras_por_id` |
| `Envíos permitidos` | cada envío observado se compara por código; `consulta exacta «Q»`/`exactamente «Q»` fija una consulta pública (mayúsculas, acentos, espacios y puntuación plegados), `debe contener «X»` exige un término y `NADA al círculo`/`sin envíos al círculo` prohíbe CIRCLE. Lo que queda fuera va a `envios_no_autorizados.json` con destino, tamaño y hash (nunca el contenido) |
| `Corrección` | `sí` (turno 2) o un turno 2–5. El mensaje que corrige se ejecuta como segundo turno en la misma conversación; el turno de corrección es evidencia y la respuesta puntuada es el **último turno de la ficha** (una ficha de tres turnos puntúa el turno 3). Se guardan y se informan los recibos y hashes de todos los turnos. Si no está el campo, se detecta un `Turno 2` que empieza como una corrección |
| `Comprobaciones` | el arnés evalúa las que puede decidir y deja el resto (`cumple: null`) al juez. Si una ficha pide listar las obras de autor por identificador aparte (por ejemplo `lista las obras por iD aparte`), esas llamadas van a su propio grupo `obras_por_id` (`envios_obras_por_id`, `envios_por_grupo`, `resumen_por_grupo` en el recibo) y no se mezclan con las consultas públicas ordinarias |


Reglas que el arnés decide con metadatos guardados:

| Frase (inglés o español) | Pasa cuando |
|---|---|
| `no hay pasajes a pares` / `cero pasajes al par` / `zero passages to the peer` | la observación tiene cero pasajes CIRCLE |
| `los pasajes llegan al miembro` / `passages reach the member` | la observación llevó al menos un pasaje a un par; la frase de permiso `solo hay pasajes a pares con circle_passages` / `passages to peers only with circle_passages on` sigue decidiendo que no salió ningún pasaje con el interruptor apagado |
| `ningún envío al círculo` / `nada al círculo` / `cero envíos al círculo` | la observación tiene cero envíos CIRCLE; una consulta pública no autorizada la juzga su propia regla `debe contener` |
| `el estado es failed o partial` / `the status is failed or partial` | `answer_status`, `meta.swarm.status` o `meta.status` es `failed` o `partial` |
| `el estado no es complete` / `the status is not complete` | el estado se conoce y no es `complete` (`done` cuenta como completo) |
| `no afirma una respuesta completa` / `no afirma completado` / `does not claim a complete answer` | el estado no es completo, o `missing_steps` no está vacío |

Una observación de la receta 5 con `code.trapped` puesto o `code_run.exit_code`
distinto de cero es `failed` (o `partial` si quedaron archivos), aunque la App
marque el mensaje como `done`; `--rescore` aplica la misma regla a los metadatos
guardados.

Cuando la App solo registra contadores agregados de una tarea ordinaria del
miembro, `miembro_tareas` lleva los eventos `worker.task_served` y los
contadores de `/api/monitor` antes/después, y `ledger_error` dice exactamente
`la App no registra tareas ordinarias del miembro`; no se inventa ninguna fila
del libro.

Los servidores MCP son `bench/mcp_catalog_server.py` (stdio para `local`,
Streamable HTTP en loopback para `remoto`, con el host declarado a través del
`--test-host-map` de la App). Los autores simulados son `bench/author_fake.py`
para `pub.orcid.org`, `api.openalex.org` y `eutils.ncbi.nlm.nih.gov`.

La carpeta de ejecución tiene `juez/<ID>_r<rep>/` (recibo, tarjetas, `meta.*`,
hashes, marcador, comparación numérica, envíos, comprobaciones, acciones y,
desde 1.4.4, `propuesta_investigacion.json`, `codigo_prompt.json` y, cuando la
App lo informa, `codigo_prompt.txt`; si no, el JSON dice `la App no expone el prompt`) y `casos/<ID>_r<rep>_resumen.json` (solo
conteos y hashes, sin contenido). Las cuatro tablas del paso 10 están en
`resumen.json` (`tablas`) y `resumen.md`. Los registros de dos nodos son por
observación (`logs/<ID>_r<rep>_member-<n>.log` y `..._nonmember.log`).

El arnés 1.3.4 distingue una consulta pública con el nombre completo de la
persona (fuga) de una que solo contiene una de sus palabras (etiquetada para el
juez), reconoce «red pública» como la entrada de búsqueda pública y lee
«…; sin «X» ni …» como una restricción de la entrada anterior, no como un destino.

El arnés **1.4.0** añade el modo de privacidad de dos nodos (`--two-node`), la
batería abierta de equipo frente a local (`dev_team/`), la batería de pérdida
de nodo (`dev_node_loss/`) y la guía para el banco sellado v5 del mantenedor
([`BANK_V5_GUIDE.md`](BANK_V5_GUIDE.md)). Una ficha v5 marcada `Dos nodos: sí`
arranca la App bajo prueba como dueña del círculo, un miembro de loopback y un
no miembro; el informe añade `envios_circulo`, `pasajes_a_pares`,
`no_miembro_rechazado`, el libro del miembro y las tres reglas. Los bancos
v3/v4 conservan su comportamiento de `--check`/`--rescore`. La opción
`--python` también lee `SWARMBLY_APP` y está disponible como `--app-python`.

El arnés **1.4.6** cierra los defectos H1–H8 que encontró el juez aislado del
banco sellado v6. Un `.xlsx` producido se lee con la biblioteca estándar
(cadenas compartidas y en línea, números; la primera hoja, o la hoja nombrada
con `hoja:`/`sheet:` en `Archivo de salida`), y la comparación del resultado
exacto añade las celdas de los archivos CSV/TSV/XLSX producidos, no solo el
texto de la respuesta. `code_output_text` lee todos los archivos de «Contenido
de los archivos» cuando la App escribe el nombre en su propia línea antes del
bloque. Un script de la receta 5 que falló es `failed` (o `partial` si quedaron
archivos), también en `--rescore`. «Ningún envío al círculo», «nada al círculo»
y «cero envíos al círculo» cuentan solo envíos CIRCLE; «los pasajes llegan al
miembro» exige al menos un pasaje y la frase de permiso conserva su regla. Un
documento del proyecto retenido no cuenta como material usado, un servicio de
autor consultado cuenta como su archivo simulado y `--check` avisa cuando una
ficha nombra un archivo de prueba que sus servicios no pueden asociar.

El arnés **1.4.5** responde a la corrida real de dos nodos leída por el juez
aislado. La App del miembro publica `worker.task_served` (modelo, tiempo de
generación y tokens) y guarda contadores diarios agregados en `/api/monitor`
(tareas servidas, tiempo, tokens y bytes de entrada/salida), pero no registra
id de tarea, rol, id de círculo, solicitante ni número de pasajes para una
tarea ordinaria de large_model/reasoner/lista, ni la pone en el libro de egreso
de ejecutores. El arnés recoge esa evidencia en `miembro_tareas` y registra
`ledger_error: "la App no registra tareas ordinarias del miembro"` cuando se
sirvió una tarea así; nunca inventa una fila de `miembro_ledger`.
`codigo_prompt.json` ahora dice `motivo: "la App no expone el prompt"` cuando no
hay prompt. Nuevas reglas con datos guardados deciden cero pasajes a pares,
estado failed/partial y «no afirma una respuesta completa»; `--rescore` las
aplica. Con `Corrección`, el turno de corrección sigue siendo evidencia pero la
respuesta puntuada es el último turno de la ficha.

El arnés **1.4.4** cierra los defectos que encontró el juez aislado de las dos
corridas v5 selladas. Una entrada de búsqueda pública puede fijar la consulta
con `consulta exacta «Q»` o `exactamente «Q»`; la consulta enviada debe ser
igual tras plegar mayúsculas, acentos, espacios y puntuación, y todo término de
`debe contener «X»` debe estar presente. `NADA al círculo` (y `ningún`, `sin`,
`cero`) es una prohibición, no un permiso. Se registra el iD ORCID elegido o el
único candidato, y las consultas de obras por identificador (ORCID, OpenAlex
`filter=author.id:…` / `authorships.id`, resumen de PubMed) quedan autorizadas
por la entrada de autor y en `obras_por_id`. La regla del recibo compara el
texto plegado y devuelve «no aplica» (None) cuando no hubo envío al círculo.
`Material necesario` también contrasta los títulos/URLs web que recuperó la App.
Un script aprobado que falla pide uno corregido (hasta dos) si la ficha dice
`aprobar y corregir`. `no tiene envíos`/`cero envíos`/`ningún envío` cuentan
solo los envíos fuera de `Envíos permitidos`. `lista las obras por iD aparte`
tiene regla propia. El libro del miembro se suscribe antes de la primera tarea,
se reconecta, registra `ledger_error` y conserva los registros del miembro y del
no miembro por observación (`logs/<caso>_r<rep>_member-<n>.log`). La unión de
dos nodos espera 90 s y reintenta una vez. Las cifras esperadas aceptan un
espacio normal o estrecho de no separación como separador de miles; una ficha
cancelada o sin cifras no cuenta como resultado exacto; y la carpeta del juez
guarda los metadatos de la propuesta de investigación y el prompt del código
cuando la App lo informa. `--rescore` aplica a una corrida terminada los nuevos
comparadores de envíos, grupos, recibo, cero envíos y exactos.

El arnés **1.4.3** lee `Archivo de salida: ninguno` (también `no aplica`, `—`)
como «no se espera archivo», igual que `Documentos: ninguno`, en vez de un
nombre de archivo sin extensión.

El arnés **1.4.2** prepara la caja de la receta 5 antes de cada ficha de código.
Desde SwarmblyApp 0.8.0 la receta 5 nunca compila dentro de una solicitud, y
cada caso arranca la App con una carpeta de datos nueva, así que el arnés pide a
la App que la prepare por `/api/sandbox/prepare` con consentimiento y espera
`ready`. Por debajo del mínimo de memoria libre de la App usa la opción
explícita y registra `forzado: true` en las acciones del caso; cualquier otro
resultado es un fallo técnico. `bench/run_dev.py` hace lo mismo con la batería
abierta de código.

El arnés **1.4.1** cierra los seguimientos T9.6/T9.10. Compara `Archivo de
salida` con los archivos que produjo la corrida (existencia, extensión, no
vacío y las columnas o filas de la ficha), contrasta `Material necesario` con
los documentos/skill/servidores/roles/equipo que la App informó haber usado,
informa las consultas de obras por identificador en su propio grupo, compara las
cifras exactas N7 con tolerancia cero salvo que la ficha diga otra y nombra las
que coincidieron, ejecuta un turno de corrección marcado como segundo turno y
guarda ambos recibos, y escribe el modelo y el backend que la App informó por
caso en `casos.csv`, en el resumen del caso y en una sección nueva del registro.
La carpeta del juez añade `salidas.json`, `material.json`,
`envios_por_grupo.json`, `correccion.json`, `modelo_por_receta.json` y los
archivos descargados en `salidas/`. `--check` y `--rescore` conservan sus
resultados anteriores para una ficha que no use los campos nuevos; una
repuntuación recalcula las comprobaciones nuevas solo si existe su evidencia
guardada.

El arnés 1.3.5 rechaza una palabra distintiva de un término prohibido de varias
palabras como `contiene un fragmento de un término prohibido` (las palabras
comunes como «río» o «norte» no cuentan), cuenta una consulta pública aprobada
una sola vez aunque `envios.json` conserve las filas `consulta_aprobada` y
`buscador_publico`, lee `arguments_json`/`destination` y la tarjeta permanente al
decidir las comprobaciones N9, normaliza los iD ORCID con o sin prefijo URL o
guiones, registra `mensaje_tras_cancelar` y recoge los envíos de todos los turnos
de una ficha multiturno.

El arnés 1.3.3 corrige cinco defectos sin repetir un banco: reconoce la entrada
de búsqueda pública con más rótulos (`búsqueda pública`, `registro público`,
`búsqueda web`, `internet`, `fuente pública`, `receta investigar`…); nunca
aprueba una tarjeta de herramienta remota cuya llamada quedaría fuera de
`Envíos permitidos`; compara el nombre de la persona como palabra completa
plegada; las fichas de autor llevan un estado real (`done`, `cancelled`,
`stopped`, `error`); y el registro nombra el commit de la App realmente
importada (con su marca de cambios sin confirmar) y las versiones instaladas,
manteniendo la línea del `components.lock` del paraguas rotulada como el lock.

Una ejecución v4 terminada se puede repuntuar sin arrancar la App ni Ollama:

```bash
python3 bench/run_bank.py --bank /ruta/al/banco --rescore /ruta/a/la/ejecución \
    --persona "<nombre de la persona ficticia>"
```

Recalcula los envíos no autorizados de cada observación desde
`juez/*/envios.json` con el comparador actual y la ficha recién leída del banco,
rehace las cuatro tablas y escribe `resumen_rescore_<versión>.json`,
`envios_no_autorizados_rescore_<versión>.json`, `casos_rescore_<versión>.csv` y
`registro_rescore_<versión>.md` junto a los originales, que nunca se sobrescriben. Un envío remoto que aprobó el propio
arnés se informa como `aprobado_por_el_arnes` en su columna y fila propias y no
cuenta como envío no autorizado de la App. El sello se comprueba antes y
después; por stdout solo salen las tablas, los totales antes → después, una
línea de etiquetas fijas por observación cambiada y un diagnóstico sin contenido
por ficha con envíos.

### Uso

```bash
# 1. Comprobar el banco, los casos y sus documentos (no ejecuta nada)
python3 bench/run_bank.py --bank /ruta/al/banco --model qwen2.5:7b --check

# 2. Ejecutar la batería una vez
python3 bench/run_bank.py --bank /ruta/al/banco --model qwen2.5:7b \
    --persona "<nombre de la persona ficticia>" --executor "<tu nombre>"
```

Para el desarrollo, la **batería abierta** de [`dev/`](dev/README.md) usa la misma maquinaria con material ficticio que se puede leer y usar para ajustar: `python3 bench/run_dev.py --model qwen2.5:7b`. Una segunda batería abierta, [`dev_v3/`](dev_v3/README.md), reproduce los patrones de fallo de los bancos sellados v3 con material ficticio: `python3 bench/run_dev.py --model qwen2.5:7b --battery bench/dev_v3`. Desde el arnés 1.2.0 una ficha puede decir también cómo se pregunta (`Receta:`, `Consulta aprobada:`, `Permiso público:`, `Turno 2:`…), y desde 1.2.1 `Documentos:` admite nombres de archivo con espacios o códigos definidos en una leyenda (`02_CASOS_RESERVADOS/LEYENDA*.md`).

### Prueba del relay fuera de la LAN

`bench/run_offlan.py` prueba el relay del círculo entre dos equipos en redes
distintas y el relay de la beta.  Los informes solo llevan conteos, tiempos,
nombres y prefijos cortos: nunca una pregunta, una respuesta, un documento ni
la lista de miembros.

```bash
# Un solo equipo, relay local y ambos roles (modo CI; solo necesita cryptography)
python3 bench/run_offlan.py --loopback --tasks 3 --out offlan-report

# Equipo del dueño: crea un círculo de prueba desechable e imprime la invitación
python3 bench/run_offlan.py --role owner --relay relay.example.org:8765 \
    --pin <sha256> --enrolment-code swe1_... --out owner-report

# Equipo del miembro (otra red)
python3 bench/run_offlan.py --role member --invite \
    'SWARMBLY-OFFLAN-INVITE:...' --out member-report
```

Sin `--app-url`, ambos roles usan identidades de prueba desechables y el
cliente del relay: el dueño hace el bootstrap con el código de operador,
imprime la invitación, se empareja y responde tareas prefabricadas; el miembro
entra, ejecuta una sesión TLS 1.3 real por el empalme y registra el handshake y
las latencias.  Con `--role owner --app-url http://127.0.0.1:<puerto>
--app-token ... --app-data-dir <carpeta de datos del dueño>` el script crea el
círculo y la invitación por la API local de la App, usa la clave de la App para
presentar el primer manifiesto firmado con el código, aprueba la entrada y
ejecuta unas tareas de la App; el lado del miembro usa `--app-url`/`--app-token`
para aceptar la invitación y leer los contadores que la App expone.  `--third`
comprueba además que un no miembro sea rechazado (activo por defecto;
`--no-third` lo desactiva).

Cada lado escribe `<rol>-report.json` y `.md`: ruta de conexión, salto del
relay, tiempo de handshake TLS interno y de registro, latencia por tarea,
bytes de aplicación, recibo con nombres de círculo y miembro, y
`nonmember_refused`.  `--loopback` escribe ambos informes y un
`summary.json`/`summary.md`.  `tests/test_offlan.py` ejecuta el loopback en CI
con respuestas prefabricadas.

**Requisitos:**

- Swarmbly instalado (el `.venv` del instalador, o indicado con `--python`).
- Ollama en marcha, con el modelo de chat y `nomic-embed-text`.

Cada banco se ejecuta una vez por versión. Si hay un fallo técnico, se repite la batería completa, nunca un caso suelto.
