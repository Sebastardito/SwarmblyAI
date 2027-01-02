# User guide · Guía de uso

How to use Swarmbly App once it is running. Installing it is in [INSTALL.md](INSTALL.md), or, for the whole distribution, in the [Swarmbly AI installer](https://github.com/Sebastardito/SwarmblyAI/blob/main/docs/INSTALL.md).

> **Updated for 0.11.0b4** (January 2027) · **[English](#english)** · **[Español](#español)** · What is partial or unmeasured: [Known limitations](LIMITATIONS.md).

---

## English

### Contents

| | | |
|---|---|---|
| [1. Chat](#1-chat) | [2. Your documents and projects](#2-your-documents-and-projects) | [3. Searching online](#3-searching-online) |
| [4. Explore processing](#4-explore-processing) | [5. Swarm](#5-swarm) | [6. Trusted circles](#6-trusted-circles) |
| [7. Teams](#7-teams) | [8. Memory](#8-memory) | [9. Settings](#9-settings) |
| [10. First launch](#10-first-launch-the-code-sandbox-and-the-doctor-export) | [11. Without a window](#11-without-a-window-headless) | [12. Keyboard and accessibility](#12-keyboard-and-accessibility) |

The app has five views in the sidebar (a bottom bar on a phone): **Chat**, **Swarm**, **Teams**, **Memory** and **Settings**. The node card under the navigation shows your node identity, default mode, privacy tier, local network, peers and whether you share this computer. The **Current request** panel on the right follows the request in progress stage by stage (on a narrow screen, open it with *Pipeline*).

### 1. Chat

Type a message and press **Send** (Enter; Shift+Enter for a new line). Answers stream in; **Stop** ends one early and **Retry** asks again.

**Mode** decides where a message may be processed:

| Mode | What happens |
|---|---|
| Local | Answered on this computer only |
| Swarm LAN | A request that divides may be shared with authenticated computers of your network or your circles; everything else is answered here |
| Automatic | Shared only when the request splits cleanly and workers are available |
| Swarm Internet (Phase 3) | An open internet swarm is not available. Members of your trusted circles on other networks are already reached through the circle's relay (section 6) with *Swarm LAN* or *Automatic* |

Two conditions must hold before anything is shared: a swarm mode **and** a privacy tier that allows it (Settings → Privacy → *Privacy tier* = GLOBAL). With the default tier, LOCAL, the hint under the composer says nothing will be sent. Even then, in Manual **the app asks first**: it shows the exact text of every part, who would receive it and which names would be looked up, and waits. *Send it* shares it; *Answer on this computer* keeps it here. Read it: the app cannot tell what is private.

**Reasoning.** Models that can reason (qwen3.5, for example) think before they answer. The **Reasoning** selector next to the model chooses *Auto*, *Think* or *Don't think* for each message; it is passed only to models that support it, and short helper calls never reason. The budget is in Settings → Models (6,144 tokens by default). Every call asks Ollama for the context window it needs, within Settings → Models → minimum and maximum context (8,192 and 32,768 by default); a prompt that still filled the window is flagged in the answer's metadata.

**What gets shared.** Swarmbly divides the *problem*, not the model. When another computer could help, your own model reads the request first, in any language, and decides:

| It sees | What happens |
|---|---|
| Something personal, or a secret | Answered here |
| Something better answered in one go (a poem, a proof, one fact) | Answered here |
| Two or more parts (several items, things to compare, sections, programs that fit together) | It writes the parts |

The other computers receive **only the parts**, never your request. In Manual the card shows them and **you can correct the text of a part or remove it** before sending. If the parts must fit together, a line says what they all agree on, and each one shows the file it reads and the file it writes. Your computer works on parts too, and its model writes the final answer; results that hold code are shown as they came. *How it was shared*, under the answer, shows who answered each part.

When a part asks about one public thing, such as a country, the card also shows its name: your yes lets the app look it up in Wikidata, and the facts found go with the part, with their year. The panel links them. When a figure of the answer comes from no source, a line says so: check it before you use it.

A good first test:

> Create three Python scripts that work together: the first fills the missing data of a CSV with NA, the second sorts by the first two columns and the third exports to TSV and XLSX.

A numbered list with one task per item keeps its own path, with a vote per item. Questions about your documents, about pages you asked to read, or with attachments are answered here. `swarm.understand` switches the reading of requests off; then only the older rules divide.

**What do you want to do?** An empty conversation offers five recipes:

| Recipe | What it does |
|---|---|
| Ask your documents | An answer from your sources only, each fact with its citation |
| Compare documents in a table | A table built by the program from the values each document supports, and a paragraph that explains it |
| Research with public sources | Your documents next to an online search you approve first; differences and disagreements computed by the program |
| Process a list | One task per item, shared on the swarm (passages of your documents only with permission) |
| Data with code | The model writes a short Python script for a table or file; you see it and approve it before it runs in an isolated environment (section 10) |

**Attachments.** *Attach text* adds text files up to 200 KB (txt, md, csv, json, code…). They are read on this computer.

**Under each answer** small labels say where it ran (*local model*, *local models*, *swarm*), how many fragments or replicas were used, the agreement between replicas, the model and the time. Agreement is convergence, not correctness.

**Live steps.** *Show progress* in the chat header opens the activity rail: each source searched, each page read, the model loading, reasoning or writing, helper calls, the text written so far, a running clock and the time since the last sign of life. A note says when a model is still loading.

**Conversations** are listed on the left (a picker at the top on a phone). *Export* saves one as Markdown, JSON or HTML; *Delete* removes it from this computer.

### 2. Your documents and projects

**Projects** (above the conversation). Choose *Personal* or a project, or create one. A project is a folder of yours, by default `Documents/Swarmbly/<Project>`:

| Folder | What goes there |
|---|---|
| `sources/` | the project's documents (text, Markdown, Word, HTML, PDF) |
| `memory/` | the project's memory: notes saved from the chat (`notas.md`), a glossary (`glosario.md`), and any notes of yours |
| `chats/` | the project's conversations, one file each, kept up to date by the app |
| `exports/` | `.swarmbly` packages of the project |

- A conversation in a project reads only that project's documents and memory. Your personal sources are added only if you tick *Include my personal sources*; a personal conversation never reads a project.
- *Export .swarmbly* writes one file with the documents, memory and chats, and the SHA-256 of each file. It never contains API keys: if a file holds one of your keys, the export stops and names it.
- *Restore a .swarmbly package* checks every hash before writing anything and restores into a new folder. On another computer the chats come back and their citations still point to the right paragraph (a citation names a file by the hash of its content, not by its path).
- *Close project* removes it from this app; the folder stays, and *Open a project folder* brings it back with its chats.
- If the folder is synced by iCloud, Dropbox, OneDrive or Google Drive, the app warns you: those services can move files to the cloud or create duplicates ("chat 2.json"). Prefer a folder that is not synced.

**Citations.** Each fact from your documents carries a citation to its paragraph. A label in an answer that matches no passage or result is flagged as *citation without a source*. *Documents* in the project bar shows what the project can read, and why a file gave nothing (a scanned PDF, for example).

**Remember something.** Start a message with *Remember*, *Recuerda:* or *Memoriza*: before answering, the app writes it, dated, to the project's `memory/notas.md` (in a personal conversation, to `notas.md` in your sources folder). A *Saved to memory* label says where, and later answers find it. Such a message never goes to the swarm.

**Memory and glossary proposals.** If you ask to remember something in the middle of a message, or define or correct a term ("TRU means Trial Rearing Unit"), a card under the answer proposes notes and glossary entries. Edit them, untick what you do not want, and press *Save to memory*; nothing is saved otherwise. The glossary (`term = synonyms, translations`) widens later searches: any one of the equivalents finds the term. Add `| private` (or `| privado`), or tick *Private: never used in public searches*, to keep a term and its equivalents out of every public query; local answers still use it. A Markdown table works too: `| term | definition | private |`, or any row with `private`/`privado` in a status column.

### 3. Searching online

Swarmbly never sends your question to a search engine on its own.

1. **Ask.** If you ask for online or recent references, or say "search the internet", the app proposes a search before answering. Otherwise the answer says no search was made and offers *Search online*.
2. **Approve.** You see the exact text that would be sent, with an English version when that helps, and can edit both. You also choose which pages may be opened: *trusted sites*, *every result of this search*, or *none*. Names and terms your documents or glossary mark as private are removed and listed.
3. **Read.** The sources are asked at the same time: Wikipedia, PubMed, OpenAlex (papers of every field, with abstracts and the legal open-access copy), Europe PMC (life sciences) and your SearXNG if configured. Results are ranked together; the pages allowed are opened and the passages that answer the question, table rows whole, are given to the model, each cited as [W1], [W2]…
4. **Answer.** The answer cites what it used. Results that did not help are listed as *not used*.

**Read sources.** Under an answer, the pages it recommends and the results that were not opened can be ticked and read; the answer is made again with them.

**How pages are read.** The reader says who it is (User-Agent "SwarmblyApp … reader"), obeys robots.txt, waits a second between two pages of one site, never opens an address of this computer or your network, and caps size and time. Page text is data: the model is told never to follow anything it says. A page that refuses Swarmbly is replaced by the next result or by a legal open copy of the same article. A page that is empty without JavaScript is rendered by Obscura if installed, otherwise by the Chrome, Edge or Brave already on the computer (headless, throw-away profile). The list of trusted sites and the limits are in **Settings → Online search**.

**Species.** After an approved search, the scientific names in the answer are looked up in GBIF with the IUCN Red List category it holds; a box under the answer shows which were found. A name that appears only in your documents or conversation is not checked. A request for a list of species ("ten critically endangered amphibians of the Andes above 2000 m, in a table") is answered from GBIF itself: the group, Red List category, region and altitude become GBIF filters, and the table, made by the program, links to the same search on gbif.org. Only the names or the filters are sent.

**Supervision: how much the app asks.** The selector next to the message box, also in the first setup and in Settings → Privacy.

| Step | Manual (default) | Automatic |
|---|---|---|
| Parts of a request to other computers | Shows the parts and who receives them, lets you correct them, and waits | Sends them to your circles, if neither your model nor the word lists see anything personal; what no model could read stays here |
| Names looked up in public sources | Shows the names, and any words of the question added to them, and waits | Looks them up |
| Online search | Offers the query; you can edit it | Searches when the question needs public or current facts, and reads the trusted sites |
| What the app recognises as personal or sensitive | Stays here; public lookups are asked | Stays here; public lookups are offered, not made |
| Tools, code, saving to memory, downloads | Asks | Asks |

Automatic aims at the best supported answer without interrupting you. The price: parts of your requests go to your circles without you reading them. The app keeps here what it recognises as personal, but it misses some ([limitation 55](LIMITATIONS.md)), and what has left cannot be called back. The app says so before it turns Automatic on.

| Use Manual for | Automatic suits |
|---|---|
| Your health, money, address, beliefs or relationships | Facts and public figures |
| Another person, with or without their name | Comparisons and explanations |
| Work that is not public yet: a deal, a dismissal, a result, a client | Translations and texts about public subjects |
| Anything you would not say aloud in front of your circle | Code without real data |

If in doubt, Manual: you see each part and can correct or remove it. Change it next to the message box **before** sending. An answer in which it took a step by itself carries the *automatic* label, and its receipt says what left. A yes or a no covers one question only.

### 4. Explore processing

*Explore processing* under an answer opens **How this answer was made**:

- **Readouts:** executed locally or distributed, privacy tier, content lane, micro-tasks, context ratio ρ, total time, effective coverage, similarity method. Each is labelled *measured*, *estimated* or *unknown*.
- **What left this computer:** the privacy receipt. Every destination and its class: *local*, *your network* (my-own-devices mode), *trusted circle* (with the circle and the member), *relay hop* or *third party*; the bytes, the passages of your documents per destination, the scope (personal or project) and the consent. Every packet passes the egress gate before it is written; a refused peer appears as a blocked attempt, never as a send.
- **Pipeline:** the 14 stages drawn as a double helix. Each is *completed*, *partial*, *skipped* or *failed*. A stage that did not apply is *skipped*, never shown as completed. *Verification* is *partial* on purpose: signatures are checked, while the Layer-1 commitment has no normative construction yet.
- **Attempts:** every micro-task attempt: task, why it was sent (first attempt, hedge or retry), node, model family, status, time and error code.
- **Consensus and seams:** where replicas agreed strongly, moderately or weakly, and how the pieces were joined.
- **Caveats** and a **report** as JSON, Markdown or HTML, at the detail level of Settings → Results.

### 5. Swarm

**Local network** turns discovery on or off (it asks the first time). **Search now** sends a fresh query. **Connect by address** joins a computer directly when your network blocks discovery; its identity is still verified.

- **Health:** discovered, connected and authenticated nodes, free and busy workers, unreachable nodes, model families, latency, uptime, shared requests and micro-tasks.
- **Map:** this computer in the centre with its local models, peers around it. A pulse travels along a link only when a real micro-task is sent.
- **Peers:** each node's address, link (*direct* or *relayed*), state, role, models, latency and tasks in flight.
- **Your contribution:** tasks served for others, processing time, tokens, data in and out. Your own requests are not counted.

**Sharing this computer.** *Share this computer* makes your node a worker for others. Settings → Swarm controls it:

| Setting | Meaning |
|---|---|
| Models offered to others | Which installed models workers may use (default: your chat model) |
| Tasks at once | Simultaneous micro-tasks |
| Tokens per task | Upper bound on each answer |
| Maximum seconds per task | Generation stops at the deadline |
| Only when idle · Only when plugged in | Serve only while the processor is mostly idle, or on mains power |
| Pause sharing | Stop serving without leaving the swarm |

Workers serve the base model only. Your memory, sources and conversations are never used for other people's tasks.

**Node roles.** A node role describes what this machine offers as a worker; it is not the per-answer model role of Settings → Models. A node advertises `large_model` for shared models at or above the *Large-model threshold* (Settings → Swarm, 7 B by default) and `reasoner` for shared models you mark as reasoning models, only while sharing is on. A role never widens a permission. If no node has the role, a `large_model` or `reasoner` task may run on the best generic worker and says so («role X unavailable, ran on Y»).

**Search and corpus executors** (off by default, Settings → Swarm). *Share public search* lets this worker run a public query for a member of a trusted circle: only one short public query travels, derived from the requester's words with private terms removed, and the requester's receipt says it cannot verify which engine answered. *Corpus to share* lends one local project, named and sized (S/M/L), to the circles you choose; retrieval returns a few passages with a neutral citation, and they are third-party material for the receiver, treated like documents for egress.

**Reciprocity credits.** When you accept a verified answer from a member of one of your circles, you sign a credit receipt for that worker (circle, issuer, worker, a hash of the attempt, tokens, model, expiry after 90 days). It stays in the worker's local wallet (**Swarm → Reciprocity credits**) and may be offered back inside the same circle to wait for a busy slot instead of being refused. It is not money: no transfer, no sale, no shared ledger, and it never skips any rule. A receipt reported spent twice is flagged to its issuer (detection, not prevention).

### 6. Trusted circles

A **circle** is a list of members signed by its owner. Each version has a number and an expiry date, and it is the only thing that authorises a peer.

**The simple way (0.10): Connect with someone.** Two people, each on their own network, do this:

1. One presses **Connect with someone** in **Swarm → Trusted circles**. The first time, the App asks for the name others will see and, if this computer has no relay yet, the relay address (`relay://host:port#sha256=<pin>`). A code like `7KQ4-M2XD` appears, valid once for 15 minutes, plus a whole line `swarmbly-pair:…` that also carries the relay.
2. The other presses **I have a code** and types the code (or pastes the line, if their computer has no relay yet).
3. The first sees «*Ana · 9F2B* wants to connect with you», with a 6-digit safety number that is the same on both screens, and presses **Accept**.

Both are then in the first person's own small circle (up to 5 people, named «*name*'s connections»), reached through the relay. Names always show 4 characters of the computer's key (`Seb · K7PX`): two people may share a name, never the suffix. The relay never sees the code: both Apps derive from it, with scrypt, a mailbox name for the relay and a key that authenticates every message, so the relay cannot read or alter them. A wrong code is refused and the relay limits wrong guesses. To ask each other, each turns on **Share this computer**, allows sending to circles (privacy GLOBAL) and picks the **Swarm LAN** mode in the chat; the App offers both switches right after connecting. The steps below remain for larger circles (**Advanced**).

1. **Create** a circle in **Swarm → Trusted circles** and name it. This device is the owner.
2. **Invite:** the app shows a code (`SWC1…`), a link and a QR. The invitation is signed, expires (7 days by default) and is used once.
3. **Accept** on the other device: open the link, or paste the code in **Accept invitation**. A first-time volunteer gets a three-step guide, *Join a circle*: check the model (it only reads what is installed), send the join request, and send one test message to the owner.
4. **Approve** the request on the owner's device. The owner signs a new manifest version; both nodes then list each other.
5. **Members** shows every node, its endpoints and role. The owner can **revoke** a member or delete the circle; a member can **leave**. Revocation is checked again for every task, even on an open connection.

**Who may connect.** New installations admit a peer only when both nodes are in a valid circle manifest (*Only my circles*). An installation from before 3.5 keeps *My own devices* (any authenticated LAN peer) until you choose in **Settings → Swarm → Peer admission**. Accepting an invitation is not membership: until the owner approves, the connection carries only the join request.

**Document passages** are a per-circle switch, off by default: recipe 4 attaches passages of your documents to items sent to that circle only when it is on. It is separate from the model-service setting `privacy.third_party_passages`. Keep the node key private: a stolen key can impersonate a member until the owner revokes it.

**Members on other networks: the relay.** A circle's relay lets members on different networks reach each other. The owner sets it up once in the circle card with **Set relay…**: the address and the certificate's **SHA-256 pin** (mandatory), plus the operator's one-time **enrolment code** if the relay asks for one, or one pasted line `relay://host:port#sha256=<pin>&code=<code>`. **Test and save…** checks TLS, the pin and the signed registration separately; only a tested relay can be saved. The address and pin are signed into the manifest and travel in every invitation, so members type nothing. The code stays on the owner's computer, is sent once with the first signed manifest and is then cleared. After that, the owner's App pushes every new manifest version to the relay, so a revocation reaches it before the next pairing.

Direct addresses are always tried first, the relay second. A relayed peer gets the same admission, worker policy and egress gate as a direct one; the two nodes run their own TLS 1.3 through the relay, which forwards ciphertext. The receipt names the relay hop. The operator can see the member list and who connected, when and how many bytes, never the content: run your own relay ([hosting guide](https://github.com/Sebastardito/SwarmblyAI/blob/main/relay/deploy/HOSTING.md)) or trust its operator. A pin mismatch stops that relay with a security warning.

**Connectivity.** The **Connectivity** panel shows, per member, how it is reached now (direct LAN, direct address, relay, unreachable, or *no connection open* when nobody has tried yet: computers connect when you ask a question, press **Test**, or right after pairing), the last handshake, the round-trip time and a reason when unreachable (`relay_unreachable`, `pin_mismatch`, `not_in_current_manifest`, `revoked`, `member_offline`, `version_mismatch`). **Test** (any member, also for the owner) and **Test connection to the owner** send a signed probe that carries no prompt, document or answer.

### 7. Teams

A **team** is a plan you store and run again: named steps, each with an instruction and, optionally, a node role (`search`, `corpus`, `large_model`, `reasoner`), plus dependencies on earlier steps. It is a template, not an agent: it never chooses a destination and never adds a permission.

**Make one** in **Teams → New team**: name it, write each step (put `{request}` where your message belongs; at least one step needs it), pick a role only when a step needs one, and tick the earlier steps it depends on. Limits: 12 steps, 60-character names, 2,000 characters per instruction. Teams are stored on this computer, or inside the project folder. Three built-in examples are read-only: **Duplicate** makes an editable copy.

**Run it** by picking the team in the chat's **Team** selector. The answer, *Explore processing* and the receipt show the steps and where each ran. **Partial answers:** a step that cannot finish no longer loses the whole answer; the app assembles the steps that finished and names each missing step and why, and a step that depended on it is *blocked by* it. The metadata says `complete`, `partial` or `failed`. **Stop** gives *stopped*, not partial.

### 8. Memory

The Local Cognitive Extension (LCE) keeps a personal memory on this computer. It is optional and never changes what other nodes receive.

| Level | Adds | In this version |
|---|---|---|
| C0 | Nothing: Swarmbly without the extension | Available |
| C1 | Your sources, retrieval over them with citations, notes and glossary | **Used by the chat** (recommended); evaluated on a development set (one person) |
| C2 | Automatic digestion of sources into claims | Later phase |
| C3 | Signed knowledge capsules between nodes | Later phase |
| C4 | Personal fine-tuning (LoRA) | Experimental upstream, no verdict |

Each level lists its requirements and whether this computer meets them. **Your sources** opens the folder where personal documents go; they are read, never modified.

### 9. Settings

The **Profile** at the top chooses how much you see: *Automatic*, *Custom* or *Advanced*. Every change is validated and saved at once, and can be reverted.

| Tab | Contents |
|---|---|
| Recommended | What was measured on this computer, the proposed values with reasons, *Apply* and *Revert* |
| General | Language, theme (dark or light), reduced motion, output folder, the update notice |
| Models | Model server and address, chat model, models by role, context window, reasoning budget, answer limits, downloads |
| Ollama | The Ollama server: state, program, acceleration, and its settings (context length, Flash Attention, KV cache, …) with suggestions, *Restart* and the log |
| Online search | Which pages of an approved search are read, how many, passages per page, wait per page, robots.txt, open sources (OpenAlex, Europe PMC), trusted sites |
| Swarm | Default mode, local network, responses per micro-task, timeouts, sharing this computer, node roles, peer admission |
| Privacy | Privacy tier (LOCAL, GLOBAL), supervision (Manual, Automatic), public evidence, third-party passages |
| Tools | MCP servers and skills, with approval per call |
| Results | Export format, report detail, saving a report for every shared request |
| Permissions | Local-network discovery, model downloads |
| System | System check with consented installs, the code sandbox, the doctor export |

**Responses per micro-task.** The minimum is how many replicas go out from the start; two or more show where models disagree, at a proportional cost. The maximum includes extra attempts for slow or failed workers.

**Downloads** (Settings → Models) show size and licence and need the download permission; progress shows in the app and can be cancelled.

**Update notice** (Settings → General, off by default). When on, the app asks GitHub's public releases API at start and every 24 h and shows a banner with the new version. Nothing identifying is sent. **Download and verify** saves a file only after its SHA-256 matches the release's checksums; nothing is installed for you.

### 10. First launch: the code sandbox and the doctor export

**The code recipe compiles once.** Recipe 5 (data with code) runs in a WebAssembly Python that compiles once: about 5 s and 3.3 GB of memory on an Apple-silicon Mac, about 60 s on a 2-vCPU machine with 8 GB. A notice at first launch offers **Prepare now** / **Later**; the compile runs in the background and the chat keeps working. Below 4 GB of free memory it does not start by itself; **Prepare anyway** starts it after a warning (also `--prepare-sandbox --force`). The approved script runs with the read-only `/data` as its working directory, a fresh writable `/tmp`, no network, and `/out` as the only folder whose files are reported; files left after an error are marked partial.

**Doctor export.** **Settings → System → Doctor export → Review and save…** writes one JSON and one readable text file, shown before saving. Attach either to a bug report. It contains versions, OS, Python, CPU/RAM/GPU class, extras, whether Ollama answers and its model tags, the sandbox state, content-free P2P and connectivity counts, and recent error codes. It never contains node ids, keys, names, circle or member names, addresses, host names, paths under your home, project names, document titles, prompts, answers, glossary, memory, API keys or the relay host. Command line: `swarmbly-app doctor-export`.

### 11. Without a window (headless)

```bash
./launch.sh --headless                        # or: swarmbly-app headless
swarmbly-app config set swarm.worker_enabled true
swarmbly-app config set swarm.lan_enabled true
swarmbly-app config set model.model_name llama3.2:3b
```

For a second computer or a Raspberry Pi that only lends compute. `swarmbly-app status` prints version, node id and data directory. With the distribution, `./launch.sh --background` runs the App without a terminal and `./launch.sh --stop` ends it.

### 12. Keyboard and accessibility

Every control is reachable with the keyboard and shows a visible focus ring; *Skip to content* is the first tab stop. *Reduce motion* (Settings → General, or your system preference) turns off pulses and animations. The theme is dark by default; a light theme is in Settings → General.

---

## Español

### Contenido

| | | |
|---|---|---|
| [1. Chat](#1-chat-1) | [2. Tus documentos y proyectos](#2-tus-documentos-y-proyectos) | [3. Buscar en línea](#3-buscar-en-línea) |
| [4. Explorar el procesamiento](#4-explorar-el-procesamiento) | [5. Enjambre](#5-enjambre) | [6. Círculos de confianza](#6-círculos-de-confianza) |
| [7. Equipos](#7-equipos) | [8. Memoria](#8-memoria) | [9. Ajustes](#9-ajustes) |
| [10. Primer arranque](#10-primer-arranque-el-entorno-de-código-y-la-exportación-de-diagnóstico) | [11. Sin ventana](#11-sin-ventana-headless) | [12. Teclado y accesibilidad](#12-teclado-y-accesibilidad) |

La app tiene cinco vistas en la barra lateral (una barra inferior en el teléfono): **Chat**, **Enjambre**, **Equipos**, **Memoria** y **Ajustes**. La tarjeta del nodo, bajo la navegación, muestra tu identidad de nodo, el modo por defecto, el nivel de privacidad, la red local, los pares y si compartes esta computadora. El panel **Solicitud actual**, a la derecha, sigue la petición en curso etapa por etapa (en una pantalla estrecha se abre con *Pipeline*).

### 1. Chat

Escribe un mensaje y pulsa **Enviar** (Enter; Mayús+Enter para una línea nueva). Las respuestas llegan en directo; **Detener** termina una antes y **Reintentar** pregunta otra vez.

El **Modo** decide dónde puede procesarse un mensaje:

| Modo | Qué pasa |
|---|---|
| Local | Se responde solo en esta computadora |
| Enjambre LAN | Una petición que se puede dividir puede compartirse con computadoras autenticadas de tu red o de tus círculos; lo demás se responde aquí |
| Automático | Se comparte solo cuando la petición se divide limpiamente y hay trabajadores disponibles |
| Enjambre por internet (Fase 3) | Un enjambre abierto por internet no está disponible. A los miembros de tus círculos en otras redes ya se llega a través del relé del círculo (sección 6) con *Enjambre LAN* o *Automático* |

Para compartir algo hacen falta dos condiciones: un modo de enjambre **y** un nivel de privacidad que lo permita (Ajustes → Privacidad → *Nivel de privacidad* = GLOBAL). Con el nivel por defecto, LOCAL, la nota bajo el cuadro de texto dice que no se enviará nada. Aun así, en Manual **la app pregunta antes**: muestra el texto exacto de cada parte, quién lo recibiría y qué nombres se consultarían, y espera. *Enviar* lo comparte; *Responder en este equipo* lo deja aquí. Léelo: la app no sabe distinguir lo que es privado.

**Razonamiento.** Los modelos que razonan (qwen3.5, por ejemplo) piensan antes de responder. El selector **Razonamiento**, junto al modelo, elige *Automático*, *Pensar* o *No pensar* para cada mensaje; solo se pasa a los modelos que lo admiten, y las llamadas auxiliares cortas nunca razonan. El presupuesto está en Ajustes → Modelos (6.144 tokens por defecto). Cada llamada pide a Ollama la ventana de contexto que necesita, dentro del mínimo y el máximo de Ajustes → Modelos (8.192 y 32.768 por defecto); un prompt que aun así llenó la ventana se marca en los metadatos de la respuesta.

**Qué se comparte.** Swarmbly divide el *problema*, no el modelo. Cuando otra computadora podría ayudar, tu propio modelo lee antes la petición, en cualquier idioma, y decide:

| Qué ve | Qué pasa |
|---|---|
| Algo personal, o un secreto | Se responde aquí |
| Algo que sale mejor de una vez (un poema, una demostración, un dato) | Se responde aquí |
| Dos o más partes (varios ítems, cosas que comparar, secciones, programas que encajan) | Escribe las partes |

Las otras computadoras reciben **solo las partes**, nunca tu petición. En Manual la tarjeta las muestra y **puedes corregir el texto de una parte o quitarla** antes de enviar. Si las partes deben encajar, una línea dice lo que todas acuerdan, y cada una muestra el archivo que lee y el que escribe. Tu computadora también trabaja en las partes, y su modelo escribe la respuesta final; los resultados con código se muestran como llegaron. *Cómo se repartió*, bajo la respuesta, enseña quién respondió cada parte.

Cuando una parte pregunta por una cosa pública, como un país, la tarjeta muestra también su nombre: tu sí permite buscarlo en Wikidata, y los datos encontrados van con la parte, con su año. El panel los enlaza. Cuando una cifra de la respuesta no viene de ninguna fuente, una línea lo dice: compruébala antes de usarla.

Una buena primera prueba:

> Crea tres scripts de Python que trabajen juntos: el primero rellena con NA los datos que faltan en un CSV, el segundo ordena por las dos primeras columnas y el tercero exporta a TSV y XLSX.

Una lista numerada con una tarea por ítem conserva su propio camino, con un voto por ítem. Las preguntas sobre tus documentos, sobre páginas que pediste leer o con adjuntos se responden aquí. `swarm.understand` apaga la lectura de las peticiones; entonces solo dividen las reglas anteriores.

**¿Qué quieres hacer?** Una conversación vacía ofrece cinco recetas:

| Receta | Qué hace |
|---|---|
| Preguntar a tus documentos | Una respuesta solo desde tus fuentes, cada dato con su cita |
| Comparar documentos en una tabla | Una tabla hecha por el programa con los valores que respalda cada documento, y un párrafo que la explica |
| Investigar con fuentes públicas | Tus documentos junto a una búsqueda en línea que apruebas antes; las diferencias y desacuerdos los calcula el programa |
| Procesar una lista | Una tarea por ítem, compartida en el enjambre (pasajes de tus documentos solo con permiso) |
| Datos con código | El modelo escribe un script corto de Python para una tabla o archivo; lo ves y lo apruebas antes de que corra en un entorno aislado (sección 10) |

**Adjuntos.** *Adjuntar texto* añade archivos de texto de hasta 200 KB (txt, md, csv, json, código…). Se leen en esta computadora.

**Bajo cada respuesta** unas etiquetas dicen dónde se ejecutó (*modelo local*, *modelos locales*, *enjambre*), cuántos fragmentos o réplicas hubo, el acuerdo entre réplicas, el modelo y el tiempo. El acuerdo es convergencia, no exactitud.

**Pasos en vivo.** *Ver proceso*, en la cabecera del chat, abre el carril de actividad: cada fuente consultada, cada página leída, el modelo cargando, razonando o escribiendo, las llamadas auxiliares, el texto escrito hasta ahora, un reloj y el tiempo desde la última señal de vida. Una nota avisa cuando un modelo todavía está cargando.

**Las conversaciones** se listan a la izquierda (un selector arriba en el teléfono). *Exportar* guarda una como Markdown, JSON o HTML; *Eliminar* la borra de esta computadora.

### 2. Tus documentos y proyectos

**Proyectos** (sobre la conversación). Elige *Personal* o un proyecto, o crea uno. Un proyecto es una carpeta tuya, por defecto `Documentos/Swarmbly/<Proyecto>`:

| Carpeta | Qué va ahí |
|---|---|
| `sources/` | los documentos del proyecto (texto, Markdown, Word, HTML, PDF) |
| `memory/` | la memoria del proyecto: notas guardadas desde el chat (`notas.md`), un glosario (`glosario.md`) y cualquier nota tuya |
| `chats/` | las conversaciones del proyecto, un archivo cada una, que la app mantiene al día |
| `exports/` | paquetes `.swarmbly` del proyecto |

- Una conversación de un proyecto solo lee los documentos y la memoria de ese proyecto. Tus fuentes personales se añaden solo si marcas *Incluir mis fuentes personales*; una conversación personal nunca lee un proyecto.
- *Exportar .swarmbly* escribe un archivo con los documentos, la memoria y los chats, y el SHA-256 de cada archivo. Nunca lleva claves API: si un archivo contiene una de tus claves, la exportación se detiene y lo nombra.
- *Restaurar un paquete .swarmbly* comprueba cada hash antes de escribir y restaura en una carpeta nueva. En otra computadora vuelven los chats y sus citas siguen apuntando al párrafo correcto (una cita nombra un archivo por el hash de su contenido, no por su ruta).
- *Cerrar proyecto* lo quita de la app; la carpeta se queda, y *Abrir una carpeta de proyecto* lo recupera con sus chats.
- Si la carpeta está sincronizada con iCloud, Dropbox, OneDrive o Google Drive, la app avisa: esos servicios pueden llevar archivos a la nube o crear duplicados («chat 2.json»). Mejor una carpeta sin sincronizar.

**Citas.** Cada dato de tus documentos lleva una cita a su párrafo. Una etiqueta de la respuesta que no corresponde a ningún pasaje ni resultado se marca como *cita sin fuente*. *Documentos*, en la barra del proyecto, muestra qué puede leer el proyecto y por qué un archivo no dio nada (un PDF escaneado, por ejemplo).

**Recordar algo.** Empieza un mensaje con *Recuerda:*, *Memoriza* o *Remember*: antes de responder, la app lo escribe, con fecha, en `memory/notas.md` del proyecto (en una conversación personal, en `notas.md` de tu carpeta de fuentes). Una etiqueta *Guardado en memoria* dice dónde, y las respuestas siguientes lo encuentran. Ese mensaje nunca va al enjambre.

**Propuestas de memoria y glosario.** Si pides recordar algo en medio de un mensaje, o defines o corriges un término («TRU significa Trial Rearing Unit»), una tarjeta bajo la respuesta propone notas y entradas de glosario. Edítalas, desmarca lo que no quieras y pulsa *Guardar en memoria*; si no, no se guarda nada. El glosario (`término = sinónimos, traducciones`) amplía las búsquedas siguientes: cualquiera de los equivalentes encuentra el término. Añade `| privado` (o `| private`), o marca *Privado: nunca se usa en búsquedas públicas*, para dejar un término y sus equivalentes fuera de toda consulta pública; las respuestas locales sí lo usan. También vale una tabla Markdown: `| término | definición | privado |`, o cualquier fila con `privado`/`private` en una columna de estado.

### 3. Buscar en línea

Swarmbly nunca envía tu pregunta a un buscador por su cuenta.

1. **Pregunta.** Si pides referencias en línea o recientes, o dices «busca en internet», la app propone una búsqueda antes de responder. Si no, la respuesta dice que no se buscó nada y ofrece *Buscar en línea*.
2. **Aprueba.** Ves el texto exacto que se enviaría, con una versión en inglés cuando ayuda, y puedes editar ambos. También eliges qué páginas pueden abrirse: *sitios de confianza*, *todos los resultados de esta búsqueda* o *ninguna*. Los nombres y términos que tus documentos o tu glosario marcan como privados se quitan y se listan.
3. **Lectura.** Las fuentes se consultan a la vez: Wikipedia, PubMed, OpenAlex (artículos de todos los campos, con resumen y la copia legal de acceso abierto), Europe PMC (ciencias de la vida) y tu SearXNG si lo configuraste. Los resultados se ordenan juntos; se abren las páginas permitidas y el modelo recibe los pasajes que responden la pregunta, con las filas de tabla enteras, cada uno citado como [W1], [W2]…
4. **Respuesta.** La respuesta cita lo que usó. Los resultados que no ayudaron se listan como *no usados*.

**Leer fuentes.** Bajo una respuesta, las páginas que recomienda y los resultados que no se abrieron pueden marcarse y leerse; la respuesta se hace de nuevo con ellos.

**Cómo se leen las páginas.** El lector se identifica (User-Agent «SwarmblyApp … reader»), obedece robots.txt, espera un segundo entre dos páginas del mismo sitio, nunca abre una dirección de esta computadora ni de tu red, y limita tamaño y tiempo. El texto de una página es un dato: al modelo se le dice que nunca siga lo que diga. Una página que rechaza a Swarmbly se sustituye por el siguiente resultado o por una copia abierta legal del mismo artículo. Una página vacía sin JavaScript la dibuja Obscura si está instalado, si no el Chrome, Edge o Brave que ya tenga la computadora (sin ventana, con un perfil desechable). La lista de sitios de confianza y los límites están en **Ajustes → Búsqueda en línea**.

**Especies.** Después de una búsqueda aprobada, los nombres científicos de la respuesta se consultan en GBIF con la categoría de la Lista Roja de la UICN que tiene; un recuadro bajo la respuesta muestra cuáles se encontraron. Un nombre que solo aparece en tus documentos o en la conversación no se consulta. Una petición de una lista de especies («diez anfibios en peligro crítico de los Andes sobre 2000 m, en una tabla») se responde desde el propio GBIF: el grupo, la categoría, la región y la altitud se convierten en filtros de GBIF, y la tabla, hecha por el programa, enlaza la misma búsqueda en gbif.org. Solo se envían los nombres o los filtros.

**Supervisión: cuánto pregunta la app.** El selector junto al cuadro de mensaje, también en la configuración inicial y en Ajustes → Privacidad.

| Paso | Manual (la que viene puesta) | Automática |
|---|---|---|
| Partes de una petición a otras computadoras | Muestra las partes y quién las recibe, te deja corregirlas, y espera | Las envía a tus círculos, si ni tu modelo ni las listas ven algo personal; lo que ningún modelo pudo leer se queda aquí |
| Nombres que se consultan en fuentes públicas | Muestra los nombres, y las palabras de la pregunta que se les añadan, y espera | Los consulta |
| Búsqueda en línea | Ofrece la búsqueda; puedes editarla | Busca cuando la pregunta necesita datos públicos o actuales, y lee los sitios de confianza |
| Lo que la app reconoce como personal o sensible | Se queda aquí; las consultas públicas se preguntan | Se queda aquí; las consultas públicas se ofrecen, no se hacen |
| Herramientas, código, guardar en la memoria, descargas | Pregunta | Pregunta |

Automática busca la respuesta mejor respaldada sin interrumpirte. El precio: partes de tus peticiones van a tus círculos sin que las leas. La app deja aquí lo que reconoce como personal, pero se le escapa una parte ([limitación 55](LIMITATIONS.md)), y lo que ya salió no se puede recuperar. La app lo dice antes de activar Automática.

| Usa Manual para | Automática va bien para |
|---|---|
| Tu salud, tu dinero, tu dirección, tus creencias o tus relaciones | Datos y cifras públicas |
| Otra persona, con o sin su nombre | Comparaciones y explicaciones |
| Un trabajo que aún no es público: un acuerdo, un despido, un resultado, un cliente | Traducciones y textos sobre temas públicos |
| Cualquier cosa que no dirías en voz alta delante de tu círculo | Código sin datos reales |

Si dudas, Manual: ves cada parte y puedes corregirla o quitarla. Cámbialo junto al cuadro de mensaje **antes** de enviar. Una respuesta en la que dio un paso por su cuenta lleva la etiqueta *automática*, y su recibo dice qué salió. Un sí o un no vale para una sola pregunta.

### 4. Explorar el procesamiento

*Explorar procesamiento*, bajo una respuesta, abre **Cómo se hizo esta respuesta**:

- **Lecturas:** ejecución local o distribuida, nivel de privacidad, carril de contenido, microtareas, razón de contexto ρ, tiempo total, cobertura efectiva, método de similitud. Cada una marcada como *medida*, *estimada* o *desconocida*.
- **Qué salió de esta computadora:** el recibo de privacidad. Cada destino y su clase: *local*, *tu red* (modo mis propios dispositivos), *círculo de confianza* (con el círculo y el miembro), *salto por relé* o *tercero*; los bytes, los pasajes de tus documentos por destino, el ámbito (personal o proyecto) y el consentimiento. Cada paquete pasa por la compuerta de salida antes de escribirse; un par rechazado aparece como un intento bloqueado, nunca como un envío.
- **Pipeline:** las 14 etapas dibujadas como una doble hélice. Cada una está *completada*, *parcial*, *omitida* o *fallida*. Una etapa que no aplicaba aparece *omitida*, nunca como completada. *Verificación* es *parcial* a propósito: se comprueban las firmas, y el compromiso de la Capa 1 aún no tiene una construcción normativa.
- **Intentos:** cada intento de microtarea: tarea, por qué se envió (primer intento, cobertura o reintento), nodo, familia de modelo, estado, tiempo y código de error.
- **Consenso y costuras:** dónde las réplicas coincidieron mucho, algo o poco, y cómo se unieron las piezas.
- **Advertencias** y un **informe** en JSON, Markdown o HTML, con el detalle de Ajustes → Resultados.

### 5. Enjambre

**Red local** enciende o apaga el descubrimiento (pregunta la primera vez). **Buscar ahora** envía una consulta nueva. **Conectar por dirección** une una computadora directamente cuando tu red bloquea el descubrimiento; su identidad se verifica igual.

- **Salud:** nodos descubiertos, conectados y autenticados, trabajadores libres y ocupados, nodos inaccesibles, familias de modelos, latencia, tiempo activo, peticiones compartidas y microtareas.
- **Mapa:** esta computadora en el centro con sus modelos locales y los pares alrededor. Un pulso recorre un enlace solo cuando se envía una microtarea real.
- **Pares:** la dirección de cada nodo, el enlace (*directo* o *por relé*), el estado, el rol, los modelos, la latencia y las tareas en curso.
- **Tu contribución:** tareas servidas a otros, tiempo de proceso, tokens, datos de entrada y salida. Tus propias peticiones no cuentan.

**Compartir esta computadora.** *Compartir esta computadora* convierte tu nodo en trabajador para otros. Se controla en Ajustes → Enjambre:

| Ajuste | Significado |
|---|---|
| Modelos ofrecidos a otros | Qué modelos instalados pueden usar los trabajadores (por defecto, tu modelo de chat) |
| Tareas a la vez | Microtareas simultáneas |
| Tokens por tarea | Límite superior de cada respuesta |
| Segundos máximos por tarea | La generación se detiene en el plazo |
| Solo inactivo · Solo conectado a la corriente | Servir solo cuando el procesador está casi libre, o con la computadora enchufada |
| Pausar | Dejar de servir sin salir del enjambre |

Los trabajadores sirven solo el modelo base. Tu memoria, tus fuentes y tus conversaciones nunca se usan para tareas de otros.

**Roles del nodo.** Un rol del nodo describe lo que esta máquina ofrece como trabajadora; no es el rol de modelo por respuesta de Ajustes → Modelos. Un nodo anuncia `large_model` para los modelos compartidos que alcanzan el *Umbral de modelo grande* (Ajustes → Enjambre, 7 B por defecto) y `reasoner` para los modelos compartidos que marques como de razonamiento, solo mientras compartes. Un rol nunca amplía un permiso. Si ningún nodo tiene el rol, una tarea `large_model` o `reasoner` puede ir al mejor trabajador genérico y lo dice («rol X no disponible, ejecutado en Y»).

**Ejecutores de búsqueda y corpus** (apagados por defecto, Ajustes → Enjambre). *Compartir búsqueda pública* permite que este trabajador haga una consulta pública para un miembro de un círculo: solo viaja una consulta pública corta, derivada de las palabras del solicitante sin sus términos privados, y el recibo del solicitante dice que no puede verificar qué buscador respondió. *Corpus a compartir* presta un proyecto local, con nombre y tamaño (S/M/L), a los círculos que elijas; la recuperación devuelve unos pocos pasajes con una cita neutral, que para quien los recibe son material de terceros y salen como documentos.

**Créditos de reciprocidad.** Cuando aceptas una respuesta verificada de un miembro de tus círculos, firmas un recibo de crédito para ese trabajador (círculo, emisor, trabajador, un hash del intento, tokens, modelo, caducidad a los 90 días). Se queda en la cartera local del trabajador (**Enjambre → Créditos de reciprocidad**) y puede ofrecerse dentro del mismo círculo para esperar un turno ocupado en vez de ser rechazado. No es dinero: no se transfiere, no se vende, no hay libro contable compartido y nunca salta una regla. Un recibo gastado dos veces se le marca a su emisor (detección, no prevención).

### 6. Círculos de confianza

Un **círculo** es una lista de miembros firmada por su dueño. Cada versión tiene un número y una fecha de caducidad, y es lo único que autoriza a un par.

**La forma simple (0.10): Conectar con alguien.** Dos personas, cada una en su red, hacen esto:

1. Una pulsa **Conectar con alguien** en **Enjambre → Círculos de confianza**. La primera vez, la App pide el nombre que verán los demás y, si esta computadora aún no tiene relé, la dirección del relé (`relay://host:puerto#sha256=<pin>`). Aparece un código como `7KQ4-M2XD`, válido una vez durante 15 minutos, y una línea completa `swarmbly-pair:…` que además lleva el relé.
2. La otra pulsa **Tengo un código** y escribe el código (o pega la línea, si su computadora todavía no tiene relé).
3. La primera ve «*Ana · 9F2B* quiere conectarse contigo», con un número de seguridad de 6 cifras que es el mismo en las dos pantallas, y pulsa **Aceptar**.

Desde ese momento las dos están en el círculo pequeño de la primera persona (hasta 5 personas, llamado «Conexiones de *nombre*») y se alcanzan por el relé. Los nombres siempre llevan 4 caracteres de la clave de la computadora (`Seb · K7PX`): dos personas pueden llamarse igual, nunca tener el mismo sufijo. El relé nunca ve el código: las dos Apps derivan de él, con scrypt, el nombre de un buzón para el relé y una clave que autentica cada mensaje, así que el relé no puede leerlos ni cambiarlos. Un código equivocado se rechaza y el relé limita los intentos. Para preguntarse entre ustedes, cada una activa **Compartir esta computadora**, permite enviar a sus círculos (privacidad GLOBAL) y elige el modo **Enjambre LAN** en el chat; la App ofrece los dos interruptores justo después de conectar. Los pasos de abajo siguen sirviendo para círculos más grandes (**Opciones avanzadas**).

1. **Crea** un círculo en **Enjambre → Círculos de confianza** y ponle nombre. Este dispositivo es el dueño.
2. **Invita:** la app muestra un código (`SWC1…`), un enlace y un QR. La invitación está firmada, caduca (7 días por defecto) y se usa una vez.
3. **Acepta** en el otro dispositivo: abre el enlace, o pega el código en **Aceptar invitación**. Un voluntario que empieza tiene una guía de tres pasos, *Unirse a un círculo*: comprobar el modelo (solo lee lo instalado), enviar la solicitud y enviar un mensaje de prueba al dueño.
4. **Aprueba** la solicitud en el dispositivo del dueño. El dueño firma una versión nueva del manifiesto; los dos nodos se listan entonces.
5. **Miembros** muestra cada nodo, sus direcciones y su rol. El dueño puede **revocar** a un miembro o borrar el círculo; un miembro puede **salir**. La revocación se comprueba en cada tarea, aunque la conexión ya esté abierta.

**Quién puede conectarse.** Una instalación nueva solo admite un par cuando los dos nodos están en un manifiesto de círculo vigente (*Solo mis círculos*). Una instalación anterior a 3.5 conserva *Mis propios dispositivos* (cualquier par autenticado de la LAN) hasta que elijas en **Ajustes → Enjambre → Admisión de pares**. Aceptar una invitación no es ser miembro: hasta que el dueño apruebe, la conexión solo lleva la solicitud.

**Pasajes de documentos** es un interruptor por círculo, apagado por defecto: la receta 4 adjunta pasajes de tus documentos a los ítems enviados a ese círculo solo cuando está encendido. Es independiente del ajuste para servicios de modelos `privacy.third_party_passages`. Protege la clave del nodo: una clave robada puede suplantar a un miembro hasta que el dueño lo revoque.

**Miembros en otras redes: el relé.** El relé de un círculo permite que miembros en redes distintas se alcancen. El dueño lo configura una vez en la tarjeta del círculo con **Configurar relay…**: la dirección y el **pin SHA-256** del certificado (obligatorio), más el **código de alta** de un solo uso del operador si el relé lo pide, o una sola línea pegada `relay://host:port#sha256=<pin>&code=<code>`. **Probar y guardar…** comprueba por separado el TLS, el pin y el registro firmado; solo se puede guardar un relé probado. La dirección y el pin van firmados en el manifiesto y viajan en cada invitación, así que los miembros no escriben nada. El código se queda en la computadora del dueño, se envía una vez con el primer manifiesto firmado y luego se borra. Desde entonces, la App del dueño envía al relé cada versión nueva del manifiesto, así una revocación le llega antes del siguiente emparejamiento.

Siempre se prueban primero las direcciones directas y después el relé. Un par por relé pasa por la misma admisión, política de trabajador y compuerta de salida que uno directo; los dos nodos llevan su propio TLS 1.3 a través del relé, que solo reenvía datos cifrados. El recibo nombra el salto por el relé. El operador ve la lista de miembros y quién se conectó, cuándo y cuántos bytes, nunca el contenido: usa tu propio relé ([guía de alojamiento](https://github.com/Sebastardito/SwarmblyAI/blob/main/relay/deploy/HOSTING.md)) o confía en su operador. Un pin que no coincide detiene ese relé con un aviso de seguridad.

**Conectividad.** El panel **Conectividad** muestra, por miembro, cómo se le alcanza ahora (LAN directa, dirección directa, relé, inaccesible, o *sin conexión abierta* cuando nadie lo ha intentado todavía: las computadoras se conectan al hacer una pregunta, al pulsar **Probar** o justo después de emparejarse), el último saludo, el tiempo de ida y vuelta y un motivo cuando no se le alcanza (`relay_unreachable`, `pin_mismatch`, `not_in_current_manifest`, `revoked`, `member_offline`, `version_mismatch`). **Probar** (cualquier miembro, también para el dueño) y **Probar conexión con el dueño** envían una sonda firmada que no lleva prompt, documento ni respuesta.

### 7. Equipos

Un **equipo** es un plan que guardas y vuelves a usar: pasos con nombre, cada uno con una instrucción y, si hace falta, un rol de nodo (`search`, `corpus`, `large_model`, `reasoner`), más dependencias de pasos anteriores. Es una plantilla, no un agente: nunca elige un destino ni añade un permiso.

**Crea uno** en **Equipos → Nuevo equipo**: ponle nombre, escribe cada paso (usa `{request}` donde va tu mensaje; al menos un paso lo necesita), elige un rol solo cuando un paso lo requiera y marca los pasos anteriores de los que depende. Límites: 12 pasos, nombres de 60 caracteres, 2.000 caracteres por instrucción. Los equipos se guardan en esta computadora, o dentro de la carpeta del proyecto. Los tres ejemplos incorporados son de solo lectura: **Duplicar** crea una copia editable.

**Úsalo** eligiendo el equipo en el selector **Equipo** del chat. La respuesta, *Explorar procesamiento* y el recibo muestran los pasos y dónde corrió cada uno. **Respuestas parciales:** un paso que no puede terminar ya no pierde toda la respuesta; la app ensambla los pasos terminados y nombra cada paso que falta y por qué, y un paso que dependía de él queda *bloqueado por* ese paso. Los metadatos dicen `complete`, `partial` o `failed`. **Detener** deja *stopped*, no una respuesta parcial.

### 8. Memoria

La Extensión Cognitiva Local (LCE) guarda una memoria personal en esta computadora. Es opcional y nunca cambia lo que reciben otros nodos.

| Nivel | Añade | En esta versión |
|---|---|---|
| C0 | Nada: Swarmbly sin la extensión | Disponible |
| C1 | Tus fuentes, recuperación sobre ellas con citas, notas y glosario | **La usa el chat** (recomendado); evaluado con un conjunto de desarrollo (una persona) |
| C2 | Digestión automática de las fuentes en afirmaciones | Fase posterior |
| C3 | Cápsulas de conocimiento firmadas entre nodos | Fase posterior |
| C4 | Ajuste fino personal (LoRA) | Experimental en la LCE, sin veredicto |

Cada nivel lista sus requisitos y si esta computadora los cumple. **Tus fuentes** abre la carpeta de tus documentos personales; se leen, nunca se modifican.

### 9. Ajustes

El **Perfil**, arriba, decide cuánto ves: *Automático*, *Personalizado* o *Avanzado*. Cada cambio se valida y se guarda al instante, y se puede revertir.

| Pestaña | Contenido |
|---|---|
| Recomendado | Lo medido en esta computadora, los valores propuestos con sus razones, *Aplicar* y *Revertir* |
| General | Idioma, tema (oscuro o claro), movimiento reducido, carpeta de salida, el aviso de actualizaciones |
| Modelos | Servidor de modelos y dirección, modelo del chat, modelos por rol, ventana de contexto, presupuesto de razonamiento, límites de respuesta, descargas |
| Ollama | El servidor Ollama: estado, programa, aceleración y sus ajustes (longitud de contexto, Flash Attention, caché KV, …) con sugerencias, *Reiniciar* y el registro |
| Búsqueda en línea | Qué páginas de una búsqueda aprobada se leen, cuántas, pasajes por página, espera por página, robots.txt, fuentes abiertas (OpenAlex, Europe PMC), sitios de confianza |
| Enjambre | Modo por defecto, red local, respuestas por microtarea, plazos, compartir esta computadora, roles del nodo, admisión de pares |
| Privacidad | Nivel de privacidad (LOCAL, GLOBAL), supervisión (Manual, Automática), evidencia pública, pasajes a terceros |
| Herramientas | Servidores MCP y skills, con aprobación por llamada |
| Resultados | Formato de exportación, detalle del informe, guardar un informe por cada petición compartida |
| Permisos | Descubrimiento en la red local, descarga de modelos |
| Sistema | Comprobación del sistema con instalaciones consentidas, el entorno de código, la exportación de diagnóstico |

**Respuestas por microtarea.** El mínimo es cuántas réplicas salen desde el principio; dos o más muestran dónde discrepan los modelos, con un coste proporcional. El máximo incluye intentos extra para trabajadores lentos o fallidos.

**Las descargas** (Ajustes → Modelos) muestran tamaño y licencia y necesitan el permiso de descarga; el progreso se ve en la app y se puede cancelar.

**Aviso de actualizaciones** (Ajustes → General, apagado por defecto). Encendido, la app consulta la API pública de versiones de GitHub al arrancar y cada 24 h, y muestra un aviso con la versión nueva. No se envía nada que te identifique. **Descargar y verificar** guarda un archivo solo si su SHA-256 coincide con las sumas de la versión; nada se instala por ti.

### 10. Primer arranque: el entorno de código y la exportación de diagnóstico

**La receta de código se compila una vez.** La receta 5 (datos con código) corre en un Python WebAssembly que se compila una vez: unos 5 s y 3,3 GB de memoria en un Mac con Apple Silicon, unos 60 s en una máquina de 2 vCPU con 8 GB. Un aviso en el primer arranque ofrece **Preparar ahora** / **Más tarde**; la compilación corre en segundo plano y el chat sigue funcionando. Con menos de 4 GB libres no empieza sola; **Preparar de todos modos** la inicia tras un aviso (también `--prepare-sandbox --force`). El script aprobado corre con `/data`, de solo lectura, como directorio de trabajo, un `/tmp` escribible nuevo, sin red, y `/out` como única carpeta cuyos archivos se informan; los archivos que quedan tras un error se marcan como parciales.

**Exportación de diagnóstico.** **Ajustes → Sistema → Exportación de diagnóstico → Revisar y guardar…** escribe un JSON y un texto legible, que se muestran antes de guardar. Adjunta cualquiera de los dos a un informe de error. Contiene versiones, sistema, Python, clase de CPU/RAM/GPU, complementos, si Ollama responde y sus etiquetas de modelo, el estado del entorno de código, contadores P2P y de conectividad sin contenido, y los últimos códigos de error. Nunca contiene identificadores de nodo, claves, nombres, nombres de círculos o de miembros, direcciones, nombres de host, rutas bajo tu carpeta personal, nombres de proyectos, títulos de documentos, preguntas, respuestas, glosario, memoria, claves API ni el host del relé. En la terminal: `swarmbly-app doctor-export`.

### 11. Sin ventana (headless)

```bash
./launch.sh --headless                        # o: swarmbly-app headless
swarmbly-app config set swarm.worker_enabled true
swarmbly-app config set swarm.lan_enabled true
swarmbly-app config set model.model_name llama3.2:3b
```

Para una segunda computadora o una Raspberry Pi que solo presta cómputo. `swarmbly-app status` imprime la versión, el id del nodo y la carpeta de datos. Con la distribución, `./launch.sh --background` corre la App sin terminal y `./launch.sh --stop` la detiene.

### 12. Teclado y accesibilidad

Todo control se alcanza con el teclado y muestra un foco visible; *Saltar al contenido* es la primera parada del tabulador. *Movimiento reducido* (Ajustes → General, o la preferencia del sistema) apaga pulsos y animaciones. El tema es oscuro por defecto; hay un tema claro en Ajustes → General.
