# ¿Cuándo compensa pasar de Ollama a vLLM?

Muchas empresas empiezan a servir su propio modelo con Ollama porque es fácil. Este proyecto busca con mediciones a partir de qué carga merece la pena cambiar a vLLM.

El caso práctico es clasificar alertas de seguridad de un SOC: llegan a ráfagas y contienen datos que no deberían salir de la empresa.

> **Qué es esto:** una demo propia, hecha en un portátil y con alertas inventadas. No es un sistema en producción.

## La respuesta

<!-- respuesta -->
**En mi portátil, vLLM compensa a partir de 16 peticiones a la vez, y solo activando su JSON compacto: atendió 1,6 veces las peticiones de Ollama bien configurado, y 2,2 con 32. Con 8 o menos me quedaría con Ollama, que es más sencillo.**

Sin el JSON compacto, vLLM también fue más rápido con 32 a la vez (1,9 veces), pero falló 8 de 480 respuestas y Ollama falló 0. Según la regla que fijé antes de medir, eso es un no.

Dos avisos antes de quedarse con el titular:

- Con JSON compacto el modelo acertó la gravedad en 15 de 40 alertas, y sin él en 17. Con tan pocas alertas no sé si es casualidad.
- Con 16 peticiones la ventaja va justa. Si cuento tokens en vez de peticiones es de 1,52 veces, y mi mínimo era 1,5.
<!-- /respuesta -->

![Peticiones por segundo de cada motor de 1 a 32 peticiones a la vez](docs/peticiones_por_segundo.svg)

La regla la fijé antes de medir. vLLM compensa en un nivel de carga si no da más errores que Ollama bien configurado y cumple al menos una condición:

- atiende al menos 1,5 veces las peticiones por segundo de Ollama, sin empeorar la latencia p95;
- mantiene la latencia p95 en 10 segundos o menos y Ollama no.

La tabla dice si compensa en cada carga. «1,5 veces» significa que vLLM atendió 1,5 veces las peticiones por segundo de Ollama con paralelismo:

<!-- regla -->
| Peticiones a la vez | vLLM | vLLM con JSON compacto |
| --- | --- | --- |
| 1 | no: 1,05 veces, 0 fallos de 120 | no: 1,16 veces, 0 fallos de 120 |
| 2 | no: 1,07 veces, 0 fallos de 120 | no: 1,16 veces, 0 fallos de 120 |
| 4 | no: 1,13 veces, 2 fallos de 180 | no: 1,26 veces, 0 fallos de 180 |
| 8 | no: 1,23 veces, 2 fallos de 240 | no: 1,40 veces, 0 fallos de 240 |
| 16 | no: 1,49 veces, 3 fallos de 360 | **sí**: 1,63 veces, 0 fallos de 360 |
| 32 | no: 1,86 veces, 8 fallos de 480 | **sí**: 2,20 veces, 0 fallos de 480 |

El JSON compacto también acorta las respuestas, y eso ayuda a vLLM. Si en vez de peticiones cuento tokens por segundo, la ventaja es de 1,52 veces con 16 y 2,02 con 32, así que no viene solo de ahí.
<!-- /regla -->

## Resultados

### Velocidad

<!-- velocidad -->
| Peticiones a la vez | Motor | Peticiones/s | Latencia p50 | Latencia p95 | Primer token p95 | Fallos |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Ollama por defecto | 0,73 | 1,4 s | 1,7 s | 0,05 s | 0 de 120 |
| 1 | Ollama con paralelismo | 0,70 | 1,4 s | 1,7 s | 0,06 s | 0 de 120 |
| 1 | vLLM | 0,74 | 1,3 s | 1,7 s | 0,05 s | 0 de 120 |
| 2 | Ollama por defecto | 0,73 | 2,7 s | 3,2 s | 1,72 s | 0 de 120 |
| 2 | Ollama con paralelismo | 1,33 | 1,5 s | 1,9 s | 0,07 s | 0 de 120 |
| 2 | vLLM | 1,42 | 1,4 s | 1,7 s | 0,07 s | 0 de 120 |
| 4 | Ollama por defecto | 0,73 | 5,4 s | 6,1 s | 4,72 s | 0 de 180 |
| 4 | Ollama con paralelismo | 2,37 | 1,7 s | 2,0 s | 0,09 s | 0 de 180 |
| 4 | vLLM | 2,66 | 1,4 s | 1,7 s | 0,08 s | 2 de 180 |
| 8 | Ollama por defecto | 0,73 | 10,9 s | 11,8 s | 10,39 s | 0 de 240 |
| 8 | Ollama con paralelismo | 3,89 | 2,0 s | 2,4 s | 0,16 s | 0 de 240 |
| 8 | vLLM | 4,78 | 1,5 s | 1,9 s | 0,15 s | 2 de 240 |
| 16 | Ollama por defecto | 0,73 | 21,9 s | 23,1 s | 21,72 s | 0 de 360 |
| 16 | Ollama con paralelismo | 5,95 | 2,6 s | 3,3 s | 0,30 s | 0 de 360 |
| 16 | vLLM | 8,85 | 1,7 s | 2,1 s | 0,25 s | 3 de 360 |
| 32 | Ollama por defecto | 0,73 | 43,3 s | 45,0 s | 43,61 s | 0 de 480 |
| 32 | Ollama con paralelismo | 6,74 | 4,4 s | 5,9 s | 2,29 s | 0 de 480 |
| 32 | vLLM | 12,51 | 2,1 s | 2,6 s | 0,47 s | 8 de 480 |
<!-- /velocidad -->

