# Security policy · Política de seguridad

> **Updated for 3.6.0b1** (December 2026) · **[English](#english)** · **[Español](#español)**

---

## English

### Reporting a vulnerability

Report vulnerabilities **privately** through GitHub: *Security → Report a vulnerability* on this repository (<https://github.com/Sebastardito/SwarmblyAI/security/advisories/new>). Do not open a public issue for security problems. A problem in the App or in SwarmblyLCE can be reported here or in that component's repository.

Include what you found, how to reproduce it, the version and your system. The App's doctor export (Settings → System) contains nothing personal; `swarmbly doctor` checks an installation. You will get an acknowledgement within a week. Fixes are released as soon as they are ready, with credit if you want it.

### Supported versions

Swarmbly AI is a research prototype with a beta in preparation. Only the latest release on `main`, and the beta on `edge`, receive security fixes.

### What each part defends

| Part | Boundary | Defence |
|---|---|---|
| App | Local interface, peers, egress, web pages, tools, updates | See [SwarmblyApp/SECURITY.md](SwarmblyApp/SECURITY.md): Host/Origin/token/CSP, Ed25519 bound to TLS 1.3, circle admission, one egress gate with a receipt, approved queries, page text as data, approval per tool call, a sandbox without network, verified update files |
| Relay | Who may pair, what it can read, what it keeps | A signed challenge per node checked against the signed manifest; the nodes' TLS runs end to end through the splice; one-time enrolment codes stored only as hashes; no payload stored; per-member and push limits; a loopback-only health endpoint ([relay/README.md](relay/README.md)) |
| Installer and launcher | The system | Nothing outside the folder, the data folder and the shortcuts is changed; the system Python is never modified; both refuse to run as root; administrator steps are listed with their command, never run silently |
| Releases | Integrity of what is downloaded | SHA-256 checksums and Sigstore keyless signatures ([docs/releases/SIGNING.md](docs/releases/SIGNING.md), `scripts/verify_release.py`); Apple and Windows signing pending |

### Known gaps

Documented in [SwarmblyApp/docs/LIMITATIONS.md](SwarmblyApp/docs/LIMITATIONS.md) and in the [risk register](docs/internal/RISKS.md): no mutual TLS yet (a stolen node key can impersonate a member until revoked), no Layer-1 verification commitment, no sampled audit, consensus measures agreement rather than correctness, the relay operator sees metadata, a web page can still try to steer an answer, and installers are not signed with Apple or Windows certificates. Reports that sharpen these are welcome.

---

## Español

### Avisar de una vulnerabilidad

Avisa de las vulnerabilidades **en privado** desde GitHub: *Security → Report a vulnerability* en este repositorio (<https://github.com/Sebastardito/SwarmblyAI/security/advisories/new>). No abras un issue público para problemas de seguridad. Un problema de la App o de SwarmblyLCE puede avisarse aquí o en el repositorio de ese componente.

Incluye qué encontraste, cómo reproducirlo, la versión y tu sistema. La exportación de diagnóstico de la App (Ajustes → Sistema) no contiene nada personal; `swarmbly doctor` comprueba una instalación. Recibirás respuesta en menos de una semana. Las correcciones se publican en cuanto están listas, con crédito si lo quieres.

### Versiones con soporte

Swarmbly AI es un prototipo de investigación con una beta en preparación. Solo la última versión en `main`, y la beta en `edge`, reciben correcciones de seguridad.

### Qué defiende cada parte

| Parte | Frontera | Defensa |
|---|---|---|
| App | Interfaz local, pares, salida, páginas web, herramientas, actualizaciones | Ver [SwarmblyApp/SECURITY.md](SwarmblyApp/SECURITY.md#español): Host/Origin/token/CSP, Ed25519 ligado a TLS 1.3, admisión por círculo, una sola compuerta de salida con recibo, consultas aprobadas, texto de páginas como dato, aprobación por llamada a herramienta, un entorno aislado sin red, archivos de actualización verificados |
| Relé | Quién puede emparejarse, qué puede leer, qué guarda | Un desafío firmado por nodo, comprobado contra el manifiesto firmado; el TLS de los nodos va de punta a punta a través del empalme; códigos de alta de un solo uso guardados solo como hash; sin contenido guardado; límites por miembro y por envío; un punto de salud solo local ([relay/README.md](relay/README.md#español-resumen)) |
| Instalador y lanzador | El sistema | No se cambia nada fuera de la carpeta, la carpeta de datos y los accesos directos; nunca se modifica el Python del sistema; ambos se niegan a correr como root; los pasos de administrador se listan con su orden, nunca se ejecutan en silencio |
| Versiones publicadas | Integridad de lo que se descarga | Sumas SHA-256 y firmas Sigstore sin clave ([docs/releases/SIGNING.md](docs/releases/SIGNING.md), `scripts/verify_release.py`); la firma de Apple y de Windows está pendiente |

### Huecos conocidos

Documentados en [SwarmblyApp/docs/LIMITATIONS.md](SwarmblyApp/docs/LIMITATIONS.md#español) y en el [registro de riesgos](docs/internal/RISKS.md): todavía no hay TLS mutuo (una clave de nodo robada puede suplantar a un miembro hasta que se le revoque), no hay compromiso de verificación de la Capa 1 ni auditoría por muestreo, el consenso mide acuerdo y no exactitud, el operador del relé ve metadatos, una página web todavía puede intentar desviar una respuesta, y los instaladores no están firmados con certificados de Apple ni de Windows. Los avisos que precisen estos huecos son bienvenidos.
