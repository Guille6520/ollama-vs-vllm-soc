# 0002. La misma memoria KV para los dos

Fecha: 22-12-2026. Estado: sigue en pie, pero la cifra la cambia la [0007](0007-bajar-el-presupuesto-kv.md).

## Contexto

La memoria KV limita cuántas peticiones se atienden a la vez. Por defecto, vLLM intenta ocupar toda la VRAM libre y Ollama solo reserva lo que necesitan sus huecos.

## Alternativas

- **Dejar que vLLM use toda la libre.** Es como se suele usar, pero tendría ventaja por memoria y no por diseño.
- **Dar 32 huecos a Ollama.** Con 2048 tokens cada uno necesitaría 7168 MiB solo de memoria KV y no cabe. Con 512 cabría, pero la petición más larga puede llegar a 599.

## Decisión

Doy 16.384 tokens a cada uno, que son 1792 MiB. Ollama los reparte en huecos iguales: 8 de 2048 tokens, 16 de 1024 o 24 de 682. vLLM recibe la cifra exacta con `--kv-cache-memory-bytes`.

## Consecuencias

La diferencia que mida saldrá de cómo gestiona la memoria cada motor. A cambio, vLLM podría rendir algo más si le dejara toda la VRAM, y lo diré al contar los resultados. Si no cabe, bajo la cifra en los dos.