La latencia p95 es el tiempo que no supera el 95 % de las peticiones. Cada fila junta tres repeticiones. Las latencias salen solo de las respuestas correctas, así que hay que leerlas junto a los fallos.

### Aciertos

<!-- aciertos -->
| Motor | Categoría | Gravedad | Graves sin revisión humana |
| --- | --- | --- | --- |
| Ollama por defecto | 18 de 40 | 18 de 40 | **7 de 19** |
| Ollama con paralelismo | 18 de 40 | 18 de 40 | **7 de 19** |
| vLLM | 18 de 40 | 17 de 40 | **9 de 19** |
| vLLM con JSON compacto | 18 de 40 | 15 de 40 | **9 de 19** |
<!-- /aciertos -->

**Este clasificador no serviría para un SOC real, y no era el objetivo.** Quería comparar motores, así que elegí un modelo pequeño que cupiera sin comprimir en 6 GB. A cambio, se le escapan demasiadas alertas graves con cualquiera de los dos, porque suele quedarse corto con la gravedad. Para usarlo de verdad haría falta un modelo mejor y volver a medir.

Con 40 alertas, una o dos de diferencia entre motores no demuestran que uno acierte más.

Con las respuestas ya guardadas calculé qué pasaría si una persona revisara también las alertas de gravedad media:

<!-- revision -->
| Motor | Qué se revisa | Graves sin revisión | Alertas a revisar |
| --- | --- | --- | --- |
| Ollama con paralelismo | La actual | 7 de 19 | 15 de 40 |
| Ollama con paralelismo | También las medias | 1 de 19 | 30 de 40 |
| vLLM | La actual | 9 de 19 | 13 de 40 |
| vLLM | También las medias | 1 de 19 | 30 de 40 |
<!-- /revision -->

Se escaparían muchas menos, a cambio de revisar la mayoría. No he cambiado la regla: lo calculé después de ver los fallos, así que habría que comprobarlo con alertas nuevas.

## Cómo funciona

```
alerta -> política de datos -> LiteLLM -> "propio"  -> vLLM u Ollama
                                      \-> "externo" -> API de terceros (opcional)
                                             si falla, vuelve a "propio"
respuesta -> validación con Pydantic -> regla de revisión -> resultado
```

**Los datos se quedan en casa por defecto.** Una alerta solo puede ir al proveedor externo si esa ruta está activada, la alerta está marcada como pública y no se detectan IP, correos, DNI, claves ni equipos internos. Si el externo falla, responde el propio. Nunca al revés: los tests lo comprueban con el enrutador real de LiteLLM y servidores falsos. También lo probé con vLLM en marcha y el externo caído.

**El modelo no decide qué revisa una persona.** Lo decide el código si la gravedad es alta o crítica, si la respuesta no es válida o si el texto parece dar instrucciones al modelo.

**Los dos motores compiten en las mismas condiciones.** Usan Qwen3 1.7B en FP16 (16 bits por parámetro, sin comprimir), sin razonamiento, con las mismas peticiones y la misma memoria KV, que es donde el modelo guarda lo que lleva leído y escrito de cada petición. Comparo vLLM con Ollama configurado para atender varias peticiones a la vez, no solo con su configuración por defecto.

## Cómo ejecutarlo

