<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="SwarmblyApp/docs/brand/lockup-swarmblyai.svg">
    <img src="SwarmblyApp/docs/brand/lockup-swarmblyai-light.svg" alt="SwarmblyAI" height="84">
  </picture>
</p>

<h1 align="center">Swarmbly AI</h1>

<p align="center"><b>Decentralized AI that fragments the <i>problem</i>, not the <i>model</i>.</b><br>
A local orchestrator, a private memory and a peer-to-peer network of small models — in one install.</p>

<p align="center">
<a href="LICENSE"><img alt="Licence: AGPL-3.0-or-later" src="https://img.shields.io/badge/licence-AGPL--3.0--or--later-blue.svg"></a>
<img alt="Status: research prototype, beta in preparation" src="https://img.shields.io/badge/status-research%20prototype%20%C2%B7%20beta%20in%20preparation-orange.svg">
<a href="https://github.com/Sebastardito/SwarmblyAI/actions/workflows/distribution.yml"><img alt="distribution" src="https://github.com/Sebastardito/SwarmblyAI/actions/workflows/distribution.yml/badge.svg"></a>
<img alt="macOS · Linux · Windows" src="https://img.shields.io/badge/install-macOS%20%C2%B7%20Linux%20%C2%B7%20Windows-555">
<a href="https://doi.org/10.5281/zenodo.24330451"><img alt="DOI" src="https://img.shields.io/badge/DOI-10.5281%2Fzenodo.24330451-blue.svg"></a>
<a href="https://buymeacoffee.com/swarmbly"><img alt="Buy Me a Coffee" src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support%20Swarmbly-FFDD00?logo=buymeacoffee&logoColor=black"></a>
</p>

<p align="center"><b><a href="#english">English</a></b> · <b><a href="#español">Español</a></b></p>

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/flow_animated_dark.svg">
  <img alt="Animated diagram. A request with six items enters the orchestrator on your computer; it is cut into three fragments that travel once to volunteer nodes running llama, qwen and phi; the results come back and are assembled locally by voting per item. Your documents stay inside the computer." src="docs/figures/flow_animated_light.svg" width="860">
</picture>
</p>

