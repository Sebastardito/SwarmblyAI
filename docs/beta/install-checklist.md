# Install checklist · Lista de instalación

**Language / Idioma:** [English](#english) · [Español](#español)

> **DRAFT — to be reviewed by the maintainer.** This checklist is the only
> source for the ≥ 90 % install target. It has no telemetry and no personal
> data.
>
> **BORRADOR — pendiente de revisión por el mantenedor.** Esta lista es la
> única fuente para el objetivo de ≥ 90 % de instalaciones. No tiene telemetría
> ni datos personales.

---

<a name="english"></a>

## English

Copy the table for your system into the beta issue (or send it to the
maintainer). Keep the installer's step numbers: the screen shows
`[step/total]`. A success is enough; a failure needs the step number and the
error text, never a document or a chat.

### macOS

| Field | Value |
|---|---|
| macOS version | |
| Swarmbly release | `v` (for the beta: `v3.6.0b1`) |
| Python version found | |
| Outcome | success / failed |
| `./launch.sh` (or `launch.command`, `launch.bat`) opened the App | yes / no |
| Failed at step N | |
| Error shown (no personal data) | |
| Sandbox prepared at install? | yes / no / left to first launch |
| Doctor export attached? | yes / no |
| Date | |

### Linux

| Field | Value |
|---|---|
| Distribution and version | |
| Swarmbly release | `v` (for the beta: `v3.6.0b1`) |
| Python version found | |
| Outcome | success / failed |
| `./launch.sh` (or `launch.command`, `launch.bat`) opened the App | yes / no |
| Failed at step N | |
| Error shown (no personal data) | |
| Sandbox prepared at install? | yes / no / left to first launch |
| Doctor export attached? | yes / no |
| Date | |

### Windows

| Field | Value |
|---|---|
| Windows version | |
| Swarmbly release | `v` (for the beta: `v3.6.0b1`) |
| Python version found | |
| Outcome | success / failed |
| `./launch.sh` (or `launch.command`, `launch.bat`) opened the App | yes / no |
| Failed at step N | |
| Error shown (no personal data) | |
| Sandbox prepared at install? | yes / no / left to first launch |
| Doctor export attached? | yes / no |
| Date | |

### Counting the target

- Use only lists that volunteers chose to send.
- Success rate per OS = successes ÷ (successes + failures). The beta target is
  ≥ 90 % per OS, and overall.
- Do not count a failed attempt twice when the same volunteer retries; use the
  final outcome and note the retry in the issue.
- Never add names, e-mail addresses, home-folder paths or a machine serial
  number to the tally.

---

<a name="español"></a>

## Español

Copia la tabla de tu sistema en la incidencia de la beta (o envíala al
mantenedor). Conserva los números de paso del instalador: la pantalla muestra
`[paso/total]`. Un éxito es suficiente; un fallo necesita el número de paso y el
texto del error, nunca un documento ni una conversación.

### macOS

| Campo | Valor |
|---|---|
| Versión de macOS | |
| Versión de Swarmbly | `v` (para la beta: `v3.6.0b1`) |
| Versión de Python encontrada | |
| Resultado | correcta / falló |
| `./launch.sh` (o `launch.command`, `launch.bat`) abrió la App | sí / no |
| Falló en el paso N | |
| Error mostrado (sin datos personales) | |
| ¿Caja preparada al instalar? | sí / no / al primer arranque |
| ¿Informe del doctor adjunto? | sí / no |
| Fecha | |

### Linux

| Campo | Valor |
|---|---|
| Distribución y versión | |
| Versión de Swarmbly | `v` (para la beta: `v3.6.0b1`) |
| Versión de Python encontrada | |
| Resultado | correcta / falló |
| `./launch.sh` (o `launch.command`, `launch.bat`) abrió la App | sí / no |
| Falló en el paso N | |
| Error mostrado (sin datos personales) | |
| ¿Caja preparada al instalar? | sí / no / al primer arranque |
| ¿Informe del doctor adjunto? | sí / no |
| Fecha | |

### Windows

| Campo | Valor |
|---|---|
| Versión de Windows | |
| Versión de Swarmbly | `v` (para la beta: `v3.6.0b1`) |
| Versión de Python encontrada | |
| Resultado | correcta / falló |
| `./launch.sh` (o `launch.command`, `launch.bat`) abrió la App | sí / no |
| Falló en el paso N | |
| Error mostrado (sin datos personales) | |
| ¿Caja preparada al instalar? | sí / no / al primer arranque |
| ¿Informe del doctor adjunto? | sí / no |
| Fecha | |

### Cómo se cuenta el objetivo

- Usa solo las listas que las personas voluntarias decidieron enviar.
- Tasa de éxito por sistema = éxitos ÷ (éxitos + fallos). El objetivo de la
  beta es ≥ 90 % por sistema y en total.
- No cuentes dos veces un intento fallido si la misma persona reintenta; usa el
  resultado final y anota el reintento en la incidencia.
- No añadas nombres, correos, rutas de la carpeta personal ni números de serie
  del equipo al recuento.
