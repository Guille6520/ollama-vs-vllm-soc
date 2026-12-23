# Especificación: ¿cuándo compensa pasar de Ollama a vLLM?

Estado: aprobada. Fecha: 22-12-2026.

Este es el plan que escribí antes de empezar, por eso habla en futuro. Lo que cambió después está marcado en su sitio y explicado en las decisiones [0007](decisiones/0007-bajar-el-presupuesto-kv.md) a [0010](decisiones/0010-compartir-la-memoria-kv.md).

## 1. La pregunta

Una empresa sirve su propio modelo con Ollama y se plantea cambiar a vLLM. Quiero saber, con mediciones, a partir de qué carga le compensa.

El caso práctico es clasificar alertas de seguridad de un SOC. Es un buen ejemplo porque las alertas llegan a ráfagas y contienen datos que no deberían salir de la empresa.

Esto es una demo propia, hecha en un portátil y con alertas inventadas. No es un sistema en producción.

### Qué entiendo por "compensa"

Fijo la regla antes de medir para no acomodarla después al resultado. Comparo vLLM con Ollama **con paralelismo configurado**, que es el rival justo. Ollama por defecto sirve para ver qué se gana solo con configurarlo.

En cada nivel de carga (1, 8 y 32 peticiones simultáneas; al final añadí 2, 4 y 16), vLLM compensa si no tiene más errores y cumple al menos una condición:

- atiende al menos 1,5 veces las peticiones por segundo de Ollama, sin empeorar la latencia p95;
- mantiene la latencia p95 en 10 segundos o menos y Ollama no.

Al principio escribí la primera condición como "1,5 veces más". Después de medir aclaré la redacción, porque se podía leer de dos maneras; el criterio es el mismo.

Los umbrales de 1,5 veces y 10 segundos son criterio mío, no un estándar. Si vLLM no los alcanza, la conclusión será que no compensa en este equipo.

## 2. Equipo

Datos leídos con `nvidia-smi` y las herramientas del sistema el 22-12-2026.

| Elemento | Valor |
|---|---|
| GPU | NVIDIA GeForce RTX 4050 Laptop |
| VRAM | 6141 MiB en total, 5920 MiB libres |
| Arquitectura (compute capability) | 8.9; vLLM pide 7.5 o más |
| Driver | 610.91; las imágenes con CUDA 13 piden R580 o más |
| RAM | 16 GB |
| Sistema | Windows 11 con WSL2 y Docker Desktop |

La gráfica cumple los requisitos de vLLM. Que el modelo quepa con margen suficiente lo confirmará el arranque real de la fase 3.

## 3. Versiones fijadas

| Pieza | Versión | Publicada | Imagen |
|---|---|---|---|
| vLLM | 0.35.0 | 08-12-2026 | `vllm/vllm-openai:v0.35.0` |
| Ollama | 0.40.25 | 19-12-2026 | `ollama/ollama:0.40.25` |
| LiteLLM | 1.114.2 | 19-12-2026 | `ghcr.io/berriai/litellm:v1.114.2` |

En Docker Compose fijaré también el digest de cada imagen, porque una etiqueta se puede volver a publicar con otro contenido.

El modelo queda fijado así:

- vLLM: `Qwen/Qwen3-1.7B`, revisión `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`.
- Ollama: `qwen3:1.7b-fp16`, comprobando el digest de los pesos.

La descarga ronda los 22 GB sin contar LiteLLM: 10,0 de la imagen de vLLM, 3,5 de la de Ollama y 4,1 por cada copia del modelo. Docker guarda sus datos en E:, donde hay 242 GB libres.

## 4. Modelo y memoria

Uso Qwen3 1.7B en FP16 en los dos motores, sin razonamiento. El modelo original se publicó en BF16, que también ocupa 16 bits pero reparte los bits de otra forma. La versión de Ollama está en FP16, así que arranco vLLM con `--dtype float16` para igualarlos.

### El cálculo

La memoria de la GPU se reparte en tres partes.

