# Volunteer guide · Guía para la persona voluntaria

**Language / Idioma:** [English](#english) · [Español](#español)

> **DRAFT — to be reviewed by the maintainer.** Updated for 3.6.0b1 (December 2026). · **BORRADOR — pendiente de revisión por el mantenedor.** Actualizada para la 3.6.0b1 (diciembre de 2026).

---

<a name="english"></a>

## English

### Welcome

Thank you for testing Swarmbly AI 3.6.0b1, the beta over the internet. It is beta software: keep backups, do not use it for anything urgent, and tell us what breaks. There is no telemetry; nothing is uploaded unless you choose to send it.

| You will | Time |
|---|---|
| 1. Install Swarmbly | 10–20 min (models download once) |
| 2. Join your circle from the owner's link | 2 min |
| 3. Send one test to the owner | 1 min |
| 4. Use it, and tell us what happened | as you like |

### Before you start

- A computer with **8 GB of RAM or more** and about 10 GB free; macOS 12+, Windows 10/11 or 64-bit Linux.
- The invitation from your circle owner: a **link**, a code or a QR image.
- Python 3.11 or newer. The Windows installer offers to install it; on macOS and Linux the installer says how if it is missing.

### 1. Install

1. Download the release files. If you want, verify them first ([`../INSTALL.md`](../INSTALL.md): checksums and Sigstore signature).
2. Run the installer for your system: `install.command` on macOS, `./install.sh` on Linux, `install.bat` on Windows. Choose **Quick install**; it explains everything before it starts.
3. The installer may prepare the code sandbox at the end: a one-time compile (about 5 s on an Apple-silicon Mac, about 60 s on a small Linux machine, about 3.3 GB of memory). With less memory free, the App offers it on first launch instead.
4. Start Swarmbly: double-click `launch.command` (macOS) or `launch.bat` (Windows), or `./launch.sh`. It starts Ollama if needed and opens the App in your browser.

macOS Gatekeeper or Windows SmartScreen may warn: the release files are not signed with Apple or Windows certificates yet. Do not turn off the system's security; see [`../releases/SIGNING.md`](../releases/SIGNING.md).

### 2. Join your circle

1. Open the owner's **invitation link** in the browser where Swarmbly runs. The **Join a circle** guide opens. (With a code: **Swarm → Trusted circles → Accept invitation**.)
2. **Step 1 · Model:** the guide only reads which models are installed; it never downloads anything.
3. **Step 2 · Circle:** **Send join request**. The owner has to approve it; the screen checks again by itself.
4. **Step 3 · Test:** **Send the test**. It carries no prompt, document or answer, and says how the owner was reached (directly or through the relay).
5. To lend your computer to the circle: **Swarm → Share this computer**. You choose the models, how many tasks at once, and to serve only when idle or plugged in.

**Swarm → Connectivity** shows how each member is reached and, when one is not, the reason. Copy that reason into a bug report.

### 3. What the relay sees

Your circle's relay may be run by your circle owner or, during the hosted beta, by the project. Your computer and the other member's run their own encrypted connection through it, so the relay forwards bytes it cannot read. It can see **metadata**: the circle and node identifiers, who pairs with whom, when, how many bytes, and IP addresses. It does **not** see your documents, prompts, answers, model files or keys. The operator keeps metadata logs for 7 days at most. Your circle owner also sees the membership list (node ids and display names).

Your documents never leave your computer unless you turn on **Document passages** for that circle (off by default).

### 4. If something fails

1. In the App: **Settings → System → Doctor export → Review and save…**. It shows exactly what the file contains (versions, system, counts and error codes; no names, addresses or documents).
2. For an install problem, also `swarmbly doctor` in a terminal and `install.log` in the folder where you installed Swarmbly; remove your user name and home-folder path from them.
3. Open a **beta bug** issue with the template and attach the files. If you prefer not to publish them, say so in the issue and wait for the maintainer.
4. Never attach documents, chats, prompts, answers, keys or invitations.

### 5. Leaving

- **Swarm → Trusted circles → Leave** removes the circle from your App.
- Ask the owner to revoke you; a new signed manifest then removes your node everywhere, the relay included.
- Uninstalling keeps your Swarmbly data unless you confirm its deletion.
- To withdraw from the beta, stop using it, leave the circle and ask the maintainer to close or redact your issue. See [`consent-and-privacy.md`](consent-and-privacy.md).

---

<a name="español"></a>

## Español

### Bienvenida

Gracias por probar Swarmbly AI 3.6.0b1, la beta por internet. Es software beta: mantén copias de seguridad, no lo uses para nada urgente y cuéntanos qué falla. No hay telemetría; no se sube nada salvo lo que tú decidas enviar.

| Vas a | Tiempo |
|---|---|
| 1. Instalar Swarmbly | 10–20 min (los modelos se descargan una vez) |
| 2. Unirte a tu círculo con el enlace del dueño | 2 min |
| 3. Enviar una prueba al dueño | 1 min |
| 4. Usarlo y contarnos qué pasó | lo que quieras |

### Antes de empezar

- Una computadora con **8 GB de RAM o más** y unos 10 GB libres; macOS 12+, Windows 10/11 o Linux de 64 bits.
- La invitación del dueño de tu círculo: un **enlace**, un código o una imagen QR.
- Python 3.11 o más. El instalador de Windows ofrece instalarlo; en macOS y Linux el instalador explica cómo si falta.

### 1. Instalar

1. Descarga los archivos de la versión. Si quieres, verifícalos antes ([`../INSTALL.md`](../INSTALL.md#español): sumas de comprobación y firma Sigstore).
2. Ejecuta el instalador de tu sistema: `install.command` en macOS, `./install.sh` en Linux, `install.bat` en Windows. Elige **Instalación rápida**; lo explica todo antes de empezar.
3. Al final, el instalador puede preparar el entorno de código: una compilación única (unos 5 s en un Mac con Apple Silicon, unos 60 s en una máquina Linux pequeña, unos 3,3 GB de memoria). Con menos memoria libre, la App lo ofrece en el primer arranque.
4. Abre Swarmbly: doble clic en `launch.command` (macOS) o `launch.bat` (Windows), o `./launch.sh`. Inicia Ollama si hace falta y abre la App en tu navegador.

Gatekeeper en macOS o SmartScreen en Windows pueden avisar: los archivos de la versión todavía no están firmados con certificados de Apple ni de Windows. No desactives la seguridad del sistema; ver [`../releases/SIGNING.md`](../releases/SIGNING.md).

### 2. Unirte a tu círculo

1. Abre el **enlace de invitación** del dueño en el navegador donde corre Swarmbly. Se abre la guía **Unirse a un círculo**. (Con un código: **Enjambre → Círculos de confianza → Aceptar invitación**.)
2. **Paso 1 · Modelo:** la guía solo lee qué modelos hay instalados; nunca descarga nada.
3. **Paso 2 · Círculo:** **Enviar solicitud**. El dueño tiene que aprobarla; la pantalla vuelve a comprobar sola.
4. **Paso 3 · Prueba:** **Enviar la prueba**. No lleva prompt, documento ni respuesta, y dice cómo se llegó al dueño (directamente o a través del relé).
5. Para prestar tu computadora al círculo: **Enjambre → Compartir esta computadora**. Eliges los modelos, cuántas tareas a la vez, y servir solo cuando esté libre o enchufada.

**Enjambre → Conectividad** muestra cómo se llega a cada miembro y, cuando no se llega, el motivo. Copia ese motivo en un informe de error.

### 3. Qué ve el relé

El relé de tu círculo puede operarlo el dueño del círculo o, durante la beta alojada, el proyecto. Tu computadora y la del otro miembro llevan su propia conexión cifrada a través de él, así que el relé reenvía bytes que no puede leer. Puede ver **metadatos**: identificadores del círculo y de los nodos, quién se empareja con quién, cuándo, cuántos bytes y direcciones IP. **No** ve tus documentos, prompts, respuestas, modelos ni claves. El operador guarda los registros de metadatos 7 días como máximo. El dueño del círculo también ve la lista de miembros (ids de nodo y nombres visibles).

Tus documentos nunca salen de tu computadora salvo que actives **Pasajes de documentos** para ese círculo (apagado por defecto).

### 4. Si algo falla

1. En la App: **Ajustes → Sistema → Exportación de diagnóstico → Revisar y guardar…**. Muestra exactamente lo que contiene el archivo (versiones, sistema, contadores y códigos de error; sin nombres, direcciones ni documentos).
2. Para un problema de instalación, añade `swarmbly doctor` en una terminal e `install.log` de la carpeta donde instalaste Swarmbly; quita de ellos tu nombre de usuario y la ruta de tu carpeta personal.
3. Abre un issue con la plantilla **beta bug** y adjunta los archivos. Si prefieres no publicarlos, dilo en el issue y espera al mantenedor.
4. Nunca adjuntes documentos, chats, prompts, respuestas, claves ni invitaciones.

### 5. Salir

- **Enjambre → Círculos de confianza → Salir** quita el círculo de tu App.
- Pide al dueño que te revoque; un nuevo manifiesto firmado retira entonces tu nodo en todas partes, también del relé.
- Desinstalar conserva tus datos de Swarmbly salvo que confirmes borrarlos.
- Para retirarte de la beta, deja de usarla, sal del círculo y pide al mantenedor que cierre o edite tu issue. Ver [`consent-and-privacy.md`](consent-and-privacy.md#español).
