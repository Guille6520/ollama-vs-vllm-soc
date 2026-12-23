# 0009. Medir el JSON compacto de vLLM como variante

Fecha: 23-12-2026. Estado: aceptada.

## Contexto

vLLM falló algunas respuestas, siempre con la alerta A08. El esquema JSON permite espacios entre campos sin límite, y el modelo a veces escribe tabuladores hasta agotar los 160 tokens. Con Ollama no me ha pasado.

Mi regla dice que vLLM no compensa si tiene más errores que Ollama. Con 32 peticiones a la vez, esos fallos son lo único que le impide cumplirla. Con 16 tampoco llega a 1,5 veces, aunque se queda muy cerca.

## Alternativas

- **Cambiar la regla para tolerar unos pocos fallos.** Sería ajustarla después de ver el resultado.
- **Activar el JSON compacto y enseñar solo esa medición.** Arregla los fallos, pero las respuestas son más cortas, y eso da a vLLM una ventaja que no tiene que ver con el motor.
- **Enseñar las dos.**

## Decisión

La comparación principal usa vLLM sin JSON compacto. La variante, con `VLLM_JSON_COMPACTO=true`, va aparte y con su nombre.

## Consecuencias

El README enseña las dos columnas y explica la diferencia. Como las respuestas son más cortas, también comparo tokens por segundo. Con JSON compacto no hubo fallos, pero el modelo acertó la gravedad en dos alertas menos. Con 40 alertas no puedo saber si es casualidad.