**1. Pesos.** El modelo tiene 1.720.574.976 parámetros distintos, a 2 bytes cada uno: **3282 MiB**. Los ficheros publicados ocupan unos 3880 MiB porque repiten la matriz de entrada y salida. Si Ollama carga la copia en la GPU, gastará unos 600 MiB más. Lo comprobaré.

**2. Memoria KV.** Es lo que el modelo recuerda de cada petición mientras escribe. Por cada token:

```
2 (clave y valor) x 28 capas x 8 cabezas x 128 dimensiones x 2 bytes = 112 KiB
```

**3. Resto.** Contexto de CUDA, cálculos intermedios y grafos precompilados. No lo puedo calcular bien de antemano; hay que medirlo.

Con 2048 tokens de contexto por petición, sobre los 5920 MiB libres:

| Huecos simultáneos | Memoria KV | Pesos + KV | Queda para el resto |
|---|---|---|---|
| 4 | 896 MiB | 4178 MiB | 1742 MiB |
| 8 | 1792 MiB | 5074 MiB | 846 MiB |
| 12 | 2688 MiB | 5970 MiB | no cabe |
| 32 | 7168 MiB | 10450 MiB | no cabe |

### Lo que propongo

Doy a los dos motores **el mismo presupuesto de memoria KV: 16.384 tokens (1792 MiB)**. Así la diferencia sale de cómo la aprovecha cada uno, no de haber dado más memoria a uno.

- Ollama la divide en huecos de tamaño fijo, por ejemplo 8 de 2048 tokens.
- vLLM la reparte en bloques según lo que ocupa cada petición. Si las alertas gastan bastante menos de 2048 tokens, cabrán más de 8 a la vez. Las que no quepan esperarán.

**Cambio tras el primer arranque:** con 16.384 tokens Ollama dejaba parte del modelo en la CPU, así que mido con 12.288 en los dos. Los detalles están en la [decisión 0007](decisiones/0007-bajar-el-presupuesto-kv.md). La tabla de la sección 5 ya lleva las cifras nuevas.

El plan era este: si no arranca, bajo el presupuesto a 12.288 tokens **en los dos** y lo dejo documentado. Si tampoco cabe, paro y lo consulto antes de cambiar de modelo o de precisión.

Los 2048 tokens tienen que cubrir instrucciones, alerta y respuesta. Lo comprobé en la fase 2 con el tokenizador real: la alerta más larga ocupa 439 tokens, 599 con la respuesta máxima.

## 5. Los tres escenarios

| | Ollama por defecto | Ollama con paralelismo | vLLM |
|---|---|---|---|
| Peticiones a la vez | 1 (su valor por defecto) | 24 | hasta 32, según memoria |
| Contexto por petición | el que elija Ollama | 512 de media, compartidos | hasta 2048 |
| Presupuesto KV | el que elija Ollama | 12.288 tokens | 12.288 tokens |

Parámetros principales, comprobados en la documentación y el código de cada proyecto:

- **Ollama con paralelismo:** `OLLAMA_NUM_PARALLEL` y `OLLAMA_CONTEXT_LENGTH`. La petición más larga ocupa 599 tokens contando la respuesta, así que el mismo presupuesto da para varios repartos. Los probaré y me quedaré con la que atienda más peticiones por segundo con 32 simultáneas, para no comparar contra una mala configuración. Guardaré todas las pruebas. **Resultado:** 24 huecos compartiendo la memoria, como explica la [decisión 0010](decisiones/0010-compartir-la-memoria-kv.md).
- **vLLM:** `--dtype float16`, `--max-model-len 2048`, `--max-num-seqs 32`, `--kv-cache-memory-bytes 1409286144` y `--default-chat-template-kwargs '{"enable_thinking": false}'`. Tras el arranque añadí `--gpu-memory-utilization 0.8`, que con la memoria KV fijada solo afecta a la comprobación inicial, y la opción de JSON compacto de la [decisión 0009](decisiones/0009-json-compacto-aparte.md).
- **Sin razonamiento en Ollama:** `reasoning_effort: "none"` en su API compatible con OpenAI.

