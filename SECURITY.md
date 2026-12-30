# Security policy · Política de seguridad

> **Updated for 0.9.0** (December 2026) · **[English](#english)** · **[Español](#español)**

---

## English

### Reporting a vulnerability

Report vulnerabilities **privately** through GitHub: *Security → Report a vulnerability* on this repository (<https://github.com/Sebastardito/SwarmblyApp/security/advisories/new>). Do not open a public issue for security problems. For the relay or the installer, use the same form on [Swarmbly AI](https://github.com/Sebastardito/SwarmblyAI/security/advisories/new).

Include what you found, how to reproduce it, the version (`swarmbly-app status`) and your system. A doctor export (Settings → System) helps and contains nothing personal. You will get an acknowledgement within a week. Fixes are released as soon as they are ready, with credit if you want it.

### Supported versions

Swarmbly App is beta software. Only the latest release, and the beta in preparation on `main`, receive security fixes.

### What the App defends

| Boundary | Defence |
|---|---|
| Local interface (`127.0.0.1:8765`) against other web pages | Host allowlist (DNS rebinding), Origin checks on changes and WebSockets, a per-launch token, strict CSP, no framing |
| Peer identity | Ed25519 node keys; the handshake binds each identity to its TLS 1.3 certificate, so a man in the middle is detected |
| Who may receive work | Circle admission: a peer outside every signed, unexpired manifest is refused at the handshake and at the egress gate; revocation is checked for every task |
| Messages between nodes | Fresh nonces, a per-peer attempt-id window, frame size and peer caps, signed results checked before assembly |
| The circle relay | The relay's certificate is pinned (SHA-256, signed into the manifest); the nodes' own TLS runs end to end through the splice; an enrolment code stays on the owner's computer and is used once |
| What workers see | A micro-task and minimal context; never the session id or the complete request; in Manual supervision (the default) the person sees and approves the exact text before it leaves, in any language; in Automatic it leaves without being shown; the LOCAL tier sends no request to other computers; the automatic detection of sensitive text is only an extra net and misses most of it; document passages only with a per-circle switch |
| What leaves the computer | One egress gate for peers, model services, search, page reading, GBIF and the update check; every send is recorded in the answer's receipt |
| Public queries | You see and edit the exact text; names and terms marked private are removed in every form |
| Web pages | The reader never opens an address of this computer or the local network, caps size and time, obeys robots.txt, and gives page text to the model as data with an instruction not to follow it |
| Tools and code | MCP calls need approval per call (local tools may be approved per project); recipe 5 runs an approved script in a WebAssembly sandbox with no network, a read-only `/data` and `/out` as its only output |
| Untrusted text | Model, peer and page output rendered as text or escaped Markdown, never as HTML; remote images not loaded |
| Installs, downloads, updates | Known Python packages into the App's own environment; models only through Ollama after consent; an update file is saved only when its SHA-256 matches the release's checksums, and never run |

### Known gaps

Documented in [docs/LIMITATIONS.md](docs/LIMITATIONS.md): no mutual TLS yet (the TRUSTED tier is answered locally, and a stolen node key can impersonate a member until revoked), no Layer-1 verification commitment upstream, no sampled audit, consensus measures agreement rather than correctness, the relay operator sees metadata, and a web page can still try to steer an answer. Reports that sharpen these are welcome.

---

## Español

### Avisar de una vulnerabilidad

Avisa de las vulnerabilidades **en privado** desde GitHub: *Security → Report a vulnerability* en este repositorio (<https://github.com/Sebastardito/SwarmblyApp/security/advisories/new>). No abras un issue público para problemas de seguridad. Para el relé o el instalador, usa el mismo formulario en [Swarmbly AI](https://github.com/Sebastardito/SwarmblyAI/security/advisories/new).

Incluye qué encontraste, cómo reproducirlo, la versión (`swarmbly-app status`) y tu sistema. Una exportación de diagnóstico (Ajustes → Sistema) ayuda y no contiene nada personal. Recibirás respuesta en menos de una semana. Las correcciones se publican en cuanto están listas, con crédito si lo quieres.

### Versiones con soporte

Swarmbly App es software beta. Solo la última versión publicada, y la beta en preparación en `main`, reciben correcciones de seguridad.

### Qué defiende la App

| Frontera | Defensa |
|---|---|
| Interfaz local (`127.0.0.1:8765`) frente a otras páginas web | Lista de hosts permitidos (DNS rebinding), comprobación de Origin en cambios y WebSockets, un token por arranque, CSP estricta, sin marcos |
| Identidad de los pares | Claves Ed25519 por nodo; el saludo liga cada identidad a su certificado TLS 1.3, así se detecta un intermediario |
| Quién puede recibir trabajo | Admisión por círculo: un par fuera de todo manifiesto firmado y vigente se rechaza en el saludo y en la compuerta de salida; la revocación se comprueba en cada tarea |
| Mensajes entre nodos | Nonces nuevos, una ventana de ids de intento por par, límites de tamaño de trama y de pares, resultados firmados comprobados antes del ensamblaje |
| El relé del círculo | El certificado del relé está fijado (SHA-256, firmado en el manifiesto); el TLS propio de los nodos va de punta a punta a través del empalme; un código de alta se queda en la computadora del dueño y se usa una vez |
| Qué ven los trabajadores | Una microtarea y el contexto mínimo; nunca el id de sesión ni la petición completa; en supervisión Manual (la que viene puesta) la persona ve y aprueba el texto exacto antes de que salga, en cualquier idioma; en Automática sale sin mostrarse; el nivel LOCAL no envía ninguna petición a otras computadoras; la detección automática de texto sensible es solo una red extra y se le escapa la mayor parte; pasajes de documentos solo con un interruptor por círculo |
| Qué sale de la computadora | Una sola compuerta de salida para pares, servicios de modelos, búsqueda, lectura de páginas, GBIF y la comprobación de actualizaciones; cada envío queda en el recibo de la respuesta |
| Consultas públicas | Ves y editas el texto exacto; los nombres y términos marcados como privados se quitan en todas sus formas |
| Páginas web | El lector nunca abre una dirección de esta computadora ni de la red local, limita tamaño y tiempo, obedece robots.txt y entrega el texto al modelo como dato con la instrucción de no seguirlo |
| Herramientas y código | Las llamadas MCP piden aprobación por llamada (las herramientas locales pueden aprobarse por proyecto); la receta 5 corre un script aprobado en un entorno WebAssembly sin red, con `/data` de solo lectura y `/out` como única salida |
| Texto no confiable | Lo que escriben modelos, pares y páginas se muestra como texto o Markdown escapado, nunca como HTML; no se cargan imágenes remotas |
| Instalaciones, descargas, actualizaciones | Solo paquetes Python conocidos en el entorno propio de la App; modelos solo por Ollama y con consentimiento; un archivo de actualización se guarda solo si su SHA-256 coincide con las sumas de la versión, y nunca se ejecuta |

### Huecos conocidos

Documentados en [docs/LIMITATIONS.md](docs/LIMITATIONS.md#español): todavía no hay TLS mutuo (el nivel TRUSTED se responde localmente, y una clave de nodo robada puede suplantar a un miembro hasta que se le revoque), no hay compromiso de verificación de la Capa 1, no hay auditoría por muestreo, el consenso mide acuerdo y no exactitud, el operador del relé ve metadatos, y una página web todavía puede intentar desviar una respuesta. Los avisos que precisen estos huecos son bienvenidos.
