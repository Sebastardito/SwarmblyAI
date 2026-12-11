# Contributing to Swarmbly App · Contribuir

Thank you for helping. · Gracias por ayudar.

> **Updated for 0.9.0b1** (December 2026) · **[English](#english)** · **[Español](#español)** · The distribution, the relay and SwarmblyCore take contributions in [Swarmbly AI](https://github.com/Sebastardito/SwarmblyAI/blob/main/CONTRIBUTING.md).

---

## English

### Set up

```bash
git clone https://github.com/Sebastardito/SwarmblyApp.git
cd SwarmblyApp
./launch.sh --setup-only --dev        # .venv + packages + pytest
.venv/bin/python -m pytest -W error::RuntimeWarning
```

The suite (about 1,300 tests) runs without models in a few minutes: real nodes talk over loopback (mDNS, TLS, handshake, scheduling, circles, relay) with canned backends, and fictitious data. To look at the interface with a simulated swarm: `.venv/bin/python scripts/ui_preview.py`.

### Ground rules

These keep the App honest; pull requests are reviewed against them.

| # | Rule | In practice |
|:-:|---|---|
| 1 | **Never present the simulated as real** | Canned answers, placeholders and estimates are labelled as such in the interface, reports and docs; a stage that did not run is *skipped*, not *completed* |
| 2 | **Every number carries its nature** | *measured*, *estimated* or *unknown* |
| 3 | **Reuse, don't copy** | Protocol logic lives in SwarmblyCore and SwarmblyLCE, installed as pinned packages; a protocol change is proposed upstream as a SWIP |
| 4 | **Privacy first** | Nothing leaves the device without permission and a tier that allows it; every send passes `egress.py` and appears in the receipt; packets never carry the session id or the complete request |
| 5 | **Never install or download silently** | Installs, model downloads and update files need consent showing what, where and how large |
| 6 | **Untrusted text stays text** | Anything from a model, a peer or a web page is rendered with `textContent` or escaped Markdown, never as HTML, and is never followed as an instruction |
| 7 | **Both languages** | Every interface string exists in `web/i18n/en.json` and `web/i18n/es.json` with the same keys; user documents are bilingual |
| 8 | **Fictitious data in tests** | No real people, organisations, sealed-bank material or conversation logs in tests, fixtures or docs |

### Layout

| Path | Contents |
|---|---|
| `swarmbly_app/engine/` | Plan admission, packets, scheduler, local model pool, orchestrator, public evidence |
| `swarmbly_app/p2p/` | Discovery (mDNS), transport (TLS), handshake, node manager, worker, circles, relay client, connectivity, credits |
| `swarmbly_app/tools/`, `sandbox/` | The tool broker, MCP, approvals; the recipe-5 WebAssembly sandbox |
| `swarmbly_app/inference/` | Model backends (Ollama, OpenAI-compatible, Anthropic) and reasoning text |
| `swarmbly_app/api/` | FastAPI app and the local security guard |
| `swarmbly_app/web/` | Interface: HTML, CSS and JavaScript without a build step |
| `swarmbly_app/*.py` | State, chat, recipes, search and page reading, projects, egress, updates, doctor export… ([module map](docs/ARCHITECTURE.md#7-module-map-090b1)) |
| `scripts/` | Launcher, demos, interface preview, brand |
| `tests/` | pytest suite |

### Pull requests

- One topic per pull request, with tests for behaviour changes.
- Sign off every commit (`git commit -s`, Developer Certificate of Origin); no CLA.
- Run the full suite with `-W error::RuntimeWarning` before pushing.
- For interface changes, attach a screenshot from `scripts/ui_preview.py` at desktop and phone width.
- Update `docs/CHANGELOG.md` and, if behaviour or limits change, `docs/LIMITATIONS.md` and `docs/USER_GUIDE.md`.

By contributing you agree that your contribution is licensed under AGPL-3.0-or-later, the licence of this project.

### Reporting bugs

Open an issue with your system, Python version, `./launch.sh --check` output and the doctor export (Settings → System), which contains nothing personal. For a problem with one answer, add the report from *Explore processing* at the *minimal* detail level if the conversation is private. Security issues go through [SECURITY.md](SECURITY.md), not public issues.

---

## Español

### Preparar el entorno

```bash
git clone https://github.com/Sebastardito/SwarmblyApp.git
cd SwarmblyApp
./launch.sh --setup-only --dev        # .venv + paquetes + pytest
.venv/bin/python -m pytest -W error::RuntimeWarning
```

Las pruebas (unas 1.300) corren sin modelos en unos minutos: nodos reales hablan por loopback (mDNS, TLS, saludo, planificación, círculos, relé) con respuestas simuladas y datos ficticios. Para ver la interfaz con un enjambre simulado: `.venv/bin/python scripts/ui_preview.py`.

### Reglas

Mantienen honesta a la App; los pull requests se revisan con ellas.

| # | Regla | En la práctica |
|:-:|---|---|
| 1 | **Nunca presentar lo simulado como real** | Las respuestas fijas, los rellenos y las estimaciones se marcan como tales en la interfaz, los informes y los documentos; una etapa que no corrió está *omitida*, no *completada* |
| 2 | **Cada número dice qué es** | *medido*, *estimado* o *desconocido* |
| 3 | **Reutilizar, no copiar** | La lógica del protocolo vive en SwarmblyCore y SwarmblyLCE, instalados como paquetes fijados; un cambio de protocolo se propone en origen como SWIP |
| 4 | **La privacidad primero** | Nada sale del dispositivo sin permiso y sin un nivel que lo permita; cada envío pasa por `egress.py` y aparece en el recibo; los paquetes nunca llevan el id de sesión ni la petición completa |
| 5 | **Nunca instalar ni descargar en silencio** | Instalaciones, modelos y archivos de actualización piden consentimiento mostrando qué, dónde y cuánto ocupa |
| 6 | **El texto no confiable sigue siendo texto** | Lo que llega de un modelo, un par o una página se muestra con `textContent` o Markdown escapado, nunca como HTML, y nunca se sigue como instrucción |
| 7 | **Los dos idiomas** | Cada texto de la interfaz existe en `web/i18n/en.json` y `web/i18n/es.json` con las mismas claves; los documentos de usuario son bilingües |
| 8 | **Datos ficticios en las pruebas** | Ninguna persona u organización real, material de bancos sellados ni registros de conversaciones en pruebas, datos de prueba o documentos |

### Estructura

| Ruta | Contenido |
|---|---|
| `swarmbly_app/engine/` | Admisión del plan, paquetes, planificador, modelos locales, orquestador, evidencia pública |
| `swarmbly_app/p2p/` | Descubrimiento (mDNS), transporte (TLS), saludo, gestor de nodo, trabajador, círculos, cliente del relé, conectividad, créditos |
| `swarmbly_app/tools/`, `sandbox/` | El intermediario de herramientas, MCP, aprobaciones; el entorno WebAssembly de la receta 5 |
| `swarmbly_app/inference/` | Servidores de modelos (Ollama, compatible con OpenAI, Anthropic) y texto de razonamiento |
| `swarmbly_app/api/` | La aplicación FastAPI y la guardia de seguridad local |
| `swarmbly_app/web/` | Interfaz: HTML, CSS y JavaScript sin paso de compilación |
| `swarmbly_app/*.py` | Estado, chat, recetas, búsqueda y lectura de páginas, proyectos, salida, actualizaciones, diagnóstico… ([mapa de módulos](docs/ARCHITECTURE.md#mapa-de-módulos-090b1)) |
| `scripts/` | Lanzador, demostraciones, vista previa de la interfaz, marca |
| `tests/` | Pruebas con pytest |

### Pull requests

- Un tema por pull request, con pruebas para los cambios de comportamiento.
- Firma cada commit (`git commit -s`, Developer Certificate of Origin); no hay CLA.
- Corre todas las pruebas con `-W error::RuntimeWarning` antes de subir.
- Si cambia la interfaz, adjunta una captura de `scripts/ui_preview.py` en ancho de escritorio y de teléfono.
- Actualiza `docs/CHANGELOG.md` y, si cambian el comportamiento o los límites, `docs/LIMITATIONS.md` y `docs/USER_GUIDE.md`.

Al contribuir aceptas que tu contribución se licencia bajo AGPL-3.0-or-later, la licencia de este proyecto.

### Avisar de errores

Abre un issue con tu sistema, la versión de Python, la salida de `./launch.sh --check` y la exportación de diagnóstico (Ajustes → Sistema), que no contiene nada personal. Para un problema con una respuesta, añade el informe de *Explorar procesamiento* con el detalle *mínimo* si la conversación es privada. Los problemas de seguridad van por [SECURITY.md](SECURITY.md#español), no por issues públicos.