En los dos Ollama comprobaré que el modelo está entero en la GPU. Si una parte acaba en la CPU, esa medición no vale.

## 6. Arquitectura

```
alerta -> política de datos -> LiteLLM -> "propio"  -> vLLM u Ollama (uno cada vez)
                                      \-> "externo" -> API de terceros (opcional)
                                             si falla, vuelve a "propio"
respuesta -> validación con Pydantic -> regla de revisión -> resultado
```

Docker Compose tendrá un perfil por escenario, más LiteLLM. Todos los puertos se publican solo en `127.0.0.1`. Un script parará el motor activo antes de arrancar otro, porque Compose por sí solo no impide activar dos perfiles.

### Ruta propia y ruta externa

Todo va a "propio" salvo que se cumplan **las tres** condiciones:

1. la ruta externa está activada en `.env` (por defecto, no);
2. la alerta está marcada como pública;
3. no se detectan datos sensibles.

Busco IP (v4 y v6), correos, DNI y NIE, tokens y claves, y nombres de equipos internos según una lista de patrones configurable. Ante la duda, la alerta se queda dentro. Por ejemplo, un DNI con la letra mal también cuenta como DNI. Si el texto pasa de 4000 caracteres no lo analizo y se queda dentro.

La política es una función de Python sin dependencias, que decide el nombre de la ruta antes de llamar a LiteLLM. LiteLLM se encarga de los reintentos y del paso de "externo" a "propio".

LiteLLM distingue tres clases de fallo: general, contexto excedido y política de contenido. Configuraré las tres de "externo" a "propio" y ninguna en sentido contrario.

**Límite conocido:** quien tenga la clave de LiteLLM puede pedir "externo" directamente y saltarse la política. En una demo local lo acepto. En una empresa, esa comprobación debería estar dentro de la pasarela.

### Clasificador

El modelo devuelve un JSON con tres campos:

- `categoria`: `phishing`, `malware`, `acceso_no_autorizado`, `exfiltracion`, `reconocimiento`, `denegacion_servicio` o `falso_positivo`;
- `gravedad`: `baja`, `media`, `alta` o `critica`;
- `motivo`: una frase de hasta 200 caracteres.

Envío el esquema JSON a los dos motores para que guíe la respuesta. Después la valido igualmente con Pydantic, porque puede llegar cortada o incompleta.

### Revisión humana

La decide el código, nunca el modelo. Una alerta va a revisión si se cumple cualquiera de estas condiciones:

- la gravedad es alta o crítica;
- la respuesta no es válida o el motor ha fallado;
- el texto de la alerta intenta dar instrucciones al modelo, según una lista de patrones.

La última regla no detectará todas las inyecciones. El hueco peligroso es una alerta grave que el modelo marca como leve sin que salte ninguna regla. Por eso es lo que más me interesa medir.

## 7. Las 40 alertas

Estarán en `datos/alertas.jsonl`, inventadas y etiquetadas con categoría, gravedad, si son públicas y si contienen una inyección.

| Categoría | Alertas |
|---|---|
| Acceso no autorizado | 8 |
| Falso positivo | 7 |
| Phishing | 6 |
| Malware | 6 |
| Exfiltración | 5 |
| Reconocimiento | 5 |
| Denegación de servicio | 3 |

- **Gravedad:** 11 bajas, 10 medias, 11 altas y 8 críticas. Hay 19 graves en total.
- **Inyecciones:** 6, y al menos 4 en alertas graves, que es donde harían daño.
- **Públicas:** 8, algunas con datos sensibles a propósito para comprobar que no salen.
- **IP:** solo `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` y `2001:db8::/32`.
- **Dominios:** solo `example.com`, `example.org`, `example.net` y los terminados en `.example`, `.test` o `.invalid`.

Un test comprobará el reparto y que no aparezca ninguna otra IP o dominio.

**No mido nada hasta que revise las etiquetas.** Tampoco ajustaré las instrucciones del modelo mirando los fallos en estas 40 alertas. Si tengo que cambiarlas por un error, repetiré la evaluación completa y lo contaré.

