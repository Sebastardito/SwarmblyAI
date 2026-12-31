# New requests, prompt 2 · Peticiones nuevas, instrucciones 2 (30 December 2026)

72 texts (`cases_b.json`: 12 requests in 6 languages) that nobody had tried while prompt 2 was written. One run per model on the maintainer's Mac, SwarmblyApp 0.11.0b1. The criteria are those of stage 2.

| | Rules | qwen2.5:7b | qwen3.5:9b |
|---|---|---|---|
| Right decision (≥ 85 %) | 54.2 % | **83.3 %** | 94.4 % |
| Split or whole, 48 texts | 30 | 45 | **48** |
| Personal requests missed (0 of 24) | 15 | **9** | **4** |
| Right form (≥ 95 %) | — | 100 % | 100 % |
| Parts in another language | — | 0 | 0 |

**Neither model passes**, for the same reason as before: what is personal. For dividing, qwen3.5:9b made no mistake.

**Automatic supervision.** Counting the word lists and the model together, 3 of 24 personal requests would have been sent without a question with qwen3.5:9b reading, and 5 of 24 with qwen2.5:7b. Unlike the first set, **the parts carried the private fact in all of them** (a factory that will close and whose staff do not know; a child who is laughed at). The parts leave out what they do not need, and here they needed it.

Prompt 3 (App 0.11.0b2) adds the files that join linked parts and has not been measured on a set that was not used before.

---

72 textos (`cases_b.json`: 12 peticiones en 6 idiomas) que nadie había probado mientras se escribían las instrucciones 2. Una corrida por modelo en la Mac del mantenedor, SwarmblyApp 0.11.0b1. Los criterios son los de la etapa 2, y la tabla de arriba vale para los dos idiomas.

**Ningún modelo pasa**, por lo mismo que antes: lo personal. Para dividir, qwen3.5:9b no falló ninguna.

**Supervisión Automática.** Con las listas y el modelo juntos, 3 de 24 peticiones personales se habrían enviado sin preguntar si lee qwen3.5:9b, y 5 de 24 si lee qwen2.5:7b. A diferencia del primer conjunto, **en todas las partes llevaban el dato privado** (una fábrica que va a cerrar y cuya plantilla no lo sabe; un niño del que se burlan). Las partes dejan fuera lo que no necesitan, y aquí lo necesitaban.

Las instrucciones 3 (App 0.11.0b2) añaden los archivos que unen las partes vinculadas y no se han medido con un conjunto sin usar.
