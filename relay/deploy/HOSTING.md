# Hosting the beta relay · Alojar el relay de la beta

**Language / Idioma:** [English](#english) · [Español](#español)

---

## English

This is the operator guide for the one relay the project hosts for several
circles during the internet beta.  A circle owner can still run their own
relay; this guide is for the community instance.

### 1. Host

A small VPS is enough: **1 vCPU, 1 GB RAM, 10–20 GB disk**, a public IPv4
address and, if you want it, IPv6.  The relay keeps only signed manifests and
small in-memory counters; bandwidth, not CPU or disk, is the real cost.  For a
20–50 member beta one relay on a 1 Gbit/s VPS is comfortable.

Members connect **outbound** to the relay.  The only inbound port is the relay
port (8765/TCP by default; 443/TCP is possible if you configure it explicitly,
but then the relay owns that port — no TLS-terminating reverse proxy, because
the pin is over the relay's own certificate).

### 2. Prepare the host

```sh
# Debian/Ubuntu, as root
apt update && apt install -y docker.io docker-compose-plugin openssl
cd relay/deploy
sudo ./init.sh                 # data/, certificate, pin, directories
```

`init.sh` is idempotent: it creates `data/circles/`, `data/state/` and
`data/tls/`, keeps an existing certificate, prints the SHA-256 pin and the
address line an owner pastes into the App, and shows the `issue-code`
command.  The image runs as UID 10001; the script makes the bind mounts
writable for it when run as root.  If you run the script as an ordinary user,
set `RELAY_UID`/`RELAY_GID` in `.env` to that user's ids.

Start it:

```sh
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:8766/healthz || true   # from the host only
python -m relay.status --port 8766                # human summary
```

The compose file publishes only 8765/TCP.  Port 8766 (health) is bound to
loopback inside the container and is not published.  It reports uptime,
circles served, members connected and splices active, with short circle
prefixes only — never node ids or member lists.

For a systemd install instead of Docker, use `swarmbly-relay.service`; it
runs from `/opt/swarmbly-relay`, writes `circles/` and `state/` under
`/etc/swarmbly-relay`, and keeps `tls/` read-only.  Make the directories owned
by that service user, for example:
`sudo RELAY_UID=$(id -u swarmbly-relay) RELAY_GID=$(id -g swarmbly-relay) ./init.sh`.

### 3. Firewall

Allow SSH and the relay port only:

```sh
# ufw
ufw default deny incoming
ufw allow 22/tcp
ufw allow 8765/tcp
ufw enable

# nftables equivalent
nft add rule inet filter input tcp dport 8765 accept
```

Do **not** publish 8766 or the Docker API.  Keep the host's SSH access
restricted to your addresses or keys.  If the provider offers a cloud
firewall, apply the same one-port rule there as well.

### 4. One-time codes and circles

The operator issues one code per new circle; the code is printed **once** and
only its SHA-256 hash is stored:

```sh
docker compose exec relay python -m relay.admin \
  --state /etc/swarmbly-relay/state/operator-state.json \
  issue-code --label "Familia" --ttl 72h --max-members 20

docker compose exec relay python -m relay.admin \
  --state /etc/swarmbly-relay/state/operator-state.json list

docker compose exec relay python -m relay.admin \
  --state /etc/swarmbly-relay/state/operator-state.json revoke <id>
```

Give the owner the code together with the address and pin printed by
`init.sh`.  The owner's App presents the code with its first signed manifest
over the normal authenticated registration; the relay writes that manifest,
marks the code used and refuses any later attempt to create the circle from
the network.  After that only the owner's signed pushes change it (D-023).
If a code is lost, revoke it and issue another.

The relay also accepts a manually placed first manifest for compatibility:
put the owner-signed `*.json` in `data/circles/`.  This is the fallback; the
code flow avoids copying files per circle.

### 5. Updates, certificate rotation and backups

- **OS and Docker:** enable unattended security updates.  Rebuild/pull the
  relay image when the repository changes; `docker compose up -d --build`
  restarts it.  Pending pairs fail; nodes reconnect.
- **Certificate:** the certificate is self-signed and pinned in the signed
  manifest.  To rotate, create a new certificate, distribute a new manifest
  version with the new pin, then restart.  Keep the old certificate until the
  new manifest has reached every member.
- **Backups:** back up `data/circles/` (signed manifests) and
  `data/state/operator-state.json` (code hashes).  Both are small.  **Do not**
  back up `data/tls/key.pem` off the host unless the backup is encrypted: the
  key is the relay's only secret.  A restore is a directory copy plus a
  restart; there is no database.
- **Log retention:** D-023 asks for **7 days** of metadata logs.  With
  systemd, set `MaxRetentionSec=7day` in `journald.conf` or a logrotate rule;
  with Docker, the compose file rotates seven 10 MB files.  Never enable packet
  capture or debug logging of frames on a production relay.

### 6. What the operator can and cannot see

The operator **can** see metadata: connection times, source IP:port, circle
and node id prefixes, pair events, byte counts, close reasons, manifest
versions and member **counts**.  The relay needs these to authenticate and
limit members.

The operator **cannot** read task payloads, prompts, answers, documents,
member names, the member list, signatures or private keys.  The nodes run
their own TLS 1.3 session through the relay splice, so the relay forwards
ciphertext.  The operator can still infer traffic volume and timing, which is
why D-023 limits retention and the privacy notice names relay metadata.

Abuse handling: revoke the member in the App (the owner's push removes it at
once), or revoke a circle's code before it is used.  Per-source failed-code
attempts are rate-limited in memory; the global connection cap, per-member
splice cap and daily byte budget bound a flood.  There is no per-IP firewall
rule in the relay itself — add one at the provider if a source becomes
abusive.

### 7. Before announcing the beta

1. Confirm the external port scan sees only 22 and 8765 (or your chosen port).
2. From two different networks, run `bench/run_offlan.py` with the owner and
   member roles against this relay; confirm the report says `relay`, names
   the circle/member and lists the relay hop.
3. Confirm a non-member is refused.
4. Revoke a test member in the App and confirm both its registration and an
   open splice close at once.
5. Record the pin and the `issue-code`/`revoke` commands in the runbook.

---

### 8. A small host with two interfaces (Raspberry Pi, home router)

`relay/deploy/setup-host.sh` installs the relay as a systemd service on Debian or Raspberry Pi OS without Docker. The relay port answers only on the public interface (`PUBLIC_IF`, ethernet by default): an nftables table drops it on every other interface, and policy routing sends the replies out of the public interface even when the host's preferred default route is another interface (for example Wi-Fi kept for administration; with NetworkManager the script gives the public interface a higher route metric). Forward one TCP port on the router to the public interface's address and reserve that address in DHCP.

```bash
git clone --depth 1 -b edge https://github.com/Sebastardito/SwarmblyAI
cd SwarmblyAI
sudo PUBLIC_IF=eth0 RELAY_HOST=<public address or DNS name> ./relay/deploy/setup-host.sh
```

## Español

Esta es la guía del operador para el relay que el proyecto aloja para varios
círculos durante la beta en internet.  Un dueño de círculo puede seguir
alojando el suyo; esta guía es para la instancia comunitaria.

### 1. Host

Basta una VPS pequeña: **1 vCPU, 1 GB de RAM, 10–20 GB de disco**, una IPv4
pública y, si se quiere, IPv6.  El relay solo guarda manifiestos firmados y
contadores pequeños en memoria; el costo real es el ancho de banda, no la CPU
ni el disco.  Para una beta de 20–50 miembros, un relay en una VPS de 1 Gbit/s
es cómodo.

Los miembros se conectan **salientes** al relay.  El único puerto entrante es
el del relay (8765/TCP por defecto; 443/TCP es posible si se configura
explícitamente, pero entonces el relay es dueño de ese puerto: no hay proxy
inverso que termine TLS, porque el pin es sobre el certificado propio).

### 2. Preparar el host

```sh
# Debian/Ubuntu, como root
apt update && apt install -y docker.io docker-compose-plugin openssl
cd relay/deploy
sudo ./init.sh                 # data/, certificado, pin, directorios
```

`init.sh` es idempotente: crea `data/circles/`, `data/state/` y `data/tls/`,
conserva un certificado existente, imprime el pin SHA-256 y la línea de
dirección que el dueño pega en la App, y muestra el comando `issue-code`.  La
imagen corre como UID 10001; el script deja los montajes escribibles para ese
usuario cuando se ejecuta como root.  Si se ejecuta como usuario normal,
defina `RELAY_UID`/`RELAY_GID` en `.env` con sus ids.

Arrancar:

```sh
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:8766/healthz || true   # solo desde el host
python -m relay.status --port 8766                # resumen legible
```

El compose publica solo 8765/TCP.  El puerto 8766 (salud) escucha en loopback
dentro del contenedor y no se publica.  Informa tiempo activo, círculos
servidos, miembros conectados y empalmes activos, solo con prefijos cortos de
círculo: nunca ids de nodo ni listas de miembros.

Para una instalación con systemd en vez de Docker, use
`swarmbly-relay.service`; corre desde `/opt/swarmbly-relay`, escribe
`circles/` y `state/` bajo `/etc/swarmbly-relay`, y mantiene `tls/` de solo
lectura.  Deje los directorios a nombre del usuario del servicio, por ejemplo:
`sudo RELAY_UID=$(id -u swarmbly-relay) RELAY_GID=$(id -g swarmbly-relay) ./init.sh`.

### 3. Cortafuegos

Permitir solo SSH y el puerto del relay:

```sh
# ufw
ufw default deny incoming
ufw allow 22/tcp
ufw allow 8765/tcp
ufw enable

# equivalente con nftables
nft add rule inet filter input tcp dport 8765 accept
```

No publique 8766 ni la API de Docker.  Restrinja el SSH del host a sus
direcciones o claves.  Si el proveedor ofrece cortafuegos en la nube, aplique
allí la misma regla de un solo puerto.

### 4. Códigos de un solo uso y círculos

El operador emite un código por cada círculo nuevo; el código se imprime
**una vez** y solo se guarda su hash SHA-256:

```sh
docker compose exec relay python -m relay.admin \
  --state /etc/swarmbly-relay/state/operator-state.json \
  issue-code --label "Familia" --ttl 72h --max-members 20

docker compose exec relay python -m relay.admin \
  --state /etc/swarmbly-relay/state/operator-state.json list

docker compose exec relay python -m relay.admin \
  --state /etc/swarmbly-relay/state/operator-state.json revoke <id>
```

Entregue al dueño el código junto con la dirección y el pin que imprime
`init.sh`.  La App del dueño presenta el código con su primer manifiesto
firmado en el registro autenticado normal; el relay escribe ese manifiesto,
marca el código como usado y rechaza cualquier intento posterior de crear el
círculo desde la red.  Después, solo los empujes firmados del dueño lo cambian
(D-023).  Si se pierde un código, revóquelo y emita otro.

El relay también acepta el primer manifiesto colocado a mano por
compatibilidad: ponga el `*.json` firmado por el dueño en `data/circles/`.
Es el respaldo; el flujo con código evita copiar archivos por cada círculo.

### 5. Actualizaciones, rotación del certificado y copias

- **Sistema y Docker:** active actualizaciones de seguridad desatendidas.
  Reconstruya/actualice la imagen del relay cuando cambie el repositorio;
  `docker compose up -d --build` lo reinicia.  Los empalmes pendientes fallan;
  los nodos se reconectan.
- **Certificado:** es autofirmado y va fijado en el manifiesto firmado.  Para
  rotarlo, cree un certificado nuevo, distribuya una versión nueva del
  manifiesto con el pin nuevo y reinicie.  Conserve el certificado viejo hasta
  que el manifiesto nuevo llegue a todos los miembros.
- **Copias:** respalde `data/circles/` (manifiestos firmados) y
  `data/state/operator-state.json` (hashes de códigos).  Ambos son pequeños.
  **No** respalde `data/tls/key.pem` fuera del host salvo que la copia esté
  cifrada: la clave es el único secreto del relay.  Restaurar es copiar el
  directorio y reiniciar; no hay base de datos.
- **Retención de logs:** D-023 pide **7 días** de logs de metadatos.  Con
  systemd, configure `MaxRetentionSec=7day` en `journald.conf` o una regla de
  logrotate; con Docker, el compose rota siete archivos de 10 MB.  Nunca active
  captura de paquetes ni depuración de tramas en un relay de producción.

### 6. Qué puede y qué no puede ver el operador

El operador **puede** ver metadatos: horas de conexión, IP:puerto de origen,
prefijos de círculo y de nodo, eventos de emparejamiento, conteos de bytes,
motivos de cierre, versiones de manifiesto y **conteos** de miembros.  El relay
los necesita para autenticar y limitar miembros.

El operador **no puede** leer cargas de tareas, preguntas, respuestas,
documentos, nombres de miembros, la lista de miembros, firmas ni claves
privadas.  Los nodos ejecutan su propia sesión TLS 1.3 a través del empalme,
así que el relay reenvía cifrado.  Aun así puede inferir volumen y tiempos de
tráfico; por eso D-023 limita la retención y el aviso de privacidad nombra los
metadatos del relay.

Abuso: revoque al miembro en la App (el empuje del dueño lo elimina de
inmediato), o revoque el código de un círculo antes de que se use.  Los
intentos fallidos de código se limitan por origen en memoria; el tope global de
conexiones, el tope de empalmes por miembro y el presupuesto diario de bytes
acotan una inundación.  El relay no trae una regla de cortafuegos por IP: si
una fuente abusa, agréguela en el proveedor.

### 7. Antes de anunciar la beta

1. Confirme que el escaneo externo solo ve 22 y 8765 (o el puerto elegido).
2. Desde dos redes distintas, ejecute `bench/run_offlan.py` con los roles
   owner y member contra este relay; confirme que el informe dice `relay`,
   nombra el círculo/miembro y lista el salto del relay.
3. Confirme que un no miembro es rechazado.
4. Revoque un miembro de prueba en la App y confirme que su registro y un
   empalme abierto se cierran de inmediato.
5. Anote el pin y los comandos `issue-code`/`revoke` en el runbook.

### 8. Un equipo pequeño con dos interfaces (Raspberry Pi, router doméstico)

`relay/deploy/setup-host.sh` instala el relé como servicio de systemd en Debian o Raspberry Pi OS, sin Docker. El puerto del relé responde solo por la interfaz pública (`PUBLIC_IF`, ethernet por defecto): una tabla de nftables lo bloquea en cualquier otra interfaz, y el enrutamiento por origen saca las respuestas por la interfaz pública aunque la ruta preferida del equipo sea otra (por ejemplo el Wi-Fi reservado para administración; con NetworkManager el script le da a la interfaz pública una métrica mayor). En el router se reenvía un puerto TCP a la dirección de la interfaz pública, y esa dirección se reserva en el DHCP.
