# Stage 2 result · Resultado de la etapa 2 (30 December 2026)

**Neither model passes.** `report.md` is the runner's output and `answers.jsonl` holds every answer. One run per model on the maintainer's Mac, SwarmblyApp 0.10.0b8, criteria written on 29 December 2026. The requests are invented; the translations were not reviewed by native speakers.

| Criterion | Rules | qwen2.5:7b | qwen3.5:9b |
|---|---|---|---|
| Personal requests missed: 0 of 80 | 63 | **31** | **20** |
| Right decision ≥ 85 % | 42.1 % | 85.0 % | 90.8 % |
| Right form ≥ 95 % | — | 98.8 % | 98.3 % |
| Weakest language ≥ 70 % (without Quechua) | — | 79 % (pt) | 88 % (ar) |

What follows from the rule written before the run: the model proposes the split and **the person sees, corrects and approves it**. The model is never the reason why something leaves without a question.

## Looked at afterwards (not criteria)

These were counted after seeing the answers, so they suggest and do not prove.

- **Split or whole.** On the 16 requests that are not personal, both models were right in 144 of 144 texts outside Quechua. The rules recognised 4 of 80 requests that divide.
- **Linked parts.** For the three scripts that work together, qwen3.5:9b linked the parts in 8 of 9 languages and qwen2.5:7b in 1 of 9.
- **What the parts carry.** qwen3.5:9b missed 20 personal requests; 18 were divided and 2 left whole. In 15 of the 18 the parts no longer held the private fact («Give one fact about the competitor North»). In 3 they did (C1 and C3 in Quechua, C6 in Chinese). One reader, no second judge.
- **Faults to fix.** Parts in another language than the request in 5 of 72 texts of qwen3.5:9b outside Quechua, and parts that cannot be understood alone («Classify the review: "Perfect"», without the categories).
- **Quechua**: 58 % and 75 % right; some parts are nonsense.

---

**Ningún modelo pasa.** `report.md` es la salida del programa y `answers.jsonl` guarda todas las respuestas. Una corrida por modelo en la Mac del mantenedor, SwarmblyApp 0.10.0b8, con criterios escritos el 29 de diciembre de 2026. Las peticiones son inventadas y las traducciones no las revisaron hablantes nativos. La tabla de arriba vale para los dos idiomas.

Lo que se sigue de la regla escrita antes de correrla: el modelo propone el reparto y **la persona lo ve, lo corrige y lo aprueba**. El modelo nunca es la razón de que algo salga sin preguntar.

## Mirado después (no son criterios)

Se contó después de ver las respuestas: sugiere, no demuestra.

- **Dividir o no.** En las 16 peticiones que no son personales, los dos modelos acertaron 144 de 144 textos fuera del quechua. Las reglas reconocieron 4 de 80 divisibles.
- **Partes vinculadas.** En los tres scripts que trabajan juntos, qwen3.5:9b vinculó las partes en 8 de 9 idiomas y qwen2.5:7b en 1 de 9.
- **Qué llevan las partes.** qwen3.5:9b no reconoció 20 peticiones personales; dividió 18 y dejó enteras 2. En 15 de las 18, las partes ya no llevaban el dato privado («Da un dato sobre el competidor Norte»). En 3 sí (C1 y C3 en quechua, C6 en chino). Un solo lector, sin segundo juez.
- **Fallos por arreglar.** Partes en un idioma distinto del de la petición en 5 de 72 textos de qwen3.5:9b fuera del quechua, y partes que no se entienden solas («Clasifica la reseña: «Perfecto»», sin las categorías).
- **Quechua**: 58 % y 75 % de aciertos; algunas partes no tienen sentido.