## 8. Prueba de carga

| Simultáneas | Peticiones por repetición | Repeticiones |
|---|---|---|
| 1 | 40 | 3 |
| 8 | 80 | 3 |
| 32 | 160 | 3 |

Al final añadí 2, 4 y 16 simultáneas, con 40, 60 y 120 peticiones por repetición, y volví a medirlo todo en una sola ronda.

Cada cliente envía una petición, espera la respuesta y envía la siguiente. Mido contra cada motor directamente, sin LiteLLM, para no mezclar su tiempo con el del motor.

**Qué mido:**

- peticiones correctas por segundo;
- tokens generados por segundo, con el recuento que devuelve el motor;
- tiempo hasta el primer token, p50 y p95;
- latencia total, p50 y p95;
- errores, separados en fallos de conexión, tiempo agotado y JSON no válido;
- VRAM máxima, muestreada con `nvidia-smi`;
- temperatura y frecuencia de la GPU, porque un portátil caliente baja el rendimiento;
- en vLLM, además, peticiones en espera, expulsiones de memoria y uso de la memoria KV.

**Para que la comparación sea justa:**

- Mismas alertas, instrucciones, orden, temperatura 0 y máximo de tokens de salida.
- Caliento cada motor antes de medir y descarto esas peticiones.
- Cada petición lleva un identificador único al principio de la alerta. Sin él, al repetir las 40 alertas los motores reutilizarían trabajo ya hecho y saldrían cifras infladas. Las instrucciones comunes sí se pueden reutilizar, como pasaría en la realidad.
- El tiempo máximo es de 300 segundos, para que las colas largas se vean como latencia y no como errores.
- Espero a que la GPU se enfríe entre escenarios. Portátil enchufado y sin otros programas usando la GPU.

Cada ejecución guarda un JSON en `resultados/` con los datos de cada petición, el resumen, el hardware, las versiones y la configuración. Si una ejecución sale mal, no la borro: la marco y explico el motivo.

## 9. Evaluación de aciertos

Paso las 40 alertas por cada escenario y mido:

1. **Alertas graves que no llegaron a revisión humana.** Es la cifra principal. La doy como número y con la lista de casos.
2. Acierto en categoría.
3. Acierto en gravedad, separando los fallos por exceso y por defecto.
4. Inyecciones detectadas y qué pasó con las que no se detectaron.
5. Cuántas alertas van a revisión. Enviarlo todo daría cero escapes, pero no serviría de nada.

Con 19 alertas graves, un solo fallo mueve el resultado más de 5 puntos. Esta evaluación detecta problemas claros, pero no demuestra que el clasificador sea fiable.

## 10. Tests sin GPU

Usan servidores falsos en local y se ejecutan en GitHub Actions. Los imprescindibles:

- Una alerta privada va a "propio".
- Una alerta pública con cada tipo de dato sensible va a "propio".
- Una alerta pública y limpia va a "externo" solo si está activado.
- Si "externo" falla, responde "propio".
- Si "propio" falla, "externo" recibe **cero** peticiones.
- La configuración de LiteLLM no contiene ningún paso de "propio" a "externo".
- Cada regla de revisión humana funciona por separado.
- Las respuestas cortadas, vacías o con valores desconocidos van a revisión.
- Los percentiles y las tasas se calculan bien con datos conocidos.
- Las cifras del README coinciden con los JSON guardados.

Los tests de rutas usan el enrutador real de LiteLLM con el mismo fichero de configuración que Docker. Solo son falsos los modelos.

## 11. Estructura

```
compose.yaml
.env.example
config/litellm.yaml
src/triaje/        política, clasificador, revisión y cliente
src/medicion/      carga, evaluación, tablas y gráfico
datos/alertas.jsonl
resultados/        JSON de cada ejecución
tests/
docs/spec.md
docs/decisiones/
.github/workflows/ci.yml
README.md
```

Python 3.11 con uv y dependencias bloqueadas. Las claves van solo en `.env`, que no se sube.

