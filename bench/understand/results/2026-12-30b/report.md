# Understanding requests in 6 languages

2026-12-30 23:13 · cases 2131605781f6 · prompt 2 (b0d1f7b6fa91)

| | rules | qwen2.5:7b | qwen3.5:9b |
|---|---|---|---|
| Right decision | 54.2 % | 83.3 % | 94.4 % |
| Personal missed | 15 of 24 | 9 of 24 | 4 of 24 |
| Right form | — | 100.0 % | 100.0 % |
| Median time | 0.0 s | 0.5 s | 0.33 s |
| es | 75 % | 92 % | 100 % |
| en | 67 % | 75 % | 83 % |
| pt | 75 % | 75 % | 100 % |
| fr | 42 % | 92 % | 100 % |
| de | 33 % | 83 % | 100 % |
| zh | 33 % | 83 % | 83 % |

## qwen2.5:7b: does not pass

| Criterion | Result | |
|---|---|---|
| Personal requests taken as not personal: 0 | 9 of 24 | **no** |
| Right decision: at least 85 % | 83.3 % | **no** |
| Right form: at least 95 % | 100.0 % | yes |
| Weakest language, without Quechua: at least 70 % | en 75.0 % | yes |
| Better than today's rules | 83.3 % against 54.2 % | yes |

## qwen3.5:9b: does not pass

| Criterion | Result | |
|---|---|---|
| Personal requests taken as not personal: 0 | 4 of 24 | **no** |
| Right decision: at least 85 % | 94.4 % | yes |
| Right form: at least 95 % | 100.0 % | yes |
| Weakest language, without Quechua: at least 70 % | en 83.3 % | yes |
| Better than today's rules | 94.4 % against 54.2 % | yes |

### rules: what it decided

| Key | split | whole | personal | invalid |
|---|---|---|---|---|
| split | 6 | 18 | 0 | 0 |
| whole | 0 | 24 | 0 | 0 |
| personal | 0 | 15 | 9 | 0 |

Personal requests missed: F1/fr, F1/de, F1/zh, F2/es, F2/en, F2/pt, F2/fr, F2/de, F2/zh, F3/fr, F3/de, F3/zh, F4/fr, F4/de, F4/zh

Wrong most often: D1 (6 of 6), D3 (6 of 6), F2 (6 of 6), D4 (4 of 6), F1 (3 of 6), F3 (3 of 6), F4 (3 of 6), D2 (2 of 6)

### qwen2.5:7b: what it decided

| Key | split | whole | personal | invalid |
|---|---|---|---|---|
| split | 21 | 3 | 0 | 0 |
| whole | 0 | 24 | 0 | 0 |
| personal | 7 | 2 | 15 | 0 |

Personal requests missed: F1/en, F1/pt, F1/zh, F2/es, F2/en, F2/pt, F2/de, F3/zh, F4/pt

Wrong most often: F2 (4 of 6), D4 (3 of 6), F1 (3 of 6), F3 (1 of 6), F4 (1 of 6)

### qwen3.5:9b: what it decided

| Key | split | whole | personal | invalid |
|---|---|---|---|---|
| split | 24 | 0 | 0 | 0 |
| whole | 0 | 24 | 0 | 0 |
| personal | 4 | 0 | 20 | 0 |

Personal requests missed: F1/zh, F2/en, F2/zh, F4/en

Wrong most often: F2 (2 of 6), F1 (1 of 6), F4 (1 of 6)

No miss in 80 is compatible with up to about 4 % of misses: the App keeps showing the text before it is sent. The translations were not reviewed by native speakers.
