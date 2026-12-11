# SWIPs — Swarmbly Improvement Proposals

A SWIP is how a change to the wire protocol, the assembly algorithm, the
verification scheme or the governance rules gets argued before it gets built.
The process — when a SWIP is required, the review periods, and what a proposal
must contain — is in [`../CONTRIBUTING.md`](../CONTRIBUTING.md).

Files are named `SWIP-XXXX-short-title.md`, where `XXXX` is the zero-padded
number of the discussion issue that preceded the proposal. Open the issue first
(the [SWIP issue template](../../.github/ISSUE_TEMPLATE/swip.md)); a proposal with
no prior discussion is usually a proposal for something already ruled out.

One SWIP per pull request, with no implementation in the same diff, so the
design can be argued without the code in the way.

### Proposals so far · Propuestas hasta ahora

| SWIP | Where | State · Estado |
|---|---|---|
| [SWIP-0001: first-mention position instrument](SWIP-0001-instrumento-posicion-primera-mencion.md) | SwarmblyCore | Draft (2026-09-28) · Borrador |
| SWIP-XXXX: local cognitive extension | [SwarmblyLCE `swips/`](https://github.com/Sebastardito/SwarmblyLCE/tree/main/swips) | revision 3, validation status in the file · revisión 3, estado de validación en el archivo |
| Draft: model-family hint (`constraints.model_family`) | [SwarmblyApp `docs/history/`](../../SwarmblyApp/docs/history/SWIP-DRAFT-model-family-hint.md) | used by the App as a MINOR-safe extension; not yet opened as an issue · usado por la App como extensión compatible MINOR; aún sin issue |

---

*Una SWIP es la forma de discutir un cambio al protocolo, al algoritmo de
ensamblaje, al esquema de verificación o a las reglas de gobernanza antes de
construirlo. El proceso está en `../CONTRIBUTING.md`. Los archivos se nombran
`SWIP-XXXX-titulo-corto.md`, donde `XXXX` es el número del issue de discusión
previo, rellenado con ceros. Una SWIP por pull request, sin implementación en el
mismo diff.*