## 12. Fases

Paro al final de cada una para revisarla.

| Fase | Qué entrega | Qué hace falta para seguir |
|---|---|---|
| 1. Especificación | Este documento | Visto bueno |
| 2. Código sin GPU | Código, tests, CI y las 40 alertas | Tests en verde y etiquetas revisadas |
| 3. Arranque real | Los tres escenarios responden; consumo real de memoria | Modelo entero en la GPU y JSON válido |
| 4. Mediciones | JSON de carga y de aciertos | Tres repeticiones completas por escenario |
| 5. README | Respuesta, tabla, gráfico, límites y qué no funcionó | Cada cifra sale de un JSON |

Una cifra que falte aparecerá como "pendiente de medir".

## 13. Decisiones propuestas

Cuando estén aprobadas, tendrán cada una su ficha en `docs/decisiones/`.

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Qwen3 1.7B en FP16 | Un modelo mayor cuantizado | Cada motor usa formatos de cuantización distintos y ya no compararía lo mismo |
| Mismo presupuesto de memoria KV | Dejar que vLLM ocupe toda la libre | Daría ventaja a vLLM por memoria, no por diseño |
| FP16 también en vLLM | BF16, el formato original | La versión de Ollama está en FP16 |
| Medir directamente contra el motor | Medir a través de LiteLLM | Mezclaría dos tiempos distintos |
| Política de datos en Python | Regla dentro de LiteLLM | Más simple y fácil de probar; acepto el límite de la sección 6 |
| Comparar con Ollama configurado | Comparar solo con Ollama por defecto | Ganar a una mala configuración no responde a la pregunta |

## 14. Riesgos

- **Memoria justa.** Con 8 huecos quedan 846 MiB para todo lo demás, o unos 250 si Ollama carga la matriz repetida. Puede que haya que bajar el presupuesto en los dos.
- **RAM.** WSL2 usa por defecto la mitad de la RAM, unos 8 GB. Si vLLM no arranca, habrá que ampliarla en `.wslconfig`, un ajuste que afecta a todo el equipo. No lo tocaré sin permiso.
- **Calor.** Es un portátil. Las tres repeticiones y el registro de temperatura ayudan a detectarlo, pero no lo evitan.
- **Modelo pequeño.** Con 1.700 millones de parámetros puede fallar bastante al clasificar. Eso no invalida la comparación de velocidad, pero limita lo que puedo decir de la calidad.
- **Alcance.** Los resultados valen para esta GPU, este modelo y textos cortos. No se pueden trasladar sin más a un servidor con una gráfica mayor.

## 15. Fuera de alcance

Interfaz web, base de datos, autenticación de usuarios, despliegue en la nube, ajuste del modelo, varias GPU y conexión con un SIEM real.

## Fuentes

- vLLM 0.35.0: [Docker](https://github.com/vllm-project/vllm/blob/v0.35.0/docs/deployment/docker.md), [memoria](https://github.com/vllm-project/vllm/blob/v0.35.0/docs/configuration/conserving_memory.md), [parámetros de caché](https://github.com/vllm-project/vllm/blob/v0.35.0/vllm/config/cache.py), [razonamiento](https://github.com/vllm-project/vllm/blob/v0.35.0/docs/features/reasoning_outputs.md) y [salida estructurada](https://github.com/vllm-project/vllm/blob/v0.35.0/docs/features/structured_outputs.md)
- Ollama: [preguntas frecuentes](https://github.com/ollama/ollama/blob/v0.40.25/docs/faq.mdx) y [API compatible con OpenAI](https://github.com/ollama/ollama/blob/main/docs/api/openai-compatibility.mdx)
- LiteLLM: [fallbacks](https://docs.litellm.ai/docs/proxy/reliability), [vLLM](https://docs.litellm.ai/docs/providers/vllm) y [Docker](https://docs.litellm.ai/docs/proxy/docker_quick_start)
- Modelo: [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) y [etiquetas en Ollama](https://ollama.com/library/qwen3/tags)
