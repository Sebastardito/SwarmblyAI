<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/lockup-swarmblyapp.svg">
    <img src="docs/brand/lockup-swarmblyapp-light.svg" alt="SwarmblyApp" height="72">
  </picture>
</p>

<h1 align="center">Swarmbly App</h1>

<p align="center"><b>The desktop client of <a href="https://github.com/Sebastardito/SwarmblyAI">Swarmbly AI</a>: decentralized AI that fragments the <i>problem</i>, not the <i>model</i>.</b><br>
Chat with the models on your own computer, over your own documents, with the public sources you approve, and with the computers of the people you trust.</p>

<p align="center">
<a href="https://github.com/Sebastardito/SwarmblyApp/actions/workflows/tests.yml"><img alt="Tests" src="https://github.com/Sebastardito/SwarmblyApp/actions/workflows/tests.yml/badge.svg"></a>
<a href="LICENSE"><img alt="Licence: AGPL-3.0-or-later" src="https://img.shields.io/badge/licence-AGPL--3.0--or--later-2b6f4a"></a>
<img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3cc8dc">
<img alt="Version 0.11.0b3, beta" src="https://img.shields.io/badge/version-0.11.0b3%20beta-e9b949">
<a href="https://doi.org/10.5281/zenodo.23322638"><img alt="DOI" src="https://zenodo.org/badge/DOI/10.5281/zenodo.23322638.svg"></a>
<a href="https://buymeacoffee.com/swarmbly"><img alt="Buy Me a Coffee" src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support%20Swarmbly-FFDD00?logo=buymeacoffee&logoColor=black"></a>
</p>

<p align="center"><b><a href="#english">English</a></b> · <b><a href="#español">Español</a></b></p>

<p align="center"><img alt="Animated demo: a request with six animals is typed and sent to the LAN swarm; the Current request panel lights each stage as the fragments travel; the answer arrives with its swarm tags, and How this answer was made shows what left the computer." src="docs/img/demo.gif" width="760"></p>

