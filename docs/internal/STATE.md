# State

**Last updated:** 2026-12-30

**Current objective:** the road to the public beta in eight stages ([ROADMAP](../ROADMAP.md#now-the-road-to-the-public-beta)). Stage 1 is done in App 0.10.0b4: nothing is sent before the person approves the exact text. Stage 2 is done (30 December): no local model recognises personal requests well enough, both divide well; so the model proposes the split and the person corrects it. Next, stage 3: one complete path, with the orchestrator in SwarmblyCore.

**Repositories**

| Repository | Local folder | Branch | Head |
|---|---|---|---|
| SwarmblyAI (umbrella) | `Swarmbly-AI_Clean` | `edge` (`main` = last release, 3.5.2) | see `git log` |
| SwarmblyApp | `SwarmblyApp` | `main` | 0.11.0b3, unreleased (see `git log`) |
| SwarmblyLCE | `LCE` | `main` | `25d4da5` (0.2.1 + packaging and README) |

**Last releases:** Swarmbly AI 3.5.2 and SwarmblyApp 0.8.2 (28 Nov; DOIs pending), SwarmblyLCE 0.2.1 (10.5281/zenodo.24330449).

**Since 3.5.2 (on `edge` and App `main`, unreleased):**

- the internet beta: relay enrolment codes, deploy kit, connectivity panel, update notice;
- the relay deployed on a Raspberry Pi;
- the chat reviews of 7–8 December: reasoning models, context window, Settings → Ollama, pages of an approved search read, open paper indexes, species lists from GBIF, live steps in the activity rail;
- the brand;
- the launcher (`launch.sh`) and `install.sh --update`;
- phase 0, consolidation (10 December): versions, SPDX licences, LCE mirror, docs index, clean-up;
- documentation brought up to 3.6.0b1 in one bilingual format, with new figures (sealed banks, relay animation), screenshots and demo (T14.4).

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

**Next action:** the maintainer pushes App `main`, LCE `main` and umbrella `edge`; then phase 1, the golden set (T15.1: 20–30 real conversations, two models, three repetitions) before any further behaviour change. Tasks: [TASKS.md](TASKS.md#tasks--360b1-and-the-four-phases); risks: [RISKS.md](RISKS.md).
