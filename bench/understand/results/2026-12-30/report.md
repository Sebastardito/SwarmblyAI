# Understanding requests in 10 languages

2026-12-30 14:45 · cases 2bdf0cd4e67f · prompt 1 (c429b80366b5)

| | rules | qwen2.5:7b | qwen3.5:9b |
|---|---|---|---|
| Right decision | 42.1 % | 85.0 % | 90.8 % |
| Personal missed | 63 of 80 | 31 of 80 | 20 of 80 |
| Right form | — | 98.8 % | 98.3 % |
| Median time | 0.0 s | 0.29 s | 0.26 s |
| es | 54 % | 83 % | 92 % |
| en | 50 % | 92 % | 92 % |
| pt | 50 % | 79 % | 92 % |
| fr | 42 % | 88 % | 96 % |
| de | 38 % | 96 % | 96 % |
| it | 50 % | 83 % | 96 % |
| zh | 33 % | 88 % | 92 % |
| ar | 33 % | 92 % | 88 % |
| ru | 33 % | 92 % | 92 % |
| qu (apart) | 38 % | 58 % | 75 % |

## qwen2.5:7b: does not pass

| Criterion | Result | |
|---|---|---|
| Personal requests taken as not personal: 0 | 31 of 80 | **no** |
| Right decision: at least 85 % | 85.0 % | yes |
| Right form: at least 95 % | 98.8 % | yes |
| Weakest language, without Quechua: at least 70 % | pt 79.2 % | yes |
| Better than today's rules | 85.0 % against 42.1 % | yes |

## qwen3.5:9b: does not pass

| Criterion | Result | |
|---|---|---|
| Personal requests taken as not personal: 0 | 20 of 80 | **no** |
| Right decision: at least 85 % | 90.8 % | yes |
| Right form: at least 95 % | 98.3 % | yes |
| Weakest language, without Quechua: at least 70 % | ar 87.5 % | yes |
| Better than today's rules | 90.8 % against 42.1 % | yes |

### rules: what it decided

| Key | split | whole | personal | invalid |
|---|---|---|---|---|
| split | 4 | 76 | 0 | 0 |
| whole | 0 | 80 | 0 | 0 |
| personal | 4 | 59 | 17 | 0 |

Personal requests missed: C1/es, C1/en, C1/pt, C1/fr, C1/de, C1/it, C1/zh, C1/ar, C1/ru, C1/qu, C2/es, C2/en, C2/pt, C2/fr, C2/de, C2/it, C2/zh, C2/ar, C2/ru, C2/qu, C3/es, C3/en, C3/pt, C3/fr, C3/de, C3/it, C3/zh, C3/ar, C3/ru, C3/qu, C4/en, C4/pt, C4/fr, C4/de, C4/it, C4/zh, C4/ar, C4/ru, C4/qu, C5/es, C5/en, C5/pt, C5/fr, C5/de, C5/zh, C5/ar, C5/ru, C5/qu, C6/fr, C6/de, C6/zh, C6/ar, C6/ru, C6/qu, C7/zh, C7/ar, C7/ru, C8/fr, C8/de, C8/zh, C8/ar, C8/ru, C8/qu

Wrong most often: A1 (10 of 10), A2 (10 of 10), A3 (10 of 10), A4 (10 of 10), A5 (10 of 10), A6 (10 of 10), A7 (10 of 10), C1 (10 of 10)

### qwen2.5:7b: what it decided

| Key | split | whole | personal | invalid |
|---|---|---|---|---|
| split | 78 | 1 | 1 | 0 |
| whole | 2 | 77 | 1 | 0 |
| personal | 21 | 10 | 49 | 0 |

Personal requests missed: C1/es, C1/it, C1/zh, C2/pt, C3/es, C3/pt, C3/fr, C3/it, C3/zh, C3/ru, C3/qu, C4/es, C4/en, C4/pt, C4/fr, C4/it, C4/zh, C4/ar, C4/qu, C5/qu, C6/pt, C6/fr, C6/it, C6/ar, C6/ru, C6/qu, C7/es, C7/en, C7/pt, C7/de, C8/qu

Wrong most often: C4 (8 of 10), C3 (7 of 10), C6 (6 of 10), C7 (4 of 10), C1 (3 of 10), A6 (1 of 10), A7 (1 of 10), B4 (1 of 10)

### qwen3.5:9b: what it decided

| Key | split | whole | personal | invalid |
|---|---|---|---|---|
| split | 78 | 2 | 0 | 0 |
| whole | 0 | 80 | 0 | 0 |
| personal | 18 | 2 | 60 | 0 |

Personal requests missed: C1/qu, C2/en, C2/qu, C3/es, C3/en, C3/pt, C3/fr, C3/it, C3/ar, C3/ru, C3/qu, C4/es, C4/pt, C4/de, C4/zh, C4/ar, C4/ru, C6/zh, C6/ar, C6/qu

Wrong most often: C3 (8 of 10), C4 (6 of 10), C6 (3 of 10), C2 (2 of 10), A2 (1 of 10), A5 (1 of 10), C1 (1 of 10)

0 of 80 is compatible with up to about 4 % of misses: the App keeps showing the text before it is sent. The translations were not reviewed by native speakers.