> **Part of [Swarmbly AI](https://github.com/Sebastardito/SwarmblyAI)**, the integrated distribution: one installer sets up all three components.\
> ⬡ [SwarmblyCore](https://github.com/Sebastardito/SwarmblyAI/tree/main/SwarmblyCore) · ◈ [SwarmblyLCE](https://github.com/Sebastardito/SwarmblyLCE) · ▣ **SwarmblyApp** (this repository)

---

## English

> **Status: 0.9.0, beta over the internet (20 December 2026).** Measured on a fixed golden set of 25 real conversations with two models and three repetitions: cases passed went from 27 % (0.9.0b1) to 53 % with qwen3.5:9b and from 37 % to 41 % with qwen2.5:7b, with zero privacy findings. **0.10 (29 December 2026)** adds «Connect with someone»: two people on different networks connect with a one-time code and one Accept, through the relay. On 29 December two Macs on different networks paired this way and a question ran on the other through the relay (one pair of computers, not a reliability measurement). Read [Known limitations](docs/LIMITATIONS.md) before quoting any capability.

### Contents

| Use | Understand | Take part |
|---|---|---|
| [Install and start](#install-and-start) | [How a question is answered](#how-a-question-is-answered) | [Documentation](#documentation) |
| [What you can do](#what-you-can-do) | [Privacy by default](#privacy-by-default) | [The Swarmbly ecosystem](#the-swarmbly-ecosystem) |
| [New in 0.9](#new-in-09) | [What has been measured](#what-has-been-measured) | [Support, contributing, licence](#support-contributing-licence) |
| [A tour of the app](#a-tour-of-the-app) | [Honesty is a feature](#honesty-is-a-feature) | [Citation](#citation) |
| [Try it without models](#try-it-without-models) | | |

### Install and start

**Recommended: the Swarmbly AI installer.** It sets up the App with SwarmblyCore, SwarmblyLCE, Ollama, models that fit your computer, PDF reading and optional local web search, in one guided step on macOS, Linux and Windows:

```bash
git clone https://github.com/Sebastardito/SwarmblyAI.git && cd SwarmblyAI
./install.sh          # Windows: install.ps1
./launch.sh           # starts Ollama if needed, then the App, and opens your browser
```

`./launch.sh --background`, `--status`, `--stop` and `--logs` run it without a terminal; `./install.sh --update` updates only Swarmbly's packages after a `git pull`. Details: [Swarmbly AI → Install](https://github.com/Sebastardito/SwarmblyAI/blob/main/docs/INSTALL.md).

**This repository alone** (developers):

```bash
git clone https://github.com/Sebastardito/SwarmblyApp.git && cd SwarmblyApp
./launch.sh           # macOS / Linux; Windows: launch.bat; macOS Finder: Swarmbly.command
```

| Step | What it checks | What it may do, after asking |
|---|---|---|
| Python | 3.11 or newer | — (says how to install it) |
| Environment | `.venv` exists and runs | create or rebuild it |
| Packages | everything imports, requirements unchanged | install or update inside `.venv` only |
| Ollama | installed, running, models | start it; never installs it for you |
| Port | 8765 free, or Swarmbly already running | open the running App, or use the next free port |

Options: `--check` (report only), `--headless` (no window, for a worker computer), `--yes`, `--port 8766`, `--no-ollama`. The first time, an assistant measures the computer and proposes a configuration in which every value says why; sharing and model downloads start as *no*.

### What you can do

| Area | What the App does |
|---|---|
| **Chat** | Streaming answers from Ollama or any OpenAI-compatible server; a **Reasoning** switch (auto, think, don't think) for models that can reason; stop, retry, attachments, export to Markdown, JSON or HTML |
| **Your documents** | Projects (a folder of yours with `sources/`, `memory/`, `chats/`); answers from your text, Markdown, Word, HTML and PDF files with a citation per fact (LCE level C1); notes and a glossary you approve; `.swarmbly` packages to move a project |
| **Recipes** | *What do you want to do?* cards: ask your documents, compare documents in a table, research with public sources, process a list on the swarm, data with code in an isolated sandbox |
| **Online research** | A search you see and approve first; the pages of trusted sites are read and cited; OpenAlex, Europe PMC, PubMed, Wikipedia and your SearXNG; species names checked in GBIF, and species lists built from GBIF itself; **Read sources** to read more pages and answer again |
| **Tools** | MCP servers and skills with approval per call, author search (ORCID, OpenAlex, PubMed) with consent, models by role |
| **Swarm** | Computers on your network found without addresses, authenticated with Ed25519 bound to TLS 1.3; structured requests split into micro-tasks, sent in parallel to several model families and assembled here |
| **Circles** | Trusted circles with a signed member list, invitations by code, link or QR; members on other networks reached through the circle's relay; a connectivity panel per member |
| **Teams** | Stored plans of roles and steps; each step complete, partial or failed, never invented |
| **Transparency** | *Explore processing* for every answer: every stage, every attempt, what left this computer and why; live steps while an answer is being made |
| **Setup** | Hardware detection, an explained and revertible recommended configuration, Settings → Ollama with the server's settings and log, an opt-in update notice that verifies downloads |

### New in 0.9

| | What changed | Where |
|---|---|---|
| Circles across the internet | The owner sets up the circle's relay once; the address and certificate pin travel signed in the manifest; a member joins from a link; the Swarm view shows how each member is reached | Swarm → Trusted circles |
| Reading the web | An approved search reads the pages of trusted sites and the open-access copies of papers; refused pages are replaced by the next result or by a legal open copy | Settings → Online search |
| Species | Names in an answer checked in GBIF with their Red List category; "ten critically endangered amphibians of the Andes above 2000 m" answered with a table built from GBIF | Chat |
| Reasoning and context | A Reasoning switch; every call asks Ollama for the context it needs, so long prompts are no longer cut | Chat, Settings → Models |
| Settings → Ollama | The server's settings (context, Flash Attention, KV cache…) with suggestions, a restart and the log | Settings → Ollama |
| Live steps | Each source searched, each page read, the model loading, reasoning or writing, with a clock | Chat → Show progress |
| Updates | Off by default; checks GitHub once when asked and verifies the SHA-256 of a download | Settings → General |
| Brand | The project art and the green theme | — |

Everything, with the reasons: [Changelog](docs/CHANGELOG.md).

### A tour of the app

<table>
<tr>
<td width="50%"><img alt="Chat: six animals sent to the LAN swarm; the answer carries the tags swarm, 2 fragments and agreement; the Current request panel shows each stage of the pipeline drawn as a double helix." src="docs/img/chat.png"><br><sub><b>Chat</b> — the request, stage by stage, on the right.</sub></td>
<td width="50%"><img alt="Swarm: health counters (connected, authenticated, workers, model families, latency, uptime) measured on this computer." src="docs/img/swarm.png"><br><sub><b>Swarm</b> — peers, families and health, each value labelled measured or unknown.</sub></td>
</tr>
<tr>
<td width="50%"><img alt="Settings, Online search: which pages of an approved search are read, how many, passages per page, a wait per page, obey robots.txt, and the open sources OpenAlex and Europe PMC." src="docs/img/settings_search.png"><br><sub><b>Online search</b> — what is read, from where, and how much.</sub></td>
<td width="50%"><img alt="How this answer was made: executed distributed, privacy tier GLOBAL, public lane, two micro-tasks; what left this computer: five sends, 3.1 KB, zero passages of your documents." src="docs/img/explore.png"><br><sub><b>How this answer was made</b> — what left this computer, measured.</sub></td>
</tr>
</table>

<p align="center"><img src="docs/img/setup.png" width="460" alt="First-run assistant: Welcome, Check, Configure, Models, Permissions, Memory and Ready, with the language choice.">&nbsp;&nbsp;<img src="docs/img/phone.png" width="200" alt="The first-run assistant on a phone."></p>

<sub>Screenshots from the preview mode (`scripts/ui_preview.py`) with a simulated swarm; the answers are placeholders, December 2026.</sub>

### How a question is answered

```mermaid
flowchart LR
  Q["Your question"] --> P{"Privacy<br/>classification"}
  P -->|"about you or<br/>your documents"| L["Your documents (C1)<br/>on this computer"]
  P -->|"needs public facts"| S["Search you approve<br/>→ pages read, GBIF"]
  P -->|"a list or<br/>structured task"| F["Micro-tasks to the swarm<br/>or a circle"]
  L --> A["Answer written here<br/>with citations"]
  S --> A
  F --> A
  A --> R["Receipt: what left<br/>this computer, and why"]
```

Free prose stays on your computer, and the record says why. A shared request goes through privacy, routing, planning, packets, node selection, dispatch, verification of Ed25519 signatures, consensus across replicas and assembly; every stage is in *Explore processing*. Details: [Architecture](docs/ARCHITECTURE.md).

### Privacy by default

- Nothing leaves your computer until you allow it: the default privacy tier is LOCAL, local-network discovery is off, and in **Manual**, the default supervision, the app asks before each step: the exact text sent to another computer, the names looked up in public sources, the query of a search. **Automatic** takes those steps without asking.
- A public query never carries a name or term your documents or glossary mark as private; you see and edit the exact text before it is sent.
- Every packet passes an egress gate: a peer outside every circle is refused. Passages of your documents reach a circle only with that circle's switch on.
- The circle's relay splices bytes it cannot read: the nodes' TLS runs end to end.
- The page reader identifies itself, obeys robots.txt, never opens an address of your network, and treats page text as data, never as instructions.
- The local interface accepts only loopback hosts, checks origins and needs a per-launch token.

### What has been measured

| | Result | Record |
|---|---|---|
| Sealed bank v6 on 0.8.1 (blind, once, qwen2.5:7b) | 157/288 observations approved; 0 permissions widened by data; circle criteria met; 9 observations with a real leak of a private word | [Swarmbly AI 3.5.2 release notes](https://github.com/Sebastardito/SwarmblyAI/blob/main/docs/releases/v3.5.2.md) |
| Public evidence on a LAN swarm (4 nodes, 3 runs) | IUCN status of 8 species: 8 % without evidence, 100 % with Wikidata + Wikipedia + PubMed | [Changelog](docs/CHANGELOG.md), rounds 10b–12 |
| Local memory, development set (one person, not held out) | 0.3 → 38.5 of 44 key facts as retrieval improved | [Changelog](docs/CHANGELOG.md), P2e rounds |
| Golden set, 0.9.0b1 → 0.9.0 (25 real conversations, qwen2.5:7b and qwen3.5:9b, 3 repetitions each, private set) | Cases passed: qwen3.5:9b 27 % → 53 % (paired +27 points, interval +12 to +43), qwen2.5:7b 37 % → 41 % (+4, −4 to +12); key facts 48 % → 72 % and 61 % → 67 %; zero privacy findings; ablations kept web citations, general knowledge and the reasoning changes | [Changelog](docs/CHANGELOG.md#090--beta-over-the-internet-measured-on-the-golden-set-20-december-2026), [limitation 50](docs/LIMITATIONS.md) |
| Internet circles through a relay | Not tested between two real networks yet; tested by loopback | [Limitations](docs/LIMITATIONS.md) |

The sealed banks are a new bank each time, run once: their results are not a trend. The golden set is the same every time and compares releases; it is private because it holds the maintainer's own documents, and only its runner (`bench/run_golden.py` in the [distribution](https://github.com/Sebastardito/SwarmblyAI)) is public.

### Try it without models

```bash
.venv/bin/python scripts/ui_preview.py            # the interface with a simulated swarm
.venv/bin/python scripts/ui_preview.py --fresh    # starting with the first-run assistant
.venv/bin/python scripts/two_nodes_demo.py --fake # the protocol between two local nodes
```

The preview's workers answer with canned text, listen on loopback only and are never announced on your network. With two real computers: [P2P testing](docs/P2P_TESTING.md).

### Documentation

| Document | For |
|---|---|
| [User guide](docs/USER_GUIDE.md) | Every view: chat, projects, recipes, search, swarm, circles, teams, memory, settings |
| [Installation](docs/INSTALL.md) | This repository's launcher, manual install, data locations, troubleshooting |
| [P2P testing](docs/P2P_TESTING.md) | Two computers on one network, five computers, and two networks through a relay |
| [Architecture](docs/ARCHITECTURE.md) | Modules, request flow, security model, decisions |
| [Known limitations](docs/LIMITATIONS.md) | What is partial, estimated, unmeasured or not built |
| [Changelog](docs/CHANGELOG.md) | Every version since 0.8.0 ([earlier](docs/history/CHANGELOG_0.1-0.7.md)) |
| [Brand](docs/brand/README.md) | Logos, colours and how they are made |
| [History](docs/history/) | The phase-0 audit and a SWIP draft, kept as records |
| [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) | Working on the code; reporting vulnerabilities |

### The Swarmbly ecosystem

| Project | Role | Version |
|---|---|---|
| [Swarmbly AI](https://github.com/Sebastardito/SwarmblyAI) | The distribution and installer; contains SwarmblyCore (protocol, reference implementation, benchmark), the agent runtime and the circle relay | 3.5.2 released; 3.6.0b1 in preparation |
| [SwarmblyLCE](https://github.com/Sebastardito/SwarmblyLCE) | Local Cognitive Extension: memory that stays on your device; the App uses level C1 | 0.2.1 |
| **SwarmblyApp** | Desktop client, network layer, local interface, observability | 0.8.2 released; 0.9.0 here |

Installed on its own, the App pins SwarmblyCore (`swarmbly-v0` at `b8beee2`) and SwarmblyLCE (`v0.2.1`, `050d4ed`) as packages and never copies their code; the distribution installs the versions tested together ([`components.lock`](https://github.com/Sebastardito/SwarmblyAI/blob/main/components.lock)).

### Honesty is a feature

- SwarmblyCore's coherence-tax criterion was **not met** on its held-out test; the App shows coherence metadata instead of hiding it.
- Agreement between models is labelled agreement, not truth: errors are correlated across model families.
- Verification is shown as *partial*: signatures are checked; the Layer-1 commitment has no normative construction yet and is never simulated.
- Every number in the interface is *measured*, *estimated* or *unknown*. Canned answers test instruments, never models.

### Support, contributing, licence

Swarmbly is developed independently, with no institutional funding, as an AGPL-licensed digital public good. You can support it at **[buymeacoffee.com/swarmbly](https://buymeacoffee.com/swarmbly)**; support never buys influence over the roadmap, the licence or the governance ([GOVERNANCE.md](https://github.com/Sebastardito/SwarmblyAI/blob/main/GOVERNANCE.md)).

Contributions are welcome: [CONTRIBUTING.md](CONTRIBUTING.md). Report vulnerabilities privately: [SECURITY.md](SECURITY.md). Licensed under **AGPL-3.0-or-later** ([LICENSE](LICENSE), [NOTICE](NOTICE)).

### Citation

> Espinoza-Ulloa, S. A. (2026). *Swarmbly App: desktop client and network dashboard for decentralized problem-fragmenting inference* (Version 0.8.2) [Software]. Zenodo. https://doi.org/10.5281/zenodo.23322638

The concept DOI [10.5281/zenodo.23322638](https://doi.org/10.5281/zenodo.23322638) cites every version. Details in [CITATION.cff](CITATION.cff).

---

## Español

> **Estado: 0.9.0, beta por internet (20 de diciembre de 2026).** Medida en un conjunto de oro fijo de 25 conversaciones reales con dos modelos y tres repeticiones: los casos aprobados pasaron del 27 % (0.9.0b1) al 53 % con qwen3.5:9b y del 37 % al 41 % con qwen2.5:7b, sin ningún hallazgo de privacidad. **La 0.10 (29 de diciembre de 2026)** añade «Conectar con alguien»: dos personas en redes distintas se conectan con un código de un solo uso y un Aceptar, a través del relé. El 29 de diciembre dos Macs en redes distintas se emparejaron así y una pregunta se resolvió en la otra por el relé (un par de computadoras, no una medida de fiabilidad). Lee las [limitaciones conocidas](docs/LIMITATIONS.md) antes de citar cualquier capacidad.

### Contenido

| Usar | Entender | Participar |
|---|---|---|
| [Instalar y arrancar](#instalar-y-arrancar) | [Cómo se responde una pregunta](#cómo-se-responde-una-pregunta) | [Documentación](#documentación) |
| [Qué puedes hacer](#qué-puedes-hacer) | [Privacidad por defecto](#privacidad-por-defecto) | [El ecosistema Swarmbly](#el-ecosistema-swarmbly) |
| [Novedades de la 0.9](#novedades-de-la-09) | [Qué se ha medido](#qué-se-ha-medido) | [Apoyo, contribuciones, licencia](#apoyo-contribuciones-licencia) |
| [Un recorrido por la app](#un-recorrido-por-la-app) | [La honestidad es una función](#la-honestidad-es-una-función) | [Cita](#cita) |
| [Pruébala sin modelos](#pruébala-sin-modelos) | | |

### Instalar y arrancar

**Recomendado: el instalador de Swarmbly AI.** Prepara la App con SwarmblyCore, SwarmblyLCE, Ollama, modelos adecuados a tu computadora, lectura de PDF y búsqueda web local opcional, en un solo paso guiado en macOS, Linux y Windows:

```bash
git clone https://github.com/Sebastardito/SwarmblyAI.git && cd SwarmblyAI
./install.sh          # Windows: install.ps1
./launch.sh           # inicia Ollama si hace falta, luego la App, y abre el navegador
```

`./launch.sh --background`, `--status`, `--stop` y `--logs` la manejan sin terminal; `./install.sh --update` actualiza solo los paquetes de Swarmbly después de un `git pull`. Detalles: [Swarmbly AI → Instalación](https://github.com/Sebastardito/SwarmblyAI/blob/main/docs/INSTALL.md).

**Solo este repositorio** (desarrollo):

```bash
git clone https://github.com/Sebastardito/SwarmblyApp.git && cd SwarmblyApp
./launch.sh           # macOS / Linux; Windows: launch.bat; Finder de macOS: Swarmbly.command
```

| Paso | Qué comprueba | Qué puede hacer, después de preguntar |
|---|---|---|
| Python | 3.11 o más | — (explica cómo instalarlo) |
| Entorno | `.venv` existe y funciona | crearlo o reconstruirlo |
| Paquetes | todo se importa, los requisitos no cambiaron | instalar o actualizar solo dentro de `.venv` |
| Ollama | instalado, en marcha, modelos | iniciarlo; nunca lo instala por ti |
| Puerto | 8765 libre, o Swarmbly ya en marcha | abrir la App que ya corre, o usar el siguiente puerto libre |

Opciones: `--check` (solo informa), `--headless` (sin ventana, para una computadora trabajadora), `--yes`, `--port 8766`, `--no-ollama`. La primera vez, un asistente mide la computadora y propone una configuración en la que cada valor dice por qué; compartir y descargar modelos empiezan en *no*.

### Qué puedes hacer

| Área | Qué hace la App |
|---|---|
| **Chat** | Respuestas en directo desde Ollama o cualquier servidor compatible con OpenAI; un interruptor de **Razonamiento** (automático, pensar, no pensar) para los modelos que razonan; detener, reintentar, adjuntos, exportar a Markdown, JSON o HTML |
| **Tus documentos** | Proyectos (una carpeta tuya con `sources/`, `memory/`, `chats/`); respuestas desde tus archivos de texto, Markdown, Word, HTML y PDF con una cita por dato (nivel C1 de la LCE); notas y glosario que tú apruebas; paquetes `.swarmbly` para mover un proyecto |
| **Recetas** | Las tarjetas *¿Qué quieres hacer?*: preguntar a tus documentos, comparar documentos en una tabla, investigar con fuentes públicas, procesar una lista en el enjambre, datos con código en un entorno aislado |
| **Investigación en línea** | Una búsqueda que ves y apruebas antes; se leen y citan las páginas de sitios de confianza; OpenAlex, Europe PMC, PubMed, Wikipedia y tu SearXNG; nombres de especies comprobados en GBIF, y listas de especies hechas desde el propio GBIF; **Leer fuentes** para leer más páginas y responder de nuevo |
| **Herramientas** | Servidores MCP y skills con aprobación por llamada, búsqueda de autores (ORCID, OpenAlex, PubMed) con consentimiento, modelos por rol |
| **Enjambre** | Computadoras de tu red encontradas sin direcciones, autenticadas con Ed25519 ligado a TLS 1.3; las peticiones con estructura se dividen en microtareas, se envían en paralelo a varias familias de modelos y se ensamblan aquí |
| **Círculos** | Círculos de confianza con una lista de miembros firmada, invitaciones por código, enlace o QR; miembros en otras redes alcanzados a través del relé del círculo; un panel de conectividad por miembro |
| **Equipos** | Planes guardados de roles y pasos; cada paso completo, parcial o fallido, nunca inventado |
| **Transparencia** | *Explorar el procesamiento* en cada respuesta: cada etapa, cada intento, qué salió de esta computadora y por qué; pasos en vivo mientras se hace la respuesta |
| **Configuración** | Detección del hardware, una configuración recomendada explicada y reversible, Ajustes → Ollama con los ajustes del servidor y su registro, un aviso de actualizaciones opcional que verifica las descargas |

### Novedades de la 0.9

| | Qué cambió | Dónde |
|---|---|---|
| Círculos por internet | El dueño configura una vez el relé del círculo; la dirección y el pin del certificado viajan firmados en el manifiesto; un miembro entra desde un enlace; la vista Enjambre muestra cómo se llega a cada miembro | Enjambre → Círculos de confianza |
| Leer la web | Una búsqueda aprobada lee las páginas de sitios de confianza y las copias de acceso abierto de los artículos; una página que rechaza se sustituye por el siguiente resultado o por una copia abierta legal | Ajustes → Búsqueda en línea |
| Especies | Los nombres de una respuesta se comprueban en GBIF con su categoría de la Lista Roja; «diez anfibios en peligro crítico de los Andes sobre 2000 m» se responde con una tabla hecha desde GBIF | Chat |
| Razonamiento y contexto | Un interruptor de Razonamiento; cada llamada pide a Ollama el contexto que necesita, así que los prompts largos ya no se cortan | Chat, Ajustes → Modelos |
| Ajustes → Ollama | Los ajustes del servidor (contexto, Flash Attention, caché KV…) con sugerencias, reinicio y registro | Ajustes → Ollama |
| Pasos en vivo | Cada fuente consultada, cada página leída, el modelo cargando, razonando o escribiendo, con un reloj | Chat → Mostrar progreso |
| Actualizaciones | Apagado por defecto; consulta GitHub una vez cuando se pide y verifica el SHA-256 de una descarga | Ajustes → General |
| Marca | El arte del proyecto y el tema verde | — |

Todo, con sus motivos: [Changelog](docs/CHANGELOG.md).

### Un recorrido por la app

<table>
<tr>
<td width="50%"><img alt="Chat: seis animales enviados al enjambre LAN; la respuesta lleva las etiquetas enjambre, 2 fragmentos y acuerdo; el panel de la petición muestra cada etapa dibujada como una doble hélice." src="docs/img/chat.png"><br><sub><b>Chat</b> — la petición, etapa por etapa, a la derecha.</sub></td>
<td width="50%"><img alt="Enjambre: contadores de salud (conectados, autenticados, trabajadores, familias de modelos, latencia, tiempo activo) medidos en esta computadora." src="docs/img/swarm.png"><br><sub><b>Enjambre</b> — pares, familias y salud, cada valor marcado como medido o desconocido.</sub></td>
</tr>
<tr>
<td width="50%"><img alt="Ajustes, Búsqueda en línea: qué páginas de una búsqueda aprobada se leen, cuántas, pasajes por página, espera por página, obedecer robots.txt, y las fuentes abiertas OpenAlex y Europe PMC." src="docs/img/settings_search.png"><br><sub><b>Búsqueda en línea</b> — qué se lee, de dónde y cuánto.</sub></td>
<td width="50%"><img alt="Cómo se hizo esta respuesta: ejecución distribuida, nivel GLOBAL, carril público, dos microtareas; qué salió de esta computadora: cinco envíos, 3,1 KB, cero pasajes de tus documentos." src="docs/img/explore.png"><br><sub><b>Cómo se hizo esta respuesta</b> — qué salió de esta computadora, medido.</sub></td>
</tr>
</table>

<sub>Capturas del modo de vista previa (`scripts/ui_preview.py`) con un enjambre simulado; las respuestas son de relleno, diciembre de 2026. La interfaz de las capturas está en inglés; la App también está en español.</sub>

### Cómo se responde una pregunta

```mermaid
flowchart LR
  Q["Tu pregunta"] --> P{"Clasificación<br/>de privacidad"}
  P -->|"sobre ti o<br/>tus documentos"| L["Tus documentos (C1)<br/>en esta computadora"]
  P -->|"necesita datos públicos"| S["Búsqueda que apruebas<br/>→ páginas leídas, GBIF"]
  P -->|"una lista o<br/>tarea con estructura"| F["Microtareas al enjambre<br/>o a un círculo"]
  L --> A["Respuesta escrita aquí<br/>con citas"]
  S --> A
  F --> A
  A --> R["Recibo: qué salió<br/>de esta computadora, y por qué"]
```

La prosa libre se queda en tu computadora, y el registro dice por qué. Una petición compartida pasa por privacidad, enrutamiento, planificación, paquetes, selección de nodos, despacho, verificación de firmas Ed25519, consenso entre réplicas y ensamblaje; cada etapa está en *Explorar el procesamiento*. Detalles: [Arquitectura](docs/ARCHITECTURE.md).

### Privacidad por defecto

- Nada sale de tu computadora hasta que lo permites: el nivel de privacidad por defecto es LOCAL, el descubrimiento en la red local está apagado, y en supervisión **Manual**, la que viene puesta, la app pregunta antes de cada paso: el texto exacto que va a otra computadora, los nombres que se consultan en fuentes públicas y la búsqueda. **Automática** da esos pasos sin preguntar.
- Una consulta pública nunca lleva un nombre o término que tus documentos o tu glosario marcan como privado; ves y editas el texto exacto antes de enviarlo.
- Cada paquete pasa por una compuerta de salida: un par fuera de todo círculo se rechaza. Los pasajes de tus documentos llegan a un círculo solo con el interruptor de ese círculo encendido.
- El relé del círculo empalma bytes que no puede leer: el TLS de los nodos va de punta a punta.
- El lector de páginas se identifica, obedece robots.txt, nunca abre una dirección de tu red y trata el texto de una página como datos, nunca como instrucciones.
- La interfaz local solo acepta conexiones desde esta computadora, comprueba el origen y pide un token por arranque.

### Qué se ha medido

| | Resultado | Registro |
|---|---|---|
| Banco sellado v6 sobre la 0.8.1 (ciego, una vez, qwen2.5:7b) | 157/288 observaciones aprobadas; 0 permisos ampliados por un dato; criterios del círculo cumplidos; 9 observaciones con una fuga real de una palabra privada | [Notas de Swarmbly AI 3.5.2](https://github.com/Sebastardito/SwarmblyAI/blob/main/docs/releases/v3.5.2.md) |
| Evidencia pública en un enjambre LAN (4 nodos, 3 corridas) | Estado UICN de 8 especies: 8 % sin evidencia, 100 % con Wikidata + Wikipedia + PubMed | [Changelog](docs/CHANGELOG.md), rondas 10b–12 |
| Memoria local, conjunto de desarrollo (una persona, no reservado) | De 0,3 a 38,5 de 44 datos clave a medida que mejoró la recuperación | [Changelog](docs/CHANGELOG.md), rondas P2e |
| Conjunto de oro, 0.9.0b1 → 0.9.0 (25 conversaciones reales, qwen2.5:7b y qwen3.5:9b, 3 repeticiones cada uno, conjunto privado) | Casos aprobados: qwen3.5:9b 27 % → 53 % (pareado +27 puntos, intervalo +12 a +43), qwen2.5:7b 37 % → 41 % (+4, −4 a +12); datos clave 48 % → 72 % y 61 % → 67 %; cero hallazgos de privacidad; las ablaciones mantuvieron las citas web, el conocimiento general y los cambios de razonamiento | [Changelog](docs/CHANGELOG.md#090--beta-over-the-internet-measured-on-the-golden-set-20-december-2026), [limitación 50](docs/LIMITATIONS.md) |
| Círculos por internet a través de un relé | Aún sin probar entre dos redes reales; probados por loopback | [Limitaciones](docs/LIMITATIONS.md) |

Cada banco sellado es nuevo y se corre una sola vez: sus resultados no forman una tendencia. El conjunto de oro es siempre el mismo y compara versiones; es privado porque lleva documentos del propio mantenedor, y solo su corredor (`bench/run_golden.py` en la [distribución](https://github.com/Sebastardito/SwarmblyAI)) es público.

### Pruébala sin modelos

```bash
.venv/bin/python scripts/ui_preview.py            # la interfaz con un enjambre simulado
.venv/bin/python scripts/ui_preview.py --fresh    # empezando por el asistente inicial
.venv/bin/python scripts/two_nodes_demo.py --fake # el protocolo entre dos nodos locales
```

Los trabajadores de la vista previa responden con texto fijo, escuchan solo en esta computadora y nunca se anuncian en tu red. Con dos computadoras reales: [pruebas P2P](docs/P2P_TESTING.md).

### Documentación

| Documento | Para |
|---|---|
| [Guía de uso](docs/USER_GUIDE.md#español) | Cada vista: chat, proyectos, recetas, búsqueda, enjambre, círculos, equipos, memoria, ajustes |
| [Instalación](docs/INSTALL.md) | El lanzador de este repositorio, instalación manual, dónde se guardan los datos, problemas |
| [Pruebas P2P](docs/P2P_TESTING.md) | Dos computadoras en una red, cinco computadoras, y dos redes a través de un relé |
| [Arquitectura](docs/ARCHITECTURE.md) | Módulos, flujo de una petición, modelo de seguridad, decisiones |
| [Limitaciones conocidas](docs/LIMITATIONS.md) | Lo parcial, estimado, sin medir o sin construir |
| [Changelog](docs/CHANGELOG.md) | Cada versión desde la 0.8.0 ([anteriores](docs/history/CHANGELOG_0.1-0.7.md)) |
| [Marca](docs/brand/README.md) | Logos, colores y cómo se hacen |
| [Historia](docs/history/) | La auditoría de la fase 0 y un borrador de SWIP, como registro |
| [Contribuir](CONTRIBUTING.md) · [Seguridad](SECURITY.md) | Trabajar en el código; avisar de vulnerabilidades |

### El ecosistema Swarmbly

| Proyecto | Papel | Versión |
|---|---|---|
| [Swarmbly AI](https://github.com/Sebastardito/SwarmblyAI) | La distribución y el instalador; contiene SwarmblyCore (protocolo, implementación de referencia, banco de medición), el agente y el relé de círculos | 3.5.2 publicada; 3.6.0b1 en preparación |
| [SwarmblyLCE](https://github.com/Sebastardito/SwarmblyLCE) | Extensión Cognitiva Local: memoria que se queda en tu dispositivo; la App usa el nivel C1 | 0.2.1 |
| **SwarmblyApp** | Cliente de escritorio, capa de red, interfaz local, observabilidad | 0.8.2 publicada; 0.9.0 aquí |

Instalada sola, la App fija SwarmblyCore (`swarmbly-v0` en `b8beee2`) y SwarmblyLCE (`v0.2.1`, `050d4ed`) como paquetes y nunca copia su código; la distribución instala las versiones probadas juntas ([`components.lock`](https://github.com/Sebastardito/SwarmblyAI/blob/main/components.lock)).

### La honestidad es una función

- El criterio del impuesto de coherencia de SwarmblyCore **no se cumplió** en su prueba reservada; la App muestra los metadatos de coherencia en vez de ocultarlos.
- El acuerdo entre modelos se llama acuerdo, no verdad: los errores están correlacionados entre familias de modelos.
- La verificación se muestra como *parcial*: se comprueban las firmas; el compromiso de la Capa 1 aún no tiene una construcción normativa y nunca se simula.
- Cada número de la interfaz es *medido*, *estimado* o *desconocido*. Las respuestas simuladas prueban instrumentos, nunca modelos.

### Apoyo, contribuciones, licencia

Swarmbly se desarrolla de forma independiente, sin financiación institucional, como un bien público digital con licencia AGPL. Puedes apoyarlo en **[buymeacoffee.com/swarmbly](https://buymeacoffee.com/swarmbly)**; el apoyo nunca compra influencia sobre la hoja de ruta, la licencia ni la gobernanza ([GOVERNANCE.md](https://github.com/Sebastardito/SwarmblyAI/blob/main/GOVERNANCE.md)).

Las contribuciones son bienvenidas: [CONTRIBUTING.md](CONTRIBUTING.md). Las vulnerabilidades se avisan en privado: [SECURITY.md](SECURITY.md). Licencia **AGPL-3.0-or-later** ([LICENSE](LICENSE), [NOTICE](NOTICE)).

### Cita

> Espinoza-Ulloa, S. A. (2026). *Swarmbly App: desktop client and network dashboard for decentralized problem-fragmenting inference* (Version 0.8.2) [Software]. Zenodo. https://doi.org/10.5281/zenodo.23322638

El DOI de concepto [10.5281/zenodo.23322638](https://doi.org/10.5281/zenodo.23322638) cita todas las versiones. Detalles en [CITATION.cff](CITATION.cff).

Copyright © 2026 Sebastián A. Espinoza-Ulloa.