Los tests no necesitan GPU ni Docker. Hacen falta Python 3.11 y [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
```

Para usar los modelos hacen falta Docker y una GPU NVIDIA. El proyecto está ajustado a 6 GB de VRAM. La descarga ronda los 22 GB, sin contar la imagen de LiteLLM.

Copia `.env.example` a `.env`, inventa una clave para `LITELLM_MASTER_KEY` y ejecuta:

```bash
uv run python -m medicion.motor vllm --pasarela
uv run --env-file .env python -m triaje datos/alertas.jsonl
```

Los otros escenarios son `ollama-defecto` y `ollama-paralelo`. Solo cabe un motor cada vez, así que al arrancar uno se para el anterior.

Para medir, sin la pasarela:

```bash
uv run python -m medicion.motor vllm
uv run python -m medicion.carga vllm
uv run python -m medicion.aciertos vllm
uv run python -m medicion.motor parar
```

Para medir vLLM con JSON compacto, pon `VLLM_JSON_COMPACTO=true` en `.env` antes de arrancarlo.

Cada medición guarda un JSON en `resultados/` con el hardware, las versiones y los datos de cada petición. [Aquí explico qué hay en cada carpeta](resultados/README.md). Las tablas, el gráfico y las cifras de la respuesta salen de ahí con `uv run python -m medicion.informe`, y un test comprueba que coinciden. Si repites una medición, aparta antes el JSON anterior.

## Límites

- Los resultados valen para una RTX 4050 de portátil, este modelo y textos cortos. No se pueden trasladar sin más a un servidor.
- Limité a propósito la memoria de vLLM para que tuviera la misma que Ollama. No es como se suele usar, aunque en las muestras no pasó de la mitad de esa memoria.
- Ollama añade `/no_think` a cada petición para apagar el razonamiento. Son 4 tokens más que en vLLM, cerca de un 1 %.
- El Ollama por defecto lleva la caché en RAM encendida, porque así viene.
- Todas las peticiones empiezan con las mismas instrucciones. vLLM las guarda una vez y las comparte; Ollama las repite en cada petición. Con textos sin un comienzo común, la ventaja de vLLM podría ser menor. No lo he medido.
- Mantuve siempre el mismo número de peticiones en marcha. En un SOC llegan a ráfagas, y eso no lo he simulado.
- Entre 8 y 16 peticiones a la vez no medí, así que el punto exacto puede estar en medio.
- Cada escenario se midió en una sola sesión, con tres repeticiones seguidas. En otra sesión las cifras pueden variar algo.
- Con 40 alertas se ven problemas claros, pero no se demuestra que el clasificador sea fiable.
- El detector de inyecciones es una lista de patrones. Una de las seis alertas con inyección está escrita como un comentario normal y no la reconoce. No he añadido un patrón para ella porque sería ajustarlo a mis propios ejemplos.
- El detector de datos sensibles busca formatos conocidos: IP, correos, DNI y NIE, claves y equipos internos. No reconoce nombres de personas, teléfonos, cuentas bancarias, tarjetas ni datos disfrazados, como `ana (at) example.com`. Por eso la alerta también tiene que estar marcada como pública.
- La política de datos se aplica antes de LiteLLM. Quien tenga la clave de la pasarela podría saltársela; en una empresa la pondría también dentro.

## Qué no funcionó

- **La memoria que calculé no cabía.** Ollama dejó parte del modelo en la CPU sin avisar: respondía bien, solo que más despacio. Bajé la memoria KV en los dos motores y reduje el margen que reserva Ollama. Está en la [decisión 0007](docs/decisiones/0007-bajar-el-presupuesto-kv.md).
- **Ollama se cayó a mitad de una prueba.** Guarda en la RAM textos anteriores, hasta 8 GB, y Docker tenía menos. Linux mató el proceso. Apagué esa caché y repetí las mediciones. Las rondas anteriores siguen en `resultados/previas`. Está en la [decisión 0008](docs/decisiones/0008-apagar-la-cache-en-ram.md).
- **Mi primer ajuste de Ollama era malo.** Cada petición tenía reservada una parte fija de la memoria. Al dejar que la compartieran, con la misma memoria total, atendió bastante más. Antes de verlo, mi conclusión era que vLLM compensaba desde 8 peticiones; con Ollama bien configurado ya no es así. Está en la [decisión 0010](docs/decisiones/0010-compartir-la-memoria-kv.md).
- **vLLM a veces no cierra el JSON.** Pasa siempre con la misma alerta: el modelo escribe tabuladores hasta agotar la respuesta. Con la opción de JSON compacto no volvió a pasar. Está en la [decisión 0009](docs/decisiones/0009-json-compacto-aparte.md).
- **Mi primera sospecha era falsa.**

<!-- esquema -->
Pensé que a Ollama lo frenaba tener que seguir el esquema JSON. Lo medí sin esquema, con 32 a la vez y contando todas las respuestas: Ollama procesó 6,9 por segundo y vLLM 13,6. La diferencia no viene de ahí.
<!-- /esquema -->

Estas son las configuraciones de Ollama que probé con 32 peticiones a la vez. Un hueco es el sitio que Ollama reserva para atender una petición. Me quedé con la que más atendía:

<!-- ajuste -->
| Huecos | Tokens por hueco | Memoria | Peticiones/s | Latencia p95 |
| --- | --- | --- | --- | --- |
| 6 | 2048 | fija | 2,65 | 12,9 s |
| 12 | 1024 | fija | 3,73 | 9,8 s |
| 16 | 768 | fija | 4,08 | 12,1 s |
| 16 | 768 | compartida | 5,90 | 5,9 s |
| 24 | 512 | compartida | 6,84 | 6,0 s |
<!-- /ajuste -->

## Tecnologías

Python 3.11, Pydantic, httpx, vLLM 0.35.0, Ollama 0.40.25, LiteLLM 1.114.2, Docker Compose, pytest, Ruff, uv y GitHub Actions.

## Más detalle

- [Especificación](docs/spec.md), con el cálculo de memoria y el método de medida.
- [Decisiones](docs/decisiones), con las alternativas que descarté y el motivo.

## Licencia

[MIT](LICENSE).
