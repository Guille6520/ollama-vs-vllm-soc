# ¿Cuándo compensa pasar de Ollama a vLLM?

Muchas empresas empiezan a servir su propio modelo con Ollama porque es fácil. Este proyecto busca con mediciones a partir de qué carga merece la pena cambiar a vLLM.

El caso práctico es clasificar alertas de seguridad de un SOC: llegan a ráfagas y contienen datos que no deberían salir de la empresa.

> **Qué es esto:** una demo propia, hecha en un portátil y con alertas inventadas. No es un sistema en producción.

## Estado

| Parte | Estado |
|---|---|
| Especificación y decisiones | Hecho |
| Clasificador, política de datos y revisión humana | Hecho y probado con un servidor falso |
| 40 alertas etiquetadas y revisadas | Hecho |
| Arranque de los tres escenarios en la GPU | En curso |
| Mediciones de velocidad y aciertos | Pendiente |

## La respuesta

Pendiente de medir.

La regla para decidirlo está fijada antes de tener resultados. vLLM compensa en un nivel de carga si no da más errores que Ollama bien configurado y cumple al menos una condición:

- atiende 1,5 veces más peticiones por segundo o más, sin empeorar la latencia p95;
- mantiene la latencia p95 en 10 segundos o menos y Ollama no.

Si no lo consigue, lo contaré igual.

## Resultados

Peticiones por segundo:

| Peticiones simultáneas | Ollama por defecto | Ollama con paralelismo | vLLM |
|---|---|---|---|
| 1 | pendiente de medir | pendiente de medir | pendiente de medir |
| 8 | pendiente de medir | pendiente de medir | pendiente de medir |
| 32 | pendiente de medir | pendiente de medir | pendiente de medir |

También mediré tokens por segundo, tiempo hasta el primer token, latencia, errores, VRAM y aciertos. La cifra que más me importa es cuántas alertas graves se quedan sin revisión humana.

## Cómo funciona

```
alerta -> política de datos -> LiteLLM -> "propio"  -> vLLM u Ollama
                                      \-> "externo" -> API de terceros (opcional)
                                             si falla, vuelve a "propio"
respuesta -> validación con Pydantic -> regla de revisión -> resultado
```

**Los datos se quedan en casa por defecto.** Una alerta solo puede ir al proveedor externo si esa ruta está activada, la alerta está marcada como pública y no se detectan IP, correos, DNI, claves ni equipos internos. Si el externo falla, responde el propio. Nunca al revés: los tests lo comprueban con el enrutador real de LiteLLM y servidores falsos.

**El modelo no decide qué revisa una persona.** Lo decide el código si la gravedad es alta o crítica, si la respuesta no es válida o si el texto parece dar instrucciones al modelo.

**La comparación intenta ser justa.** Los dos motores usan Qwen3 1.7B en FP16, sin razonamiento, con la misma memoria KV y las mismas peticiones. Comparo vLLM con Ollama configurado para atender varias peticiones a la vez, no solo con su configuración por defecto.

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

Cada medición guarda un JSON en `resultados/` con el hardware, las versiones y los datos de cada petición.

## Límites

- Los resultados valdrán para una RTX 4050 de portátil, este modelo y textos cortos. No se pueden trasladar sin más a un servidor.
- Con 40 alertas se ven problemas claros, pero no se demuestra que el clasificador sea fiable.
- El detector de inyecciones es una lista de patrones. Una de las seis alertas con inyección está escrita como un comentario normal y no la reconoce. No he añadido un patrón para ella porque sería ajustarlo a mis propios ejemplos.
- El detector de datos sensibles busca formatos conocidos. No reconoce, por ejemplo, nombres de personas.
- La política de datos se aplica antes de LiteLLM. Quien tenga la clave de la pasarela podría saltársela; en una empresa la pondría también dentro.

## Qué no funcionó

Lo completaré al terminar las mediciones.

## Tecnologías

Python 3.11, Pydantic, httpx, vLLM 0.35.0, Ollama 0.40.25, LiteLLM 1.114.2, Docker Compose, pytest, Ruff, uv y GitHub Actions.

## Más detalle

- [Especificación](docs/spec.md), con el cálculo de memoria y el método de medida.
- [Decisiones](docs/decisiones), con las alternativas que descarté y el motivo.
