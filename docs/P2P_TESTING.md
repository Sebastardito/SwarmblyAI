# P2P testing · Pruebas P2P

Acceptance tests with real computers: two on one network, five on one network, and two on different networks through a circle's relay.

> **Updated for 0.9.0b1** (December 2026) · **[English](#english)** · **[Español](#español)** · What these tests do not cover: [section 6](#6-what-this-validates-and-what-it-does-not).

---

## English

> **Admission.** New installations admit peers only through a trusted circle (D-015). For tests A and B either create a circle and invite the other computers (USER_GUIDE, *Trusted circles*), or set `circle.admission_mode` to `own_devices` on every node. The demo scripts of section 0 set `own_devices` themselves.

| Test | Computers | Network | Time |
|---|---|---|---|
| [0. Rehearsal](#0-rehearsal-on-one-machine-1-minute) | 1 | loopback | 1 min |
| [A. Two computers](#2-test-a-two-computers) | 2 | same LAN | 10 min |
| [B. Five computers](#3-test-b-five-computers-1-client--4-workers) | 5 | same LAN | 20 min |
| [C. Two networks](#5-test-c-two-networks-through-a-circle-relay) | 2 + a relay | different networks | 30 min |

### 0. Rehearsal on one machine (1 minute)

```bash
.venv/bin/python scripts/two_nodes_demo.py --fake          # protocol path, no models
.venv/bin/python scripts/multi_node_demo.py --fake --workers llama3.2:3b qwen2.5:3b --k 2
```

`--fake` replaces the models with canned answers: it validates discovery, handshake, packets, scheduling, signatures and assembly, never model quality. Without `--fake` the demos use installed Ollama models; they never download anything. The relay has its own one-machine rehearsal: `python bench/run_offlan.py --loopback` in the Swarmbly AI checkout.

### 1. Preparation (every computer)

1. Install and check: the [Swarmbly AI installer](https://github.com/Sebastardito/SwarmblyAI/blob/main/docs/INSTALL.md), or `./launch.sh --setup-only` in this repository ([INSTALL.md](INSTALL.md)).
2. One model in Ollama: `ollama pull llama3.2:3b`, or download it from the App after allowing downloads.
3. Firewall: allow **TCP 9765** (P2P) and **UDP 5353** (mDNS). On macOS accept the *Local Network* and incoming-connections prompts the first time.
4. For tests A and B: the same network segment; guest Wi-Fi and "client isolation" block mDNS.

### 2. Test A: two computers

**Worker** (no window needed):

```bash
swarmbly-app config set swarm.worker_enabled true
swarmbly-app config set swarm.lan_enabled true
swarmbly-app config set model.model_name llama3.2:3b
./launch.sh --headless          # or: swarmbly-app headless
```

**Client:**

```bash
swarmbly-app config set swarm.lan_enabled true
swarmbly-app config set privacy.tier GLOBAL
swarmbly-app config set model.model_name gemma2:2b
./launch.sh                     # or: swarmbly-app
```

(`swarmbly-app` is in `.venv/bin/`.) The same can be done from the interface: *Local network* on, *Share this computer* on the worker, and Settings → Privacy → *Privacy tier* GLOBAL on the client. Within a few seconds the client's **Swarm** view shows the worker as *connected · authenticated · worker*. In Chat, mode **Swarm LAN**, send:

> Extract one key fact per item from the following list of five items: apples, bridges, comets, drums, electrons. List 5 bullet points, one per item, separately.

**Expected:** `executed: distributed`; VERIFICATION **partial** (signatures verified, Layer-1 not available); the worker's *tasks served* increases. Free prose is answered locally with the reason shown, which is correct.

### 3. Test B: five computers (1 client + 4 workers)

Give each worker a different family (`llama3.2:3b`, `qwen2.5:3b`, `phi3.5:3.8b`, `granite3.1-dense:2b`) and on the client set:

```bash
swarmbly-app config set swarm.k_min 2
swarmbly-app config set swarm.k_max 3
```

**Expected** in the Swarm view and *Explore processing*: 4 workers authenticated; every task's replicas come from **two different families**; CONSENSUS shows mean agreement and HIGH/MEDIUM/LOW units, read as *agreement, not accuracy*.

### 4. If discovery fails

Multicast may be blocked. Connect from the client with Swarm → *Connect by address*, or through the local API with the token of the data directory:

```bash
TOKEN=$(cat "$HOME/Library/Application Support/Swarmbly/api_token")   # macOS
curl -X POST http://127.0.0.1:8765/api/swarm/connect \
  -H "X-Swarmbly-Token: $TOKEN" -H 'Content-Type: application/json' \
  -d '{"host":"192.168.1.20","port":9765}'
```

### 5. Test C: two networks, through a circle relay

For two computers that are **not** on the same network (for example one at home and one on a phone's hotspot). The relay splices the two TLS streams: it sees who, when and how many bytes, never the content.

**1. The relay.** Set it up once on a host with a reachable TCP port (a small VPS, or a Raspberry Pi with the router forwarding the port), from the Swarmbly AI checkout. The [hosting guide](https://github.com/Sebastardito/SwarmblyAI/blob/main/relay/deploy/HOSTING.md) covers it end to end:

```bash
cd relay/deploy && sudo ./init.sh       # certificate, SHA-256 pin, the address line to paste
docker compose up -d --build            # or the systemd unit
python -m relay.admin issue-code --label "beta circle"   # one-time enrolment code, printed once
```

**2. The owner's App.** Create a circle (Swarm → Trusted circles). In its card, **Set relay…**: paste the line `relay://host:port#sha256=<pin>&code=<code>`, or type the address, the pin and the code. **Test and save…** checks TLS, the pin and the signed registration separately; save only after the test passes. The App signs a new manifest version with the relay and sends the code once with the first manifest. The card shows **registered** and the acknowledged version.

**3. The member's App** (on the other network). The owner sends the invitation link; the member opens it and follows *Join a circle*: check the model, send the join request, and, after the owner approves it, **Send the test**. The probe carries no content and reports how the owner was reached.

**4. A real task.** On the member, Chat mode **Swarm LAN**, send the five-item request of test A.

**Expected:**

| Where | What |
|---|---|
| Swarm → Peers | the owner's **Link** says *relayed* |
| Swarm → Connectivity | *relay*, a last handshake and a round-trip time |
| The answer | `executed: distributed` |
| *What left this computer* | a relay hop naming the relay host and saying it saw metadata only |

Direct addresses are always tried first; stop the relay and LAN peers keep working (the relayed member shows `relay_unreachable`). A **security warning** in place of *registered* means the certificate does not match the pin: stop, check the fingerprint on the relay host, and only then publish a new manifest version with the right pin.

**Measured report.** `python bench/run_offlan.py --role owner --relay HOST:PORT --pin <pin> --enrolment-code <code>` on the owner prints an invitation; `--role member --invite <code>` on the other computer joins. With `--app-url`, `--app-token` and `--app-data-dir` it drives the real Apps; it writes a JSON and a Markdown report with the connection path, handshake time, task latency, bytes and the relay hop, and no content.

### 6. What this validates, and what it does not

| | |
|---|---|
| ✅ | Discovery without IPs, the channel-bound handshake, capability exchange, parallel dispatch, signature checks, consensus, assembly, metadata; circle admission, the relay path, connectivity reasons |
| ⚠️ | Real latency, firewalls, multicast and home routers: the physical part, which only these tests show |
| ❌ | Hole punching and NAT traversal (not in 0.9: the relay is the off-LAN path); Layer-1 verification (no normative construction upstream); answer quality, which needs the fixed evaluation set |

---

## Español

> **Admisión.** Las instalaciones nuevas solo admiten pares a través de un círculo de confianza (D-015). Para las pruebas A y B, crea un círculo e invita a las otras computadoras (USER_GUIDE, *Círculos de confianza*), o pon `circle.admission_mode` en `own_devices` en cada nodo. Los guiones de demostración de la sección 0 ponen `own_devices` por su cuenta.

| Prueba | Computadoras | Red | Tiempo |
|---|---|---|---|
| [0. Ensayo](#0-ensayo-en-una-sola-máquina-1-minuto) | 1 | loopback | 1 min |
| [A. Dos computadoras](#2-prueba-a-dos-computadoras) | 2 | la misma LAN | 10 min |
| [B. Cinco computadoras](#3-prueba-b-cinco-computadoras-1-cliente--4-trabajadores) | 5 | la misma LAN | 20 min |
| [C. Dos redes](#5-prueba-c-dos-redes-a-través-del-relé-de-un-círculo) | 2 + un relé | redes distintas | 30 min |

### 0. Ensayo en una sola máquina (1 minuto)

```bash
.venv/bin/python scripts/two_nodes_demo.py --fake          # el camino del protocolo, sin modelos
.venv/bin/python scripts/multi_node_demo.py --fake --workers llama3.2:3b qwen2.5:3b --k 2
```

`--fake` sustituye los modelos por respuestas fijas: valida descubrimiento, saludo, paquetes, planificación, firmas y ensamblaje, nunca la calidad de los modelos. Sin `--fake`, las demostraciones usan los modelos instalados en Ollama; nunca descargan nada. El relé tiene su propio ensayo en una máquina: `python bench/run_offlan.py --loopback` en la copia de Swarmbly AI.

### 1. Preparación (cada computadora)

1. Instala y comprueba: el [instalador de Swarmbly AI](https://github.com/Sebastardito/SwarmblyAI/blob/main/docs/INSTALL.md), o `./launch.sh --setup-only` en este repositorio ([INSTALL.md](INSTALL.md)).
2. Un modelo en Ollama: `ollama pull llama3.2:3b`, o descárgalo desde la App después de permitir descargas.
3. Cortafuegos: permite **TCP 9765** (P2P) y **UDP 5353** (mDNS). En macOS acepta los avisos de *Red local* y de conexiones entrantes la primera vez.
4. Para las pruebas A y B: el mismo segmento de red; el Wi-Fi de invitados y el «aislamiento de clientes» bloquean mDNS.

### 2. Prueba A: dos computadoras

**Trabajador** (no hace falta ventana):

```bash
swarmbly-app config set swarm.worker_enabled true
swarmbly-app config set swarm.lan_enabled true
swarmbly-app config set model.model_name llama3.2:3b
./launch.sh --headless          # o: swarmbly-app headless
```

**Cliente:**

```bash
swarmbly-app config set swarm.lan_enabled true
swarmbly-app config set privacy.tier GLOBAL
swarmbly-app config set model.model_name gemma2:2b
./launch.sh                     # o: swarmbly-app
```

(`swarmbly-app` está en `.venv/bin/`.) Lo mismo se hace desde la interfaz: *Red local* encendida, *Compartir esta computadora* en el trabajador, y Ajustes → Privacidad → *Nivel de privacidad* GLOBAL en el cliente. En unos segundos, la vista **Enjambre** del cliente muestra al trabajador *conectado · autenticado · trabajador*. En el Chat, modo **Enjambre LAN**, envía:

> Extract one key fact per item from the following list of five items: apples, bridges, comets, drums, electrons. List 5 bullet points, one per item, separately.

**Esperado:** `executed: distributed`; VERIFICACIÓN **parcial** (firmas verificadas, Capa 1 no disponible); aumentan las *tareas servidas* del trabajador. La prosa libre se responde localmente con su motivo, y eso es lo correcto.

### 3. Prueba B: cinco computadoras (1 cliente + 4 trabajadores)

Da a cada trabajador una familia distinta (`llama3.2:3b`, `qwen2.5:3b`, `phi3.5:3.8b`, `granite3.1-dense:2b`) y en el cliente pon:

```bash
swarmbly-app config set swarm.k_min 2
swarmbly-app config set swarm.k_max 3
```

**Esperado** en la vista Enjambre y en *Explorar procesamiento*: 4 trabajadores autenticados; las réplicas de cada tarea vienen de **dos familias distintas**; CONSENSO muestra el acuerdo medio y unidades HIGH/MEDIUM/LOW, que se leen como *acuerdo, no exactitud*.

### 4. Si el descubrimiento falla

El multicast puede estar bloqueado. Conecta desde el cliente con Enjambre → *Conectar por dirección*, o con la API local y el token de la carpeta de datos:

```bash
TOKEN=$(cat "$HOME/Library/Application Support/Swarmbly/api_token")   # macOS
curl -X POST http://127.0.0.1:8765/api/swarm/connect \
  -H "X-Swarmbly-Token: $TOKEN" -H 'Content-Type: application/json' \
  -d '{"host":"192.168.1.20","port":9765}'
```

### 5. Prueba C: dos redes, a través del relé de un círculo

Para dos computadoras que **no** están en la misma red (por ejemplo, una en casa y otra conectada al punto de acceso de un teléfono). El relé empalma los dos flujos TLS: ve quién, cuándo y cuántos bytes, nunca el contenido.

**1. El relé.** Se prepara una vez en un host con un puerto TCP accesible (un VPS pequeño, o una Raspberry Pi con el puerto reenviado en el router), desde la copia de Swarmbly AI. La [guía de alojamiento](https://github.com/Sebastardito/SwarmblyAI/blob/main/relay/deploy/HOSTING.md) lo explica de principio a fin:

```bash
cd relay/deploy && sudo ./init.sh       # certificado, pin SHA-256, la línea de dirección para pegar
docker compose up -d --build            # o la unidad de systemd
python -m relay.admin issue-code --label "círculo beta"   # código de alta de un solo uso, se imprime una vez
```

**2. La App del dueño.** Crea un círculo (Enjambre → Círculos de confianza). En su tarjeta, **Configurar relay…**: pega la línea `relay://host:port#sha256=<pin>&code=<code>`, o escribe la dirección, el pin y el código. **Probar y guardar…** comprueba por separado el TLS, el pin y el registro firmado; guarda solo cuando la prueba pasa. La App firma una versión nueva del manifiesto con el relé y envía el código una vez con el primer manifiesto. La tarjeta muestra **registrado** y la versión confirmada.

**3. La App del miembro** (en la otra red). El dueño envía el enlace de invitación; el miembro lo abre y sigue *Unirse a un círculo*: comprobar el modelo, enviar la solicitud y, cuando el dueño la apruebe, **Enviar la prueba**. La sonda no lleva contenido y dice cómo se llegó al dueño.

**4. Una tarea real.** En el miembro, Chat en modo **Enjambre LAN**, envía la petición de cinco ítems de la prueba A.

**Esperado:**

| Dónde | Qué |
|---|---|
| Enjambre → Pares | el **Enlace** del dueño dice *por relay* |
| Enjambre → Conectividad | *relay*, un último saludo y un tiempo de ida y vuelta |
| La respuesta | `executed: distributed` |
| *Qué salió de esta computadora* | un salto por el relé que nombra el host y dice que solo vio metadatos |

Las direcciones directas siempre se prueban primero; detén el relé y los pares de la LAN siguen funcionando (el miembro por relé muestra `relay_unreachable`). Un **aviso de seguridad** en lugar de *registrado* significa que el certificado no coincide con el pin: detente, comprueba la huella en el host del relé y solo entonces publica una versión nueva del manifiesto con el pin correcto.

**Informe medido.** `python bench/run_offlan.py --role owner --relay HOST:PORT --pin <pin> --enrolment-code <code>` en el dueño imprime una invitación; `--role member --invite <code>` en la otra computadora se une. Con `--app-url`, `--app-token` y `--app-data-dir` maneja las Apps reales; escribe un informe JSON y Markdown con el camino de conexión, el tiempo de saludo, la latencia de las tareas, los bytes y el salto por el relé, sin contenido.

### 6. Qué valida esto, y qué no

| | |
|---|---|
| ✅ | Descubrimiento sin IP, saludo ligado al canal, intercambio de capacidades, despacho en paralelo, comprobación de firmas, consenso, ensamblaje, metadatos; admisión por círculo, el camino por el relé, los motivos de conectividad |
| ⚠️ | Latencia real, cortafuegos, multicast y routers domésticos: la parte física, que solo muestran estas pruebas |
| ❌ | Perforación de NAT (no está en la 0.9: el relé es el camino fuera de la LAN); verificación de la Capa 1 (sin construcción normativa); la calidad de las respuestas, que necesita el conjunto fijo de evaluación |
