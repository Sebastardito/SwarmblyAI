# State

**Last updated:** 2026-12-10

**Current objective:** consolidate and prepare the internet beta (App 0.9.0b1, distribution 3.6.0b1). The plan, in four phases, is in the audit of 10 December 2026 (project document `AUDITORIA_2026-12-10`): consolidate → a fixed evaluation set → the beta between real networks → the public beta.

**Repositories**

| Repository | Local folder | Branch | Head |
|---|---|---|---|
| SwarmblyAI (umbrella) | `Swarmbly-AI_Clean` | `edge` (`main` = last release, 3.5.2) | see `git log` |
| SwarmblyApp | `SwarmblyApp` | `main` | 0.9.0b1, unreleased |
| SwarmblyLCE | `LCE` | `main` | `acfd513` (0.2.1 + packaging) |

**Last releases:** Swarmbly AI 3.5.2 and SwarmblyApp 0.8.2 (28 Nov; DOIs pending), SwarmblyLCE 0.2.1 (10.5281/zenodo.24330449).

**Since 3.5.2 (on `edge` and App `main`, unreleased):**

- the internet beta: relay enrolment codes, deploy kit, connectivity panel, update notice;
- the relay deployed on a Raspberry Pi;
- the chat reviews of 7–8 December: reasoning models, context window, Settings → Ollama, pages of an approved search read, open paper indexes, species lists from GBIF, live steps in the activity rail;
- the brand;
- the launcher (`launch.sh`) and `install.sh --update`.

**Verified:** all suites pass on Python 3.13:

| Suite | Tests |
|---|---|
| Core | 1 775 |
| Agent | 89 |
| LCE | 125 |
| App | 1 331 |
| Umbrella + relay | 327 |

Nothing since 3.5.2 has been measured with real models on a fixed set.

**Blockers for the beta:**

- a circle between real machines on different networks (the relay is up; the test has not been run);
- a clean install verified on macOS (Python 3.12–3.14), Linux and Windows;
- the signing decision;
- user documentation for 0.9;
- a feedback channel.

**Next action:** the maintainer pushes App `main` and umbrella `edge`; then the fixed evaluation set (20–30 real conversations, two models, three repetitions) before any further behaviour change.