> **Status: research prototype; the beta over the internet is in preparation.** Published measurements, not peer reviewed. Each component states what has been measured and what has not; read [What works today](#what-works-today) before quoting any capability.
>
> **In preparation: 3.6.0b1 — beta over the internet** (SwarmblyApp 0.9.0b1): circles across networks through a relay, reading the web, species lists from GBIF, `launch.sh`. Not released or measured yet; the [roadmap](docs/ROADMAP.md#now-four-phases-to-the-public-beta) says what comes first. Changes: [CHANGELOG](CHANGELOG.md).
>
> **Latest release: [3.5.2 — privacy guard, recipes, teams and tools](docs/releases/v3.5.2.md)** (2026-11-28), DOI to be added once Zenodo mints it. Previous: [3.5.1](docs/releases/v3.5.1.md) (2026-11-27), DOI [10.5281/zenodo.24617542](https://doi.org/10.5281/zenodo.24617542); [3.5.0](docs/releases/v3.5.0.md) (2026-11-21), DOI [10.5281/zenodo.24431442](https://doi.org/10.5281/zenodo.24431442); [3.4.0](docs/releases/v3.4.0.md) (2026-11-20), DOI [10.5281/zenodo.24412216](https://doi.org/10.5281/zenodo.24412216); [3.3.0](docs/releases/v3.3.0.md) (2026-11-17), DOI [10.5281/zenodo.24330451](https://doi.org/10.5281/zenodo.24330451); [3.2.0](docs/releases/v3.2.0.md) (2026-11-15), DOI [10.5281/zenodo.24265876](https://doi.org/10.5281/zenodo.24265876); [3.1.0](docs/releases/v3.1.0.md) (2026-11-09), DOI [10.5281/zenodo.24070646](https://doi.org/10.5281/zenodo.24070646); [3.0.1](docs/releases/v3.0.1.md) (2026-11-07), [3.0.0](docs/releases/v3.0.0.md), DOI [10.5281/zenodo.23650763](https://doi.org/10.5281/zenodo.23650763).

---

## English

### Contents

| Understand | Use | Take part |
|---|---|---|
| [The idea in one minute](#the-idea-in-one-minute) | [Install](#install) | [How this repository is maintained](#how-this-repository-is-maintained) |
| [The three components](#the-three-components) | [First steps](#first-steps) | [Roadmap](#roadmap) |
| [How a request flows](#how-a-request-flows) | [A tour of the app](#a-tour-of-the-app) | [Support the project](#support-the-project) |
| [What works today](#what-works-today) | [Repository layout](#repository-layout) | [Citation, licence and governance](#citation-licence-and-governance) |
| [The evidence, in figures](#the-evidence-in-figures) | | |

### The idea in one minute

Peer-to-peer AI systems usually split the **model**: its layers live on different machines, and activations cross the network for every generated token, so the slowest machine sets the pace. Swarmbly splits the **problem**, the way shotgun genome assembly splits a genome into reads, overlaps them and builds a consensus.

| | Split the model (pipeline parallelism) | **Swarmbly: split the problem** |
|---|---|---|
| What a node holds | a slice of one big model | a complete small model |
| What crosses the network | activations, on every token | each fragment, once |
| A slow or lost node | stalls the whole chain | is hedged or replaced; the answer falls back to your computer |
| Your private data | travels with the request | never leaves your computer |
| Diversity | one model | several model families that vote per item |

A local orchestrator decides what stays on your computer and what can be shared. Public work that decomposes well (many items to classify, translate or extract) is cut into small tasks; volunteer nodes answer them; the answer is assembled on your computer. Your documents are read in place by a local memory (the LCE) and used only for answers produced on your machine. When an answer needs public facts, only the *names* of the things asked about are looked up (Wikidata, Wikipedia, PubMed and, optionally, a web search engine that runs on your computer).

<p align="center">
<img alt="Animated demo: a request with six animals is typed and sent to the LAN swarm; the Current request panel lights each pipeline stage as the fragments travel; then How this answer was made shows what left the computer." src="docs/img/demo.gif" width="760"><br>
<sub>Interface preview with a simulated swarm (December 2026): the pipeline and monitor are real, the answers are fixed placeholders.</sub>
</p>

### The three components

Swarmbly AI is the integrated distribution of three components. Each keeps its own repository, releases and DOI; this repository brings versions that were tested together, so one download installs everything.

| | Component | What it does | Here | Repository · DOI |
|:-:|---|---|---|---|
| ⬡ | **SwarmblyCore** | Protocol and specification, reference implementation, measurement harness (V0) and benchmark. The orchestrator moves here in the next releases | [`SwarmblyCore/`](SwarmblyCore/) | this repository · [10.5281/zenodo.21956743](https://doi.org/10.5281/zenodo.21956743) |
| ◈ | **SwarmblyLCE** | Local Cognitive Extension: memory that lives only on your device — retrieval over your documents, provenance, forgetting, style card (Γ), signed capsules | [`SwarmblyLCE/`](SwarmblyLCE/) (mirror) | [SwarmblyLCE](https://github.com/Sebastardito/SwarmblyLCE) · [10.5281/zenodo.24330449](https://doi.org/10.5281/zenodo.24330449) |
| ▣ | **SwarmblyApp** | Desktop application: chat, network monitor, settings, peer-to-peer node (mDNS discovery, TLS + Ed25519), public evidence, local web search | [`SwarmblyApp/`](SwarmblyApp/) (mirror) | [SwarmblyApp](https://github.com/Sebastardito/SwarmblyApp) · [10.5281/zenodo.23322638](https://doi.org/10.5281/zenodo.23322638) |

```mermaid
flowchart LR
  subgraph AI["Swarmbly AI · this repository"]
    APP["▣ SwarmblyApp<br/>what you see and run"]
    LCE["◈ SwarmblyLCE<br/>what you know"]
    CORE["⬡ SwarmblyCore<br/>how the swarm works"]
    INST["installer"]
  end
  APP --> LCE
  APP --> CORE
  INST -. "installs" .-> APP
  APP <-->|"P2P · TLS + Ed25519"| NET(("volunteer<br/>nodes"))
```

The exact versions are pinned in [`components.lock`](components.lock) and described in [`docs/COMPONENTS.md`](docs/COMPONENTS.md). SwarmblyCore also ships `swarmbly-agent` 0.1.0, the local agent runtime added in 3.4. The circle relay lives in [`relay/`](relay/README.md), with a deploy kit and a [hosting guide](relay/deploy/HOSTING.md) (3.6.0b1).

### How a request flows

Every request first gets a **lane** (personal, sensitive or public) and then a **route** (local or fragmented). Only public work that splits into independent items ever reaches the network.

```mermaid
flowchart TB
  U["Your request"] --> L{"Lane: is it about you<br/>or sensitive?"}
  L -- "personal or sensitive" --> LOC["Answered on this computer<br/>with your documents (LCE)"]
  L -- "public" --> R{"Router: does it split<br/>into independent items?"}
  R -- "no" --> LOC2["Answered on this computer<br/>(or by a peer with a stronger model, planned)"]
  R -- "yes" --> F["Fragments + public evidence per item"]
  F --> N["Volunteer nodes<br/>(complete small models, different families)"]
  N --> A["Vote per item, assembly<br/>on this computer"]
  LOC --> E["Public facts by name only<br/>(Wikidata, Wikipedia, PubMed, SearXNG)"]
  LOC2 --> E
  E --> OUT["Answer with sources"]
  A --> OUT
  classDef local fill:#1f9d6b22,stroke:#1f9d6b
  classDef net fill:#2a78d622,stroke:#2a78d6
  class LOC,LOC2,A,E local
  class F,N net
```

| Stage | Where | What can leave your computer |
|---|---|---|
| Lane classification | your computer | nothing |
| Routing and fragmentation | your computer | nothing |
| Public evidence | your computer → public sources | the names being asked about, never the question or your documents |
| Approved search | your computer → search sources, pages, GBIF | the text you saw and approved; pages are read here; GBIF gets names or filters only |
| Dispatch | authenticated peers of your circles, on the LAN or through the circle's relay | fragments of public requests, without session id and never a complete request |
| Vote and assembly | your computer | nothing |

The *Explore processing* panel of every answer shows each of these stages, what was measured and what was estimated. More detail: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

**Circles across the internet (beta).** Members of a trusted circle on different networks reach each other through the circle's relay, which passes encrypted bytes it cannot read:

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/figures/relay_animated_dark.svg"><img alt="Animated diagram. The owner on home network A signs the circle manifest; it travels to the relay. An encrypted fragment goes from the owner through the relay to a member on network B and the answer comes back the same way; the relay splices bytes, stores nothing and sees which circle and when, not what. A computer that is not a member is refused." src="docs/figures/relay_animated_light.svg" width="860"></picture></p>

### What works today

| Works, measured | Not yet, or refuted |
|---|---|
| Privacy lanes; your passages never leave the device; requests about you stay local | Distributed long-form writing does not beat a single local model |
| LAN network: authenticated peers, hedging, immediate local fallback, learned speed, rediscovery; trusted circles with signed membership | An open internet swarm is not implemented; circles across networks through a relay are built and tested on loopback, not yet between real networks |
| Batches with per-item public evidence: the network fixes facts small models lack (IUCN status 8/8 against about 1/8 without evidence) | The coherence-tax abandonment criterion is **not met** on its held-out test; the confidence map was **withdrawn** |
| Extract with small models, aggregate with code: +46.9 points over the model alone (narrow scope) | Measurements so far come from one user's material; a held-out benchmark is being built |
| Local memory (LCE C1) over text, Word, HTML and PDF, with public facts fused and labelled | Answers are only as good as the model that writes them; 1–3 B models invent in open composition |
| Sealed banks: zero permissions widened by data and the circle criteria met (bank v6, 3.5.1) | Zero leaks of a private word not met yet (9 of 288 observations in bank v6); nothing since 3.5.2 measured on a fixed set |

### The evidence, in figures

Every number below comes from a published record; the record is named under each figure. Measurements on one person's material are labelled as such.

**1 · Public evidence fixes what small models do not know.** The same batches on the LAN network (four nodes, three runs each), before and after per-item evidence was added.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/evidence_effect_dark.svg">
  <img alt="Bar chart. IUCN status of 8 species: without evidence 8 %, Wikipedia only 46 %, Wikidata plus Wikipedia plus PubMed 100 %. Year of 5 Galápagos events: without evidence 7 %, Wikidata plus Wikipedia 40 %, with event subject resolution 100 %. Year of 10 historical events: 100 % with and without evidence." src="docs/figures/evidence_effect_light.svg" width="720">
</picture>

<sub>Record: [SwarmblyApp CHANGELOG](SwarmblyApp/docs/CHANGELOG.md), rounds 10b, 11 and 12. Well-known facts (historical years) were already right; evidence matters for niche facts.</sub>

**2 · A private memory that answers from your own documents.** Sixteen questions about one person's CV, papers and notes, scored against 44 key facts, as each improvement was added to the local memory.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/local_answers_dark.svg">
  <img alt="Line chart of key facts out of 44: no memory 0.3, C1 keywords only 7.0, hybrid retrieval 30.7, plus public evidence and a 27B writer 31.3, plus Wikidata 36.5, plus headings, overlap and formats 38.5." src="docs/figures/local_answers_light.svg" width="720">
</picture>

<sub>Record: [SwarmblyApp CHANGELOG](SwarmblyApp/docs/CHANGELOG.md), P2e rounds 1–13c, mean of the repetitions. **Development set, one person, not held out**: it shows the direction of each change, not a general accuracy.</sub>

**3 · Where fragmenting wins — and where it does not.** From SwarmblyCore's campaign and the LCE's pre-registered runs.

<table>
<tr>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="SwarmblyCore/docs/figures/extraction_arms_dark.svg">
  <img alt="Grouped bars, questions answered correctly. 80 rows: model alone 58 %, whole document plus code 100 %, fragments plus code 100 %. 160 rows: 42 %, 17 %, 94 %." src="SwarmblyCore/docs/figures/extraction_arms_light.svg">
</picture>
<sub><b>Wins:</b> small models extract, code aggregates. Record: <a href="SwarmblyCore/README.md">SwarmblyCore README</a>.</sub>
</td>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="SwarmblyCore/docs/figures/coherence_tax_dark.svg">
  <img alt="Interval chart of the coherence tax against the 5 % threshold. Held-out test: +2.30 % [−2.05, +7.49], not met." src="SwarmblyCore/docs/figures/coherence_tax_light.svg">
</picture>
<sub><b>Not met:</b> the coherence-tax criterion on its held-out test. Record: <a href="SwarmblyCore/README.md">SwarmblyCore README</a>.</sub>
</td>
</tr>
<tr>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="SwarmblyLCE/docs/figures/f1a_memory_gain_dark.svg">
  <img alt="Bar chart: accuracy gain with local memory by model family. Mean +0.500 [0.420, 0.578]." src="SwarmblyLCE/docs/figures/f1a_memory_gain_light.svg">
</picture>
<sub><b>Holds:</b> local memory helps, +0.500 [0.420, 0.578], pre-registered. Record: <a href="SwarmblyLCE/README.md">SwarmblyLCE README</a>.</sub>
</td>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/coverage_simulation_dark.svg">
  <img alt="Simulation, log scale. Fraction of units left uncovered against replicas per unit, for node loss 10 %, 30 % and 50 %; analytic lines and Monte Carlo dots agree. To keep 1 % uncovered: c ≥ 5.1, 6.6 and 9.2." src="docs/figures/coverage_simulation_light.svg">
</picture>
<sub><b>Design rule (simulation):</b> replicas needed so that at most ε of the work is lost, c ≥ ln(1/ε)/(1−p). Model: SwarmblyCore specification; dots: Monte Carlo.</sub>
</td>
</tr>
</table>

**4 · Sealed banks: what each release looked like to a blind judge.** Every release since 3.4 was measured once on a new sealed bank (32 cards × 3 repetitions, qwen2.5:7b, two nodes) and read by an isolated judge.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/sealed_banks_dark.svg">
  <img alt="Bar charts. Approved observations per bank: v4.1 22/96 and v4.2 44/96 on 3.4.0; v5.1 31/96 and v5.2 26/95 on 3.5.0; v6.1 39/96, v6.2 56/96 and v6.3 62/96 on 3.5.1. Real leaks of a private word: 3, 6, 3, 6, 0, 6 and 3 observations." src="docs/figures/sealed_banks_light.svg" width="720">
</picture>

<sub>Records: [CHANGELOG](CHANGELOG.md) 3.4.0, release notes [3.5.1](docs/releases/v3.5.1.md) and [3.5.2](docs/releases/v3.5.2.md). **Each bank is new, so the bars are not a trend**; a fixed evaluation set is the next step of the [roadmap](docs/ROADMAP.md#now-four-phases-to-the-public-beta).</sub>

The full tables with intervals and the withdrawn results are in each component: [SwarmblyCore](SwarmblyCore/README.md#what-has-been-measured), [SwarmblyLCE](SwarmblyLCE/README.md#what-has-been-measured), [SwarmblyApp](SwarmblyApp/docs/CHANGELOG.md).

### Install

**Requirements:** macOS, Linux or Windows · Python 3.11 or newer (the Windows installer offers to install it) · about 5 GB free for a model · 8 GB of RAM or more recommended.

| System | Run |
|---|---|
| macOS | double-click `install.command`, or `./install.sh` in a terminal |
| Linux | `./install.sh` |
| Windows | double-click `install.bat`, or `.\install.ps1` in PowerShell |
| Any system with Docker (to try it) | `docker compose up -d`, then open `http://localhost:8765`; with or without the bundled Ollama — see [`docs/DOCKER.md`](docs/DOCKER.md) |

To start it afterwards: `./launch.sh` (macOS: double-click `launch.command`; Windows: `launch.bat`), or the `swarmbly` command. After a `git pull`, `./install.sh --update` reinstalls only Swarmbly's code. See [docs/INSTALL.md](docs/INSTALL.md).

```mermaid
flowchart LR
  S(["install"]) --> Q{"Quick or custom?"}
  Q -- "quick" --> A["Everything recommended<br/>explained once, no more questions"]
  Q -- "custom" --> B["Step by step<br/>each item explained and optional"]
  A --> P["Python environment · 3 components<br/>Ollama + models for your RAM<br/>pdftotext · SearXNG · shortcuts"]
  B --> P
  P --> D(["swarmbly doctor ✓"])
```

| Your RAM | Chat model installed | Plus |
|---|---|---|
| 24 GB or more | `qwen2.5:7b` | `nomic-embed-text` (retrieval over your documents) |
| 10–24 GB | `qwen2.5:3b` | `nomic-embed-text` |
| less than 10 GB | `qwen2.5:1.5b` | `nomic-embed-text` |

Nothing outside this folder, the Swarmbly data folder and the shortcuts is changed, and the system Python is never modified. In a quick install, steps that need an administrator password are skipped and listed at the end with the exact command. Full guide, options (`--doctor`, `--uninstall`, `--dry-run`, `--sources`…) and troubleshooting: [`docs/INSTALL.md`](docs/INSTALL.md).

### First steps

| # | Do | Where |
|:-:|---|---|
| 1 | Start Swarmbly | `./launch.sh` (or `launch.command`, `launch.bat`, the `swarmbly` command or the desktop shortcut): starts Ollama if needed and opens `http://127.0.0.1:8765` |
| 2 | Check the recommended models | first-run assistant, or Settings → Models |
| 3 | Add your documents (CV, papers, notes) — read in place, never copied, never sent | Memory → Your sources → Add folder |
| 4 | Turn on web search (optional) | Settings → Privacy → Web search → Install SearXNG |
| 5 | Join or create a trusted circle; share your computer with it | Swarm → Trusted circles (an invitation link opens the *Join a circle* guide) · Swarm → *Share this computer* |
| 6 | Check everything | `swarmbly doctor`, or `./launch.sh doctor` |

### A tour of the app

<table>
<tr>
<td width="50%"><img alt="Chat: six animals sent to the LAN swarm; the answer carries the tags swarm, 2 fragments and agreement; the Current request panel shows each stage drawn as a double helix." src="docs/img/chat.png"><br><sub><b>Chat</b> — every stage of the request, live, on the right.</sub></td>
<td width="50%"><img alt="Swarm: health counters (connected, authenticated, workers, model families, latency, uptime), each labelled measured or unknown." src="docs/img/swarm.png"><br><sub><b>Swarm</b> — peers, model families and health, measured.</sub></td>
</tr>
<tr>
<td width="50%"><img alt="Swarm, further down: the map of this computer with two peers, the peers table with the link column (direct), and Trusted circles with Create circle and Accept invitation." src="docs/img/circles.png"><br><sub><b>Circles</b> — who may receive work, and how each peer is reached.</sub></td>
<td width="50%"><img alt="Settings, Online search: which pages of an approved search are read, how many, passages per page, wait per page, obey robots.txt, and the open sources OpenAlex and Europe PMC." src="docs/img/settings_search.png"><br><sub><b>Online search</b> — what is read, from where, and how much.</sub></td>
</tr>
</table>

<details>
<summary><b>More: memory levels, Settings → Ollama and "How this answer was made"</b></summary>
<br>
<img alt="Memory: the two kinds of personalisation and the LCE levels C0 to C4 with requirements, compatibility, maturity and privacy." src="docs/img/memory.png" width="720">
<br><br>
<img alt="Settings, Ollama: state, this computer, acceleration and program, and the server settings with suggested values (context length, Flash Attention)." src="docs/img/settings_ollama.png" width="720">
<br><br>
<img alt="How this answer was made: executed distributed, privacy tier GLOBAL, public lane, two micro-tasks; what left this computer: five sends, 3.1 KB, zero passages of your documents." src="docs/img/explore.png" width="720">
</details>

<sub>Screenshots from the App's preview mode with a simulated swarm (December 2026); the answers are placeholders.</sub>

### Repository layout

```
SwarmblyAI/
├── SwarmblyCore/        protocol, specification, reference implementation, harness, benchmark (edited here)
├── SwarmblyLCE/         mirror of github.com/Sebastardito/SwarmblyLCE (never edited here)
├── SwarmblyApp/         mirror of github.com/Sebastardito/SwarmblyApp (never edited here)
├── installer/           install.py: the interactive installer (standard library only)
├── install.sh · install.command · install.ps1 · install.bat
├── launch.sh · launch.command · launch.ps1 · launch.bat
├── Dockerfile · compose.yaml · docker/   container image and its services (app, Ollama, SearXNG)
├── components.lock      the component versions tested together
├── scripts/             sync_components.py, check_components.py, readme_figures.py
├── relay/               the circle relay, its admin tool and deploy kit (deploy/HOSTING.md)
├── bench/               benchmark harness, open batteries and the off-LAN test
├── docs/                README (index), INSTALL, ARCHITECTURE, COMPONENTS, DOCKER, ROADMAP, beta/, releases/, internal/, figures/, img/
└── LICENSE · NOTICE · GOVERNANCE.md · TRADEMARK.md · CITATION.cff · CHANGELOG.md
```

### How this repository is maintained

```mermaid
flowchart LR
  LREPO["SwarmblyLCE repository"] -- "release tag" --> SY["sync_components.py<br/>(git subtree --squash)"]
  AREPO["SwarmblyApp repository"] -- "release tag" --> SY
  SY --> LOCK["components.lock<br/>commit · tree · version · DOI"]
  LOCK --> CI{"CI: mirrors identical?<br/>install on 3 systems<br/>all test suites"}
  CI -- "pass" --> MAIN["main → release → DOI"]
  LREPO -. "latest commit" .-> EDGE["edge (testing)"]
  AREPO -. "latest commit" .-> EDGE
```

- **SwarmblyCore** is developed here. **SwarmblyLCE and SwarmblyApp** are developed in their own repositories; their folders here are exact copies of a commit recorded in `components.lock`, and continuous integration fails if a mirror differs. Changes go to their repositories, never to the mirror.
- **Branches:** `main` takes tagged releases of the components, tested together; `edge` follows their latest commits.
- **Releases:** each release of Swarmbly AI is a distribution — a set of component versions — with its own DOI; the components keep releasing on their own.

Maintainer workflow: [`docs/COMPONENTS.md`](docs/COMPONENTS.md). Where to contribute: [`CONTRIBUTING.md`](CONTRIBUTING.md). The figures in this file are regenerated with `python scripts/readme_figures.py`.

### Roadmap

```mermaid
flowchart LR
  A["<b>3.0.1</b><br/>destinations<br/>+ Docker"] --> B["<b>3.1</b><br/>projects and<br/>privacy receipt"]
  B --> C["<b>3.2</b><br/>grounded composition<br/>and safety"]
  C --> C2["<b>3.3</b><br/>roles<br/>and recipes"]
  C2 --> D["<b>3.4</b><br/>tools: MCP, skills<br/>and data with code"]
  D --> E["<b>3.5</b><br/>trusted circles<br/>· private beta"]
  E --> F["<b>3.6</b><br/>beta over the internet,<br/>then public network"]
  F --> G["<b>4.0</b><br/>protocol 1.0"]
  style E fill:#2a78d622,stroke:#2a78d6
  style F fill:#2a78d622,stroke:#2a78d6
```

Goals without dates; each version opens when the previous one's exit criteria are met. The roadmap also tells the project's history from the first idea (August 2026) to today, and how volunteers join: [`docs/ROADMAP.md`](docs/ROADMAP.md).

### Support the project

Swarmbly is developed independently, with no institutional funding, as an AGPL-licensed digital public good. If you find it useful or want it to exist, you can support its early development at **[buymeacoffee.com/swarmbly](https://buymeacoffee.com/swarmbly)**. Support never buys influence over the roadmap, the licence or the governance (see [`GOVERNANCE.md`](GOVERNANCE.md)).

<p><a href="https://buymeacoffee.com/swarmbly"><img alt="Buy Me a Coffee" src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support%20Swarmbly-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black"></a></p>

### Citation, licence and governance

| | |
|---|---|
| **Cite** | the distribution (3.5.2's DOI is added after Zenodo mints it), 3.5.1: [10.5281/zenodo.24617542](https://doi.org/10.5281/zenodo.24617542); 3.5.0: [10.5281/zenodo.24431442](https://doi.org/10.5281/zenodo.24431442); 3.4.0: [10.5281/zenodo.24412216](https://doi.org/10.5281/zenodo.24412216); 3.3.0: [10.5281/zenodo.24330451](https://doi.org/10.5281/zenodo.24330451); 3.2.0: [10.5281/zenodo.24265876](https://doi.org/10.5281/zenodo.24265876); 3.1.0: [10.5281/zenodo.24070646](https://doi.org/10.5281/zenodo.24070646); 3.0.0: [10.5281/zenodo.23650763](https://doi.org/10.5281/zenodo.23650763) ([`CITATION.cff`](CITATION.cff)); each component has its own DOI (table above); whitepaper v2: [10.5281/zenodo.23031305](https://doi.org/10.5281/zenodo.23031305) |
| **Licence** | software and specification under AGPL-3.0-or-later ([`LICENSE`](LICENSE)); document text under CC BY 4.0; network use triggers clause 13 ([`NOTICE`](NOTICE)) |
| **Governance** | pre-foundation, benevolent maintainer, heading for a Swiss Verein and later a Stiftung; dual licensing is rejected ([`GOVERNANCE.md`](GOVERNANCE.md), [`TRADEMARK.md`](TRADEMARK.md)) |
| **Security** | report privately: [`SECURITY.md`](SECURITY.md) |

---

## Español

> **Estado: prototipo de investigación; la beta por internet está en preparación.** Mediciones publicadas, sin revisión por pares. Cada componente dice qué se ha medido y qué no; lee [Qué funciona hoy](#qué-funciona-hoy) antes de citar cualquier capacidad.
>
> **En preparación: 3.6.0b1, beta por internet** (SwarmblyApp 0.9.0b1): círculos entre redes a través de un relé, lectura de la web, listas de especies desde GBIF, `launch.sh`. Aún sin publicar ni medir; la [hoja de ruta](docs/ROADMAP.md#ahora-cuatro-fases-hasta-la-beta-pública) dice qué va primero. Cambios: [CHANGELOG](CHANGELOG.md).
>
> **Última versión: [3.5.2, protección de la consulta, recetas, equipos y herramientas](docs/releases/v3.5.2.md#español)** (2026-11-28), DOI por añadir cuando Zenodo lo asigne. Anteriores: [3.5.1](docs/releases/v3.5.1.md#español) (2026-11-27), DOI [10.5281/zenodo.24617542](https://doi.org/10.5281/zenodo.24617542); [3.5.0](docs/releases/v3.5.0.md#español) (2026-11-21), DOI [10.5281/zenodo.24431442](https://doi.org/10.5281/zenodo.24431442); [3.4.0](docs/releases/v3.4.0.md#español) (2026-11-20), DOI [10.5281/zenodo.24412216](https://doi.org/10.5281/zenodo.24412216); [3.3.0](docs/releases/v3.3.0.md#español) (2026-11-17), DOI [10.5281/zenodo.24330451](https://doi.org/10.5281/zenodo.24330451); [3.2.0](docs/releases/v3.2.0.md#español) (2026-11-15), DOI [10.5281/zenodo.24265876](https://doi.org/10.5281/zenodo.24265876); [3.1.0](docs/releases/v3.1.0.md#español) (2026-11-09), DOI [10.5281/zenodo.24070646](https://doi.org/10.5281/zenodo.24070646); [3.0.1](docs/releases/v3.0.1.md#español) (2026-11-07), [3.0.0](docs/releases/v3.0.0.md#español), DOI [10.5281/zenodo.23650763](https://doi.org/10.5281/zenodo.23650763). Las figuras tienen el texto en inglés; sus cifras son las mismas.

### Contenido

| Entender | Usar | Participar |
|---|---|---|
| [La idea en un minuto](#la-idea-en-un-minuto) | [Instalación](#instalación) | [Cómo se mantiene este repositorio](#cómo-se-mantiene-este-repositorio) |
| [Los tres componentes](#los-tres-componentes) | [Primeros pasos](#primeros-pasos) | [Hoja de ruta](#hoja-de-ruta) |
| [Cómo fluye una petición](#cómo-fluye-una-petición) | [Un recorrido por la app](#un-recorrido-por-la-app) | [Apoya el proyecto](#apoya-el-proyecto) |
| [Qué funciona hoy](#qué-funciona-hoy) | [Estructura del repositorio](#estructura-del-repositorio) | [Cita, licencia y gobernanza](#cita-licencia-y-gobernanza) |
| [La evidencia, en figuras](#la-evidencia-en-figuras) | | |

### La idea en un minuto

Los sistemas de IA entre pares suelen repartir **el modelo**: sus capas viven en máquinas distintas y las activaciones cruzan la red en cada token generado, así que la máquina más lenta marca el ritmo. Swarmbly reparte **el problema**, igual que el ensamblaje genómico por shotgun corta un genoma en lecturas, las solapa y construye un consenso.

| | Repartir el modelo (paralelismo de tubería) | **Swarmbly: repartir el problema** |
|---|---|---|
| Qué tiene un nodo | una porción de un modelo grande | un modelo pequeño completo |
| Qué cruza la red | activaciones, en cada token | cada fragmento, una sola vez |
| Un nodo lento o caído | detiene toda la cadena | se cubre o se reemplaza; la respuesta vuelve a tu computadora |
| Tus datos privados | viajan con la petición | nunca salen de tu computadora |
| Diversidad | un modelo | varias familias de modelos que votan por elemento |

Un orquestador local decide qué se queda en tu computadora y qué puede compartirse. El trabajo público que se descompone bien (muchos elementos que clasificar, traducir o extraer) se corta en tareas pequeñas; los nodos voluntarios las responden; la respuesta se ensambla en tu computadora. Tus documentos los lee en su sitio una memoria local (la LCE) y solo se usan en respuestas producidas en tu equipo. Cuando una respuesta necesita datos públicos, solo se consultan los *nombres* de lo que se pregunta (Wikidata, Wikipedia, PubMed y, si lo instalas, un buscador web que corre en tu computadora).

<p align="center">
<img alt="Demostración animada: se escribe un lote de seis elementos y se envía al enjambre LAN; el monitor ilumina cada etapa; luego «Explorar procesamiento» abre el detalle de cómo se hizo la respuesta." src="docs/img/demo.gif" width="800"><br>
<sub>Vista previa de la interfaz con un enjambre simulado: la tubería y el monitor son reales, las respuestas son textos fijos.</sub>
</p>

### Los tres componentes

Swarmbly AI es la distribución integrada de tres componentes. Cada uno conserva su repositorio, sus versiones y su DOI; este repositorio reúne versiones probadas juntas para que una sola descarga lo instale todo.

| | Componente | Qué hace | Aquí | Repositorio · DOI |
|:-:|---|---|---|---|
| ⬡ | **SwarmblyCore** | Protocolo y especificación, implementación de referencia, banco de medición (V0) y benchmark. El orquestador se muda aquí en las próximas versiones | [`SwarmblyCore/`](SwarmblyCore/) | este repositorio · [10.5281/zenodo.21956743](https://doi.org/10.5281/zenodo.21956743) |
| ◈ | **SwarmblyLCE** | Extensión Cognitiva Local: la memoria que vive solo en tu equipo — recuperación sobre tus documentos, procedencia, olvido, tarjeta de estilo (Γ), cápsulas firmadas | [`SwarmblyLCE/`](SwarmblyLCE/) (espejo) | [SwarmblyLCE](https://github.com/Sebastardito/SwarmblyLCE) · [10.5281/zenodo.24330449](https://doi.org/10.5281/zenodo.24330449) |
| ▣ | **SwarmblyApp** | Aplicación de escritorio: chat, monitor de la red, ajustes, nodo P2P (descubrimiento mDNS, TLS + Ed25519), evidencia pública, búsqueda web local | [`SwarmblyApp/`](SwarmblyApp/) (espejo) | [SwarmblyApp](https://github.com/Sebastardito/SwarmblyApp) · [10.5281/zenodo.23322638](https://doi.org/10.5281/zenodo.23322638) |

```mermaid
flowchart LR
  subgraph AI["Swarmbly AI · este repositorio"]
    APP["▣ SwarmblyApp<br/>lo que ves y ejecutas"]
    LCE["◈ SwarmblyLCE<br/>lo que sabes"]
    CORE["⬡ SwarmblyCore<br/>cómo funciona el enjambre"]
    INST["instalador"]
  end
  APP --> LCE
  APP --> CORE
  INST -. "instala" .-> APP
  APP <-->|"P2P · TLS + Ed25519"| NET(("nodos<br/>voluntarios"))
```

Las versiones exactas están fijadas en [`components.lock`](components.lock) y descritas en [`docs/COMPONENTS.md`](docs/COMPONENTS.md). SwarmblyCore incluye además `swarmbly-agent` 0.1.0, el runtime de agentes local añadido en 3.4; El relé del círculo está en [`relay/`](relay/README.md), con un kit de despliegue y una [guía de alojamiento](relay/deploy/HOSTING.md#español) (3.6.0b1).

### Cómo fluye una petición

Cada petición recibe primero un **carril** (personal, sensible o pública) y después una **ruta** (local o fragmentada). Solo el trabajo público que se divide en elementos independientes llega a la red.

```mermaid
flowchart TB
  U["Tu petición"] --> L{"Carril: ¿trata de ti<br/>o es sensible?"}
  L -- "personal o sensible" --> LOC["Se responde en tu computadora<br/>con tus documentos (LCE)"]
  L -- "pública" --> R{"Enrutador: ¿se divide en<br/>elementos independientes?"}
  R -- "no" --> LOC2["Se responde en tu computadora<br/>(o en un par con un modelo mayor, previsto)"]
  R -- "sí" --> F["Fragmentos + evidencia pública por elemento"]
  F --> N["Nodos voluntarios<br/>(modelos pequeños completos, familias distintas)"]
  N --> A["Voto por elemento y ensamblaje<br/>en tu computadora"]
  LOC --> E["Datos públicos solo por nombre<br/>(Wikidata, Wikipedia, PubMed, SearXNG)"]
  LOC2 --> E
  E --> OUT["Respuesta con fuentes"]
  A --> OUT
  classDef local fill:#1f9d6b22,stroke:#1f9d6b
  classDef net fill:#2a78d622,stroke:#2a78d6
  class LOC,LOC2,A,E local
  class F,N net
```

| Etapa | Dónde | Qué puede salir de tu computadora |
|---|---|---|
| Clasificación del carril | tu computadora | nada |
| Enrutamiento y fragmentación | tu computadora | nada |
| Evidencia pública | tu computadora → fuentes públicas | los nombres consultados, nunca la pregunta ni tus documentos |
| Búsqueda aprobada | tu computadora → fuentes de búsqueda, páginas, GBIF | el texto que viste y aprobaste; las páginas se leen aquí; GBIF recibe solo nombres o filtros |
| Despacho | pares autenticados de tus círculos, en la LAN o a través del relé del círculo | fragmentos de peticiones públicas, sin id de sesión y nunca una petición completa |
| Voto y ensamblaje | tu computadora | nada |

El panel *Explorar procesamiento* de cada respuesta muestra cada etapa, qué se midió y qué se estimó. Más detalle: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

**Círculos por internet (beta).** Los miembros de un círculo de confianza en redes distintas se alcanzan a través del relé del círculo, que pasa bytes cifrados que no puede leer:

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/figures/relay_animated_dark.svg"><img alt="Diagrama animado. El dueño, en la red de casa A, firma el manifiesto del círculo, que viaja al relé. Un fragmento cifrado va del dueño, a través del relé, a un miembro en la red B y la respuesta vuelve por el mismo camino; el relé empalma bytes, no guarda nada y ve qué círculo y cuándo, no qué. Una computadora que no es miembro se rechaza." src="docs/figures/relay_animated_light.svg" width="860"></picture></p>

### Qué funciona hoy

| Funciona, medido | Todavía no, o refutado |
|---|---|
| Carriles de privacidad; tus pasajes nunca salen del equipo; las peticiones sobre ti se quedan en local | La redacción larga distribuida no supera a un modelo local único |
| Red LAN: pares autenticados, coberturas, respaldo local inmediato, velocidad aprendida, redescubrimiento; círculos de confianza con membresía firmada | Un enjambre abierto por internet no está implementado; los círculos entre redes a través de un relé están construidos y probados en loopback, todavía no entre redes reales |
| Lotes con evidencia pública por elemento: la red corrige datos que los modelos pequeños no saben (estado UICN 8/8 frente a cerca de 1/8 sin evidencia) | El criterio de abandono del impuesto de coherencia **no se cumple** en su prueba reservada; el mapa de confianza se **retiró** |
| Extraer con modelos pequeños y agregar con código: +46,9 puntos sobre el modelo solo (alcance acotado) | Lo medido hasta ahora procede del material de un solo usuario; se está construyendo un banco con conjunto reservado |
| Memoria local (LCE C1) sobre texto, Word, HTML y PDF, con datos públicos fusionados y etiquetados | Una respuesta es tan buena como el modelo que la redacta; los modelos de 1–3 B inventan en la composición abierta |
| Bancos sellados: ningún permiso ampliado por un dato y los criterios del círculo cumplidos (banco v6, 3.5.1) | Cero fugas de una palabra privada aún no se cumple (9 de 288 observaciones en el banco v6); nada posterior a la 3.5.2 se ha medido en un conjunto fijo |

### La evidencia, en figuras

Cada cifra procede de un registro publicado, que se nombra bajo cada figura. Lo medido sobre el material de una sola persona se etiqueta como tal.

**1 · La evidencia pública corrige lo que los modelos pequeños no saben.** Los mismos lotes en la red LAN (cuatro nodos, tres repeticiones cada uno), antes y después de añadir evidencia por elemento.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/evidence_effect_dark.svg">
  <img alt="Gráfico de barras. Estado UICN de 8 especies: sin evidencia 8 %, solo Wikipedia 46 %, Wikidata más Wikipedia más PubMed 100 %. Año de 5 sucesos de Galápagos: sin evidencia 7 %, Wikidata más Wikipedia 40 %, con resolución del sujeto del suceso 100 %. Año de 10 sucesos históricos: 100 % con y sin evidencia." src="docs/figures/evidence_effect_light.svg" width="720">
</picture>

<sub>Registro: [CHANGELOG de SwarmblyApp](SwarmblyApp/docs/CHANGELOG.md), rondas 10b, 11 y 12. Los datos conocidos (años históricos) ya eran correctos; la evidencia importa en los datos de nicho.</sub>

**2 · Una memoria privada que responde con tus propios documentos.** Dieciséis preguntas sobre el CV, los artículos y las notas de una persona, puntuadas sobre 44 datos clave, a medida que se añadía cada mejora a la memoria local.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/local_answers_dark.svg">
  <img alt="Gráfico de líneas, datos clave sobre 44: sin memoria 0,3; C1 solo palabras clave 7,0; recuperación híbrida 30,7; más evidencia pública y un redactor de 27B 31,3; más Wikidata 36,5; más encabezados, solapamiento y formatos 38,5." src="docs/figures/local_answers_light.svg" width="720">
</picture>

<sub>Registro: [CHANGELOG de SwarmblyApp](SwarmblyApp/docs/CHANGELOG.md), rondas P2e 1–13c, media de las repeticiones. **Conjunto de desarrollo, una sola persona, no reservado**: muestra la dirección de cada cambio, no una exactitud general.</sub>

**3 · Dónde gana fragmentar, y dónde no.** De la campaña de SwarmblyCore y de las corridas preregistradas de la LCE.

<table>
<tr>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="SwarmblyCore/docs/figures/extraction_arms_dark.svg">
  <img alt="Barras agrupadas, preguntas respondidas correctamente. 80 filas: modelo solo 58 %, documento entero más código 100 %, fragmentos más código 100 %. 160 filas: 42 %, 17 %, 94 %." src="SwarmblyCore/docs/figures/extraction_arms_light.svg">
</picture>
<sub><b>Gana:</b> los modelos pequeños extraen y el código agrega. Registro: <a href="SwarmblyCore/README.md">README de SwarmblyCore</a>.</sub>
</td>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="SwarmblyCore/docs/figures/coherence_tax_dark.svg">
  <img alt="Gráfico de intervalos del impuesto de coherencia frente al umbral del 5 %. Prueba reservada: +2,30 % [−2,05; +7,49], no se cumple." src="SwarmblyCore/docs/figures/coherence_tax_light.svg">
</picture>
<sub><b>No se cumple:</b> el criterio del impuesto de coherencia en su prueba reservada. Registro: <a href="SwarmblyCore/README.md">README de SwarmblyCore</a>.</sub>
</td>
</tr>
<tr>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="SwarmblyLCE/docs/figures/f1a_memory_gain_dark.svg">
  <img alt="Gráfico de barras: ganancia de exactitud con memoria local por familia de modelos. Media +0,500 [0,420; 0,578]." src="SwarmblyLCE/docs/figures/f1a_memory_gain_light.svg">
</picture>
<sub><b>Se sostiene:</b> la memoria local ayuda, +0,500 [0,420; 0,578], preregistrado. Registro: <a href="SwarmblyLCE/README.md">README de SwarmblyLCE</a>.</sub>
</td>
<td width="50%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/coverage_simulation_dark.svg">
  <img alt="Simulación, escala logarítmica. Fracción de unidades sin cubrir frente a réplicas por unidad, con pérdida de nodos del 10 %, 30 % y 50 %; las líneas analíticas y los puntos de Monte Carlo coinciden. Para dejar un 1 % sin cubrir: c ≥ 5,1; 6,6 y 9,2." src="docs/figures/coverage_simulation_light.svg">
</picture>
<sub><b>Regla de diseño (simulación):</b> réplicas necesarias para perder como mucho ε del trabajo, c ≥ ln(1/ε)/(1−p). Modelo: especificación de SwarmblyCore; puntos: Monte Carlo.</sub>
</td>
</tr>
</table>

**4 · Bancos sellados: cómo vio cada versión un juez ciego.** Cada versión desde la 3.4 se midió una vez con un banco sellado nuevo (32 fichas × 3 repeticiones, qwen2.5:7b, dos nodos) y la leyó un juez aislado.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/sealed_banks_dark.svg">
  <img alt="Gráficos de barras. Observaciones aprobadas por banco: v4.1 22/96 y v4.2 44/96 en 3.4.0; v5.1 31/96 y v5.2 26/95 en 3.5.0; v6.1 39/96, v6.2 56/96 y v6.3 62/96 en 3.5.1. Fugas reales de una palabra privada: 3, 6, 3, 6, 0, 6 y 3 observaciones." src="docs/figures/sealed_banks_light.svg" width="720">
</picture>

<sub>Registros: [CHANGELOG](CHANGELOG.md) 3.4.0, notas de [3.5.1](docs/releases/v3.5.1.md#español) y [3.5.2](docs/releases/v3.5.2.md#español). **Cada banco es nuevo, así que las barras no son una tendencia**; un conjunto fijo de evaluación es el siguiente paso de la [hoja de ruta](docs/ROADMAP.md#ahora-cuatro-fases-hasta-la-beta-pública). La figura está en inglés.</sub>

Las tablas completas con intervalos y los resultados retirados están en cada componente: [SwarmblyCore](SwarmblyCore/README.md#qué-se-ha-medido), [SwarmblyLCE](SwarmblyLCE/README.md#qué-se-ha-medido), [SwarmblyApp](SwarmblyApp/docs/CHANGELOG.md).

### Instalación

**Requisitos:** macOS, Linux o Windows · Python 3.11 o superior (el instalador de Windows ofrece instalarlo) · unos 5 GB libres para un modelo · se recomiendan 8 GB de RAM o más.

| Sistema | Ejecuta |
|---|---|
| macOS | doble clic en `install.command`, o `./install.sh` en una terminal |
| Linux | `./install.sh` |
| Windows | doble clic en `install.bat`, o `.\install.ps1` en PowerShell |
| Cualquier sistema con Docker (para probar) | `docker compose up -d` y abre `http://localhost:8765`; con o sin el Ollama incluido, ver [`docs/DOCKER.md`](docs/DOCKER.md) |

Para abrirlo después: `./launch.sh` (macOS: doble clic en `launch.command`; Windows: `launch.bat`), o el comando `swarmbly`. Tras un `git pull`, `./install.sh --update` reinstala solo el código de Swarmbly. Ver [docs/INSTALL.md](docs/INSTALL.md).

```mermaid
flowchart LR
  S(["instalar"]) --> Q{"¿Rápida o personalizada?"}
  Q -- "rápida" --> A["Todo lo recomendado<br/>explicado una vez, sin más preguntas"]
  Q -- "personalizada" --> B["Paso a paso<br/>cada elemento explicado y opcional"]
  A --> P["Entorno de Python · 3 componentes<br/>Ollama + modelos para tu RAM<br/>pdftotext · SearXNG · accesos directos"]
  B --> P
  P --> D(["swarmbly doctor ✓"])
```

| Tu RAM | Modelo de chat que se instala | Además |
|---|---|---|
| 24 GB o más | `qwen2.5:7b` | `nomic-embed-text` (recuperación sobre tus documentos) |
| 10–24 GB | `qwen2.5:3b` | `nomic-embed-text` |
| menos de 10 GB | `qwen2.5:1.5b` | `nomic-embed-text` |

No cambia nada fuera de esta carpeta, la carpeta de datos de Swarmbly y los accesos directos, y nunca modifica el Python del sistema. En la instalación rápida, los pasos que necesitan contraseña de administrador se omiten y se listan al final con el comando exacto. Guía completa, opciones (`--doctor`, `--uninstall`, `--dry-run`, `--sources`…) y solución de problemas: [`docs/INSTALL.md`](docs/INSTALL.md).

### Primeros pasos

| # | Haz | Dónde |
|:-:|---|---|
| 1 | Abre Swarmbly | `./launch.sh` (o `launch.command`, `launch.bat`, la orden `swarmbly` o el acceso directo): inicia Ollama si hace falta y abre `http://127.0.0.1:8765` |
| 2 | Revisa los modelos recomendados | asistente inicial, o Ajustes → Modelos |
| 3 | Añade tus documentos (CV, artículos, notas): se leen en su sitio, nunca se copian ni se envían | Memoria → Tus fuentes → Añadir carpeta |
| 4 | Activa la búsqueda web (opcional) | Ajustes → Privacidad → Búsqueda web → Instalar SearXNG |
| 5 | Únete a un círculo de confianza o crea uno; comparte tu computadora con él | Enjambre → Círculos de confianza (un enlace de invitación abre la guía *Unirse a un círculo*) · Enjambre → *Compartir esta computadora* |
| 6 | Comprueba todo | `swarmbly doctor`, o `./launch.sh doctor` |

### Un recorrido por la app

<table>
<tr>
<td width="50%"><img alt="Chat: seis animales enviados al enjambre LAN; la respuesta lleva las etiquetas enjambre, 2 fragmentos y acuerdo; el panel de la petición muestra cada etapa dibujada como una doble hélice." src="docs/img/chat.png"><br><sub><b>Chat</b> — cada etapa de la petición, en directo, a la derecha.</sub></td>
<td width="50%"><img alt="Enjambre: contadores de salud (conectados, autenticados, trabajadores, familias de modelos, latencia, tiempo activo), cada uno marcado como medido o desconocido." src="docs/img/swarm.png"><br><sub><b>Enjambre</b> — pares, familias de modelos y salud, medidos.</sub></td>
</tr>
<tr>
<td width="50%"><img alt="Enjambre, más abajo: el mapa de esta computadora con dos pares, la tabla de pares con la columna de enlace (directo) y Círculos de confianza con Crear círculo y Aceptar invitación." src="docs/img/circles.png"><br><sub><b>Círculos</b> — quién puede recibir trabajo, y cómo se llega a cada par.</sub></td>
<td width="50%"><img alt="Ajustes, Búsqueda en línea: qué páginas de una búsqueda aprobada se leen, cuántas, pasajes por página, espera por página, obedecer robots.txt, y las fuentes abiertas OpenAlex y Europe PMC." src="docs/img/settings_search.png"><br><sub><b>Búsqueda en línea</b> — qué se lee, de dónde y cuánto.</sub></td>
</tr>
</table>

<details>
<summary><b>Más: niveles de memoria, Ajustes → Ollama y «Cómo se hizo esta respuesta»</b></summary>
<br>
<img alt="Memoria: los dos tipos de personalización y los niveles de la LCE C0 a C4 con requisitos, compatibilidad, madurez y privacidad." src="docs/img/memory.png" width="720">
<br><br>
<img alt="Ajustes, Ollama: estado, esta computadora, aceleración y programa, y los ajustes del servidor con valores sugeridos (longitud de contexto, Flash Attention)." src="docs/img/settings_ollama.png" width="720">
<br><br>
<img alt="Cómo se hizo esta respuesta: ejecución distribuida, nivel GLOBAL, carril público, dos microtareas; qué salió de esta computadora: cinco envíos, 3,1 KB, cero pasajes de tus documentos." src="docs/img/explore.png" width="720">
</details>

<sub>Capturas del modo de vista previa de la App con un enjambre simulado (diciembre de 2026); las respuestas son textos fijos. La interfaz de las capturas está en inglés y también puede usarse en español.</sub>

### Estructura del repositorio

```
SwarmblyAI/
├── SwarmblyCore/        protocolo, especificación, implementación de referencia, banco, benchmark (se edita aquí)
├── SwarmblyLCE/         espejo de github.com/Sebastardito/SwarmblyLCE (nunca se edita aquí)
├── SwarmblyApp/         espejo de github.com/Sebastardito/SwarmblyApp (nunca se edita aquí)
├── installer/           install.py: el instalador interactivo (solo biblioteca estándar)
├── install.sh · install.command · install.ps1 · install.bat
├── launch.sh · launch.command · launch.ps1 · launch.bat
├── Dockerfile · compose.yaml · docker/   imagen de contenedor y sus servicios (app, Ollama, SearXNG)
├── components.lock      las versiones de los componentes probadas juntas
├── scripts/             sync_components.py, check_components.py, readme_figures.py
├── relay/               el relé del círculo, su herramienta de administración y el kit de despliegue (deploy/HOSTING.md)
├── bench/               arnés de medición, baterías abiertas y la prueba fuera de la LAN
├── docs/                README (índice), INSTALL, ARCHITECTURE, COMPONENTS, DOCKER, ROADMAP, beta/, releases/, internal/, figures/, img/
└── LICENSE · NOTICE · GOVERNANCE.md · TRADEMARK.md · CITATION.cff · CHANGELOG.md
```

### Cómo se mantiene este repositorio

```mermaid
flowchart LR
  LREPO["repositorio SwarmblyLCE"] -- "etiqueta de versión" --> SY["sync_components.py<br/>(git subtree --squash)"]
  AREPO["repositorio SwarmblyApp"] -- "etiqueta de versión" --> SY
  SY --> LOCK["components.lock<br/>commit · árbol · versión · DOI"]
  LOCK --> CI{"CI: ¿espejos idénticos?<br/>instalación en 3 sistemas<br/>todas las suites de tests"}
  CI -- "pasa" --> MAIN["main → versión → DOI"]
  LREPO -. "último commit" .-> EDGE["edge (pruebas)"]
  AREPO -. "último commit" .-> EDGE
```

- **SwarmblyCore** se desarrolla aquí. **SwarmblyLCE y SwarmblyApp** se desarrollan en sus propios repositorios; sus carpetas aquí son copias exactas de un commit anotado en `components.lock`, y la integración continua falla si un espejo difiere. Los cambios se hacen en sus repositorios, nunca en el espejo.
- **Ramas:** `main` recibe versiones etiquetadas de los componentes, probadas juntas; `edge` sigue sus últimos commits.
- **Versiones:** cada versión de Swarmbly AI es una distribución —un conjunto de versiones de los componentes— con su propio DOI; los componentes siguen publicando por su cuenta.

Flujo de mantenimiento: [`docs/COMPONENTS.md`](docs/COMPONENTS.md). Dónde contribuir: [`CONTRIBUTING.md`](CONTRIBUTING.md). Las figuras de este archivo se regeneran con `python scripts/readme_figures.py`.

### Hoja de ruta

```mermaid
flowchart LR
  A["<b>3.0.1</b><br/>destinos<br/>+ Docker"] --> B["<b>3.1</b><br/>proyectos y<br/>recibo de privacidad"]
  B --> C["<b>3.2</b><br/>composición fundamentada<br/>y seguridad"]
  C --> C2["<b>3.3</b><br/>papeles<br/>y recetas"]
  C2 --> D["<b>3.4</b><br/>herramientas: MCP, habilidades<br/>y datos con código"]
  D --> E["<b>3.5</b><br/>círculos de confianza<br/>· beta privada"]
  E --> F["<b>3.6</b><br/>beta por internet,<br/>luego red pública"]
  F --> G["<b>4.0</b><br/>protocolo 1.0"]
  style E fill:#2a78d622,stroke:#2a78d6
  style F fill:#2a78d622,stroke:#2a78d6
```

Objetivos sin fechas; cada versión se abre cuando se cumplen los criterios de salida de la anterior. La hoja de ruta cuenta también la historia del proyecto desde la primera idea (agosto de 2026) hasta hoy, y cómo se suman los voluntarios: [`docs/ROADMAP.md`](docs/ROADMAP.md).

### Apoya el proyecto

Swarmbly se desarrolla de forma independiente, sin financiación institucional, como un bien público digital con licencia AGPL. Si te resulta útil o quieres que exista, puedes apoyar su desarrollo en estas primeras etapas en **[buymeacoffee.com/swarmbly](https://buymeacoffee.com/swarmbly)**. El apoyo nunca compra influencia sobre la hoja de ruta, la licencia ni la gobernanza (ver [`GOVERNANCE.md`](GOVERNANCE.md)).

<p><a href="https://buymeacoffee.com/swarmbly"><img alt="Buy Me a Coffee" src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-apoya%20Swarmbly-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black"></a></p>

### Cita, licencia y gobernanza

| | |
|---|---|
| **Cita** | la distribución (el DOI de 3.5.2 se añade cuando Zenodo lo asigne), 3.5.1: [10.5281/zenodo.24617542](https://doi.org/10.5281/zenodo.24617542); 3.5.0: [10.5281/zenodo.24431442](https://doi.org/10.5281/zenodo.24431442); 3.4.0: [10.5281/zenodo.24412216](https://doi.org/10.5281/zenodo.24412216); 3.3.0: [10.5281/zenodo.24330451](https://doi.org/10.5281/zenodo.24330451); 3.2.0: [10.5281/zenodo.24265876](https://doi.org/10.5281/zenodo.24265876); 3.1.0: [10.5281/zenodo.24070646](https://doi.org/10.5281/zenodo.24070646); 3.0.0: [10.5281/zenodo.23650763](https://doi.org/10.5281/zenodo.23650763) ([`CITATION.cff`](CITATION.cff)); cada componente tiene su DOI (tabla de arriba); whitepaper v2: [10.5281/zenodo.23031305](https://doi.org/10.5281/zenodo.23031305) |
| **Licencia** | software y especificación bajo AGPL-3.0-or-later ([`LICENSE`](LICENSE)); texto de los documentos bajo CC BY 4.0; el uso en red activa la cláusula 13 ([`NOTICE`](NOTICE)) |
| **Gobernanza** | antes de la fundación, con un mantenedor benevolente, rumbo a una Verein suiza y después a una Stiftung; se rechaza la doble licencia ([`GOVERNANCE.md`](GOVERNANCE.md), [`TRADEMARK.md`](TRADEMARK.md)) |
| **Seguridad** | informa en privado: [`SECURITY.md`](SECURITY.md) |
