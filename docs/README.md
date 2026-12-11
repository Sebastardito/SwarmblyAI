# Documentation · Documentación

> **Updated for 3.6.0b1** (December 2026) · **[English](#english)** · **[Español](#español)** · Every document here is bilingual unless marked *(EN)*; research records keep a file per language.

---

## English

### Where to start

| You are… | Start with | Then |
|---|---|---|
| Curious about the idea | [The idea in one minute](../README.md#the-idea-in-one-minute) | [One-pager](../SwarmblyCore/docs/ONEPAGER_EN.md) · [Plain-language version](../SwarmblyCore/docs/DIVULGACION_EN.md) |
| Installing it | [INSTALL.md](INSTALL.md): install, start (`./launch.sh`), update (`./install.sh --update`), uninstall | [User guide](../SwarmblyApp/docs/USER_GUIDE.md) · [Limitations](../SwarmblyApp/docs/LIMITATIONS.md) · [Docker](DOCKER.md) |
| A beta volunteer | [Volunteer guide](beta/volunteer-guide.md) | [Beta kit](beta/README.md): consent and privacy, install checklist, feedback |
| Running a relay for a circle | [Relay hosting guide](../relay/deploy/HOSTING.md) | [Relay](../relay/README.md) *(EN)* · [P2P testing, test C](../SwarmblyApp/docs/P2P_TESTING.md#5-test-c-two-networks-through-a-circle-relay) |
| A developer | [ARCHITECTURE.md](ARCHITECTURE.md) | [App architecture and module map](../SwarmblyApp/docs/ARCHITECTURE.md) · [Components and versions](COMPONENTS.md) · [Contributing](../CONTRIBUTING.md) · [Security](../SECURITY.md) |
| Checking the evidence | [The evidence, in figures](../README.md#the-evidence-in-figures) | [SwarmblyCore research index](../SwarmblyCore/docs/STATUS.md) · [LCE results](../SwarmblyLCE/docs/STATUS.md) · [Benchmark harness](../bench/README.md) |

### All documents

| Area | Documents |
|---|---|
| **Using Swarmbly** | [INSTALL.md](INSTALL.md) · [DOCKER.md](DOCKER.md) · App: [user guide](../SwarmblyApp/docs/USER_GUIDE.md), [limitations](../SwarmblyApp/docs/LIMITATIONS.md), [installation of the App alone](../SwarmblyApp/docs/INSTALL.md), [P2P testing](../SwarmblyApp/docs/P2P_TESTING.md) |
| **Beta** | [beta/](beta/README.md): [volunteer guide](beta/volunteer-guide.md), [consent and privacy](beta/consent-and-privacy.md), [install checklist](beta/install-checklist.md), [feedback form](beta/feedback-form.md) |
| **How it is built** | [ARCHITECTURE.md](ARCHITECTURE.md) · [App architecture](../SwarmblyApp/docs/ARCHITECTURE.md) · [COMPONENTS.md](COMPONENTS.md) · [relay](../relay/README.md) · [agent runtime](../SwarmblyCore/agent/README.md) · [LCE](../SwarmblyLCE/README.md) |
| **Releases** | [releases/](releases/): notes of every version and [how artifacts are signed](releases/SIGNING.md) · [CHANGELOG](../CHANGELOG.md) · [App changelog](../SwarmblyApp/docs/CHANGELOG.md) |
| **Research** | SwarmblyCore: [README](../SwarmblyCore/README.md), [index of every result and whitepaper](../SwarmblyCore/docs/STATUS.md), [specification](../SwarmblyCore/docs/SPEC_EN.md) · SwarmblyLCE: [README](../SwarmblyLCE/README.md), [index](../SwarmblyLCE/docs/STATUS.md) · [benchmark harness](../bench/README.md) |
| **Where it is going** | [ROADMAP.md](ROADMAP.md): four phases to the public beta, history, decisions |
| **Project** | [GOVERNANCE.md](../GOVERNANCE.md) · [TRADEMARK.md](../TRADEMARK.md) · [CONTRIBUTING.md](../CONTRIBUTING.md) · [SECURITY.md](../SECURITY.md) · [brand](../SwarmblyApp/docs/brand/README.md) |
| **How the work is run** *(EN)* | [internal/](internal/README.md): [state](internal/STATE.md), [tasks](internal/TASKS.md), [decisions](internal/DECISIONS.md), [risks](internal/RISKS.md), architecture notes and design spikes |

### Figures and animations

| | Figure | Used in |
|---|---|---|
| Animation | [How a request is fragmented](figures/flow_animated_light.svg) | README |
| Animation | [A circle across the internet](figures/relay_animated_light.svg) | README, ARCHITECTURE, relay, plain-language version |
| Chart | [Public evidence fixes what small models do not know](figures/evidence_effect_light.svg) | README |
| Chart | [Answers from one person's own documents](figures/local_answers_light.svg) | README |
| Chart | [Replicas needed for coverage (simulation)](figures/coverage_simulation_light.svg) | README |
| Chart | [Sealed banks, every release measured once](figures/sealed_banks_light.svg) | README, ROADMAP, benchmark harness |
| Screens | [img/](img/): chat, swarm, circles, online search, Settings → Ollama, memory, how an answer was made, an animated demo | README, App README |

All charts come in a light and a dark version and are drawn from published records by [`scripts/readme_figures.py`](../scripts/readme_figures.py); the screens come from the App's preview mode with a simulated swarm.

---

## Español

### Por dónde empezar

| Eres… | Empieza por | Después |
|---|---|---|
| Curioso por la idea | [La idea en un minuto](../README.md#la-idea-en-un-minuto) | [Resumen de una página](../SwarmblyCore/docs/ONEPAGER_ES.md) · [Versión divulgativa](../SwarmblyCore/docs/DIVULGACION_ES.md) |
| Quien instala | [INSTALL.md](INSTALL.md#español): instalar, abrir (`./launch.sh`), actualizar (`./install.sh --update`), desinstalar | [Guía de uso](../SwarmblyApp/docs/USER_GUIDE.md#español) · [Limitaciones](../SwarmblyApp/docs/LIMITATIONS.md#español) · [Docker](DOCKER.md) |
| Voluntario de la beta | [Guía para la persona voluntaria](beta/volunteer-guide.md#español) | [Kit de la beta](beta/README.md): consentimiento y privacidad, lista de instalación, comentarios |
| Quien opera un relé para un círculo | [Guía de alojamiento del relé](../relay/deploy/HOSTING.md#español) | [Relé (resumen)](../relay/README.md#español-resumen) · [Pruebas P2P, prueba C](../SwarmblyApp/docs/P2P_TESTING.md#5-prueba-c-dos-redes-a-través-del-relé-de-un-círculo) |
| Quien desarrolla | [ARCHITECTURE.md](ARCHITECTURE.md#español) | [Arquitectura y mapa de módulos de la App](../SwarmblyApp/docs/ARCHITECTURE.md#español) · [Componentes y versiones](COMPONENTS.md#español) · [Contribuir](../CONTRIBUTING.md#español) · [Seguridad](../SECURITY.md#español) |
| Quien revisa la evidencia | [La evidencia, en figuras](../README.md#la-evidencia-en-figuras) | [Índice de investigación de SwarmblyCore](../SwarmblyCore/docs/STATUS.md) · [Resultados de LCE](../SwarmblyLCE/docs/STATUS.md) · [Arnés de medición](../bench/README.md#español) |

### Todos los documentos

| Área | Documentos |
|---|---|
| **Usar Swarmbly** | [INSTALL.md](INSTALL.md#español) · [DOCKER.md](DOCKER.md) · App: [guía de uso](../SwarmblyApp/docs/USER_GUIDE.md#español), [limitaciones](../SwarmblyApp/docs/LIMITATIONS.md#español), [instalar solo la App](../SwarmblyApp/docs/INSTALL.md), [pruebas P2P](../SwarmblyApp/docs/P2P_TESTING.md#español) |
| **Beta** | [beta/](beta/README.md): [guía para la persona voluntaria](beta/volunteer-guide.md#español), [consentimiento y privacidad](beta/consent-and-privacy.md), [lista de instalación](beta/install-checklist.md), [formulario de comentarios](beta/feedback-form.md) |
| **Cómo está hecho** | [ARCHITECTURE.md](ARCHITECTURE.md#español) · [Arquitectura de la App](../SwarmblyApp/docs/ARCHITECTURE.md#español) · [COMPONENTS.md](COMPONENTS.md#español) · [relé](../relay/README.md#español-resumen) · [runtime de agentes](../SwarmblyCore/agent/README.md) · [LCE](../SwarmblyLCE/README.md) |
| **Versiones** | [releases/](releases/): notas de cada versión y [cómo se firman los artefactos](releases/SIGNING.md) · [CHANGELOG](../CHANGELOG.md) · [changelog de la App](../SwarmblyApp/docs/CHANGELOG.md) |
| **Investigación** | SwarmblyCore: [README](../SwarmblyCore/README.md#español), [índice de cada resultado y whitepaper](../SwarmblyCore/docs/STATUS.md), [especificación](../SwarmblyCore/docs/SPEC_ES.md) · SwarmblyLCE: [README](../SwarmblyLCE/README.md), [índice](../SwarmblyLCE/docs/STATUS.md) · [arnés de medición](../bench/README.md#español) |
| **Hacia dónde va** | [ROADMAP.md](ROADMAP.md#español): cuatro fases hasta la beta pública, historia, decisiones |
| **Proyecto** | [GOVERNANCE.md](../GOVERNANCE.md) · [TRADEMARK.md](../TRADEMARK.md) · [CONTRIBUTING.md](../CONTRIBUTING.md#español) · [SECURITY.md](../SECURITY.md#español) · [marca](../SwarmblyApp/docs/brand/README.md) |
| **Cómo se lleva el trabajo** *(EN)* | [internal/](internal/README.md): [estado](internal/STATE.md), [tareas](internal/TASKS.md), [decisiones](internal/DECISIONS.md), [riesgos](internal/RISKS.md), notas de arquitectura y estudios de diseño |

### Figuras y animaciones

| | Figura | Dónde se usa |
|---|---|---|
| Animación | [Cómo se fragmenta una petición](figures/flow_animated_light.svg) | README |
| Animación | [Un círculo por internet](figures/relay_animated_light.svg) | README, ARCHITECTURE, relé, versión divulgativa |
| Gráfico | [La evidencia pública corrige lo que los modelos pequeños no saben](figures/evidence_effect_light.svg) | README |
| Gráfico | [Respuestas desde los documentos de una persona](figures/local_answers_light.svg) | README |
| Gráfico | [Réplicas necesarias para la cobertura (simulación)](figures/coverage_simulation_light.svg) | README |
| Gráfico | [Bancos sellados, cada versión medida una vez](figures/sealed_banks_light.svg) | README, ROADMAP, arnés de medición |
| Pantallas | [img/](img/): chat, enjambre, círculos, búsqueda en línea, Ajustes → Ollama, memoria, cómo se hizo una respuesta, una demostración animada | README, README de la App |

Todos los gráficos tienen versión clara y oscura y se dibujan a partir de registros publicados con [`scripts/readme_figures.py`](../scripts/readme_figures.py); las pantallas vienen del modo de vista previa de la App con un enjambre simulado. Las figuras están en inglés.
