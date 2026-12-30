# Architecture · Arquitectura

**Language / Idioma:** [English](#english) · [Español](#español)

---

## English

### Since this page was written (December 2026)

The layers and the request flow below still hold. What was added on top, and where it is described:

| Added | Where |
|---|---|
| Destinations policy and privacy receipt (3.0.1), projects (3.1), roles and recipes (3.3), tools through one broker, MCP, skills, sandbox (3.4) | [App architecture](../SwarmblyApp/docs/ARCHITECTURE.md) |
| Trusted circles, the circle relay, node roles, teams, credits (3.5) | [internal/ARCH_3.5.md](internal/ARCH_3.5.md), [relay/README.md](../relay/README.md) |
| Internet beta: relay enrolment, connectivity panel, join guide, update notice (0.9) | [App user guide §6](../SwarmblyApp/docs/USER_GUIDE.md#6-trusted-circles), [relay hosting guide](../relay/deploy/HOSTING.md), [P2P testing, test C](../SwarmblyApp/docs/P2P_TESTING.md#5-test-c-two-networks-through-a-circle-relay) |
| Online search that reads approved pages, open paper indexes, species lists from GBIF, live steps (0.9) | [App user guide §3](../SwarmblyApp/docs/USER_GUIDE.md#3-searching-online), [App module map](../SwarmblyApp/docs/ARCHITECTURE.md#7-module-map-090b1) |
| The launcher and the installer | [INSTALL.md](INSTALL.md) |

Everyday use is still mostly local: 22 of the 25 conversations of the golden set are answered on the device. The distributed path is exercised by the test suites and the benchmark harness, and on 29 December 2026 it ran for the first time between two computers on different networks, through a circle's relay.

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="figures/relay_animated_dark.svg"><img alt="Animated diagram of a circle across the internet: the owner's signed manifest reaches the relay; an encrypted fragment goes from the owner through the relay to a member on another network and back; a non-member is refused." src="figures/relay_animated_light.svg" width="820"></picture></p>

### Layers

```mermaid
flowchart TB
  APP["SwarmblyApp<br/>interface, settings, storage, model backends (Ollama, OpenAI-compatible),<br/>peer-to-peer node, monitor, installers"]
  LCE["SwarmblyLCE<br/>sources, retrieval, glossary, governance (provenance, forgetting),<br/>style card Γ, signed capsules"]
  CORE["SwarmblyCore<br/>protocol and specification, reference implementation,<br/>measurement harness (V0), benchmark"]
  APP --> LCE
  APP --> CORE
  LCE -. "implements a context interface (planned)" .-> CORE
```

Each layer only knows the one below. The target, which the next releases move towards, is that SwarmblyCore holds the **orchestrator** (routing, planning, packing, scheduling, consensus, assembly, evidence providers, agents) and defines a context interface that SwarmblyLCE implements and SwarmblyApp wires in, so another client could use the core with another memory, or none.

**Where code lives today.** The production orchestrator grew inside SwarmblyApp (`swarmbly_app/engine/`, `swarmbly_app/p2p/`) while it was being measured; SwarmblyCore holds the protocol, the specification and the measurement harness, which by design (ADR-001) is not a production orchestrator. Retrieval over the user's sources (LCE C1) also lives in the app (`lce_adapter.py`). Both move to their layer module by module, with the app's full test suite passing at every step.

### A request, step by step

1. **Your yes.** In **Manual** supervision, the default, nothing goes to another person's computer until you have seen the exact text and approved it, in any language. **Automatic** shares without asking, if you choose it. With the default tier, LOCAL, no request goes to another computer in either. A list of words also keeps some personal requests at home, but it misses most of them ([App limitation 55](../SwarmblyApp/docs/LIMITATIONS.md)): it is an extra net, not the protection.
2. **Router and admission.** A request that splits into independent items with an operation per item ("for each…", classify, translate) becomes a batch; essays, rubrics and instructions do not.
3. **Local answer.** Retrieval over the user's sources (hybrid: keywords + local embeddings, glossary across languages), public facts looked up by name only, and a fusion template that keeps "my documents" apart from "public sources". A larger local model can write only the fused answers.
4. **Distributed answer.** Fragments with a shared contract (Γ) and per-item public evidence go once to volunteer nodes of different model families; per-item vote, selection of whole replicas for compositions, hedging and immediate local fallback.
5. **Assembly and report.** The answer is assembled locally; the monitor shows each stage, node and model, and what was sent.

### Privacy model

| What | Where it can go |
|---|---|
| Your documents and passages from them | Nowhere by default. A list job can attach passages for the members of a circle only with that circle's switch on, and you see them before they are sent |
| Your request | Nowhere, unless you choose tier GLOBAL and approve its exact text, or choose Automatic; then, parts of it to the computers you were shown |
| Public batch fragments | Computers of your circles, on your network or through the circle's relay (TLS 1.3 + Ed25519, signed results) |
| Public look-ups | Only names of the things asked about (Wikidata, Wikipedia, PubMed, your local SearXNG); a person's name only when you explicitly ask for a search (planned) |
| Conversation history | Nowhere: follow-ups are rewritten locally into a standalone request |

### Genomics vocabulary

| Assembly | Swarmbly |
|---|---|
| Read | A fragment answered by one node |
| Coverage | Replicas per fragment (k) |
| Overlap and consensus | Shared contract Γ, vote per item, whole-replica selection |
| Reference-guided assembly | The plan made before generation |
| Hierarchical (BAC-by-BAC) shotgun | SwarmblyAgents: sub-orchestrators that assemble a part each (planned) |

---

## Español

### Desde que se escribió esta página (diciembre de 2026)

Las capas y el recorrido de una petición siguen valiendo. Lo que se añadió encima, y dónde se describe:

| Añadido | Dónde |
|---|---|
| Política de destinos y recibo de privacidad (3.0.1), proyectos (3.1), papeles y recetas (3.3), herramientas por un único intermediario, MCP, skills, sandbox (3.4) | [Arquitectura de la App](../SwarmblyApp/docs/ARCHITECTURE.md) |
| Círculos de confianza, el relé del círculo, papeles de nodo, equipos, créditos (3.5) | [internal/ARCH_3.5.md](internal/ARCH_3.5.md), [relay/README.md](../relay/README.md) |
| Beta por internet: alta en el relé, panel de conectividad, guía para unirse, aviso de actualizaciones (0.9) | [Guía de la App §6](../SwarmblyApp/docs/USER_GUIDE.md#6-círculos-de-confianza), [guía de alojamiento del relé](../relay/deploy/HOSTING.md#español), [pruebas P2P, prueba C](../SwarmblyApp/docs/P2P_TESTING.md#5-prueba-c-dos-redes-a-través-del-relé-de-un-círculo) |
| Búsqueda en línea que lee las páginas aprobadas, índices abiertos de artículos, listas de especies desde GBIF, pasos en vivo (0.9) | [Guía de la App §3](../SwarmblyApp/docs/USER_GUIDE.md#3-buscar-en-línea), [mapa de módulos de la App](../SwarmblyApp/docs/ARCHITECTURE.md#mapa-de-módulos-090b1) |
| El lanzador y el instalador | [INSTALL.md](INSTALL.md#español) |

El uso diario todavía es sobre todo local: 22 de las 25 conversaciones del conjunto de oro se responden en el equipo. El camino distribuido lo ejercitan las pruebas y el arnés de medición, y el 29 de diciembre de 2026 funcionó por primera vez entre dos computadoras de redes distintas, por el relé de un círculo.

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="figures/relay_animated_dark.svg"><img alt="Animated diagram of a circle across the internet: the owner's signed manifest reaches the relay; an encrypted fragment goes from the owner through the relay to a member on another network and back; a non-member is refused." src="figures/relay_animated_light.svg" width="820"></picture></p>

### Capas

```mermaid
flowchart TB
  APP["SwarmblyApp<br/>interfaz, ajustes, almacenamiento, backends de modelos (Ollama, compatibles con OpenAI),<br/>nodo P2P, monitor, instaladores"]
  LCE["SwarmblyLCE<br/>fuentes, recuperación, glosario, gobierno (procedencia, olvido),<br/>tarjeta de estilo Γ, cápsulas firmadas"]
  CORE["SwarmblyCore<br/>protocolo y especificación, implementación de referencia,<br/>banco de medición (V0), benchmark"]
  APP --> LCE
  APP --> CORE
  LCE -. "implementa una interfaz de contexto (prevista)" .-> CORE
```

Cada capa solo conoce a la de abajo. El objetivo, hacia el que van las próximas versiones, es que SwarmblyCore contenga el **orquestador** (enrutar, planificar, empaquetar, programar, consenso, ensamblar, proveedores de evidencia, agentes) y defina una interfaz de contexto que SwarmblyLCE implemente y SwarmblyApp conecte. Así otro cliente podría usar el núcleo con otra memoria, o sin ninguna.

**Dónde vive hoy el código.** El orquestador de producción creció dentro de SwarmblyApp (`swarmbly_app/engine/`, `swarmbly_app/p2p/`) mientras se medía. SwarmblyCore contiene el protocolo, la especificación y el banco de medición, que por diseño (ADR-001) no es un orquestador de producción. La recuperación sobre las fuentes del usuario (LCE C1) también vive en la app (`lce_adapter.py`). Ambos se mudan a su capa módulo a módulo, y la suite completa de la app debe pasar en cada paso.

### Una petición, paso a paso

1. **Tu sí.** En supervisión **Manual**, la que viene puesta, nada va a la computadora de otra persona hasta que has visto el texto exacto y lo has aprobado, en cualquier idioma. **Automática** comparte sin preguntar, si la eliges. Con el nivel por defecto, LOCAL, ninguna petición va a otra computadora en ninguna de las dos. Una lista de palabras retiene además algunas peticiones personales, pero se le escapa la mayoría ([limitación 55 de la App](../SwarmblyApp/docs/LIMITATIONS.md)): es una red extra, no la protección.
2. **Enrutador y admisión.** Una petición que se divide en elementos independientes con una operación por elemento («para cada…», clasifica, traduce) se convierte en un lote; los ensayos, las rúbricas y las instrucciones no.
3. **Respuesta local.** Recuperación sobre las fuentes del usuario (híbrida: palabras clave + vectores locales, glosario entre idiomas), datos públicos consultados solo por nombre y una plantilla de fusión que separa «mis documentos» de «fuentes públicas». Un modelo local mayor puede redactar solo las respuestas fusionadas.
4. **Respuesta distribuida.** Fragmentos con un contrato compartido (Γ) y evidencia pública por elemento viajan una sola vez a nodos voluntarios de familias de modelos distintas; voto por elemento, selección de réplicas enteras en las composiciones, coberturas y respaldo local inmediato.
5. **Ensamblaje e informe.** La respuesta se ensambla en local; el monitor muestra cada etapa, nodo y modelo, y qué se envió.

### Modelo de privacidad

| Qué | Adónde puede ir |
|---|---|
| Tus documentos y sus pasajes | A ninguna parte por defecto. Un trabajo de lista puede adjuntar pasajes para los miembros de un círculo solo con el interruptor de ese círculo encendido, y los ves antes de que se envíen |
| Tu petición | A ninguna parte, salvo que elijas el nivel GLOBAL y apruebes su texto exacto, o elijas Automática; entonces, partes de ella a las computadoras que se te mostraron |
| Fragmentos de lotes públicos | Computadoras de tus círculos, en tu red o por el relé del círculo (TLS 1.3 + Ed25519, resultados firmados) |
| Consultas públicas | Solo nombres de lo que se pregunta (Wikidata, Wikipedia, PubMed, tu SearXNG local); el nombre de una persona solo cuando pides una búsqueda explícitamente (previsto) |
| Historial de la conversación | A ninguna parte: los seguimientos se reescriben en local como una petición autónoma |

### Vocabulario genómico

| Ensamblaje | Swarmbly |
|---|---|
| Lectura | Un fragmento respondido por un nodo |
| Cobertura | Réplicas por fragmento (k) |
| Solapamiento y consenso | Contrato compartido Γ, voto por elemento, selección de réplica entera |
| Ensamblaje guiado por referencia | El plan hecho antes de generar |
| Shotgun jerárquico (BAC por BAC) | SwarmblyAgents: suborquestadores que ensamblan una parte cada uno (previsto) |
