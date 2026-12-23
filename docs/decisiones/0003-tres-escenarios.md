# 0003. Comparar también con Ollama configurado

Fecha: 22-12-2026. Estado: aceptada. Los huecos cambian por la [0007](0007-bajar-el-presupuesto-kv.md) y la [0010](0010-compartir-la-memoria-kv.md).

## Contexto

En esta gráfica, Ollama atiende una petición cada vez si no se le dice otra cosa.

## Alternativas

- **Comparar solo con Ollama por defecto.** La diferencia sería mayor, pero ganar a una configuración sin ajustar no responde a la pregunta.

## Decisión

Mido Ollama por defecto, Ollama con paralelismo y vLLM. La conclusión sale de comparar los dos últimos. Pruebo Ollama con 8, 16 y 24 huecos, siempre con el mismo total de memoria KV, y uso el que más peticiones por segundo atienda con 32 simultáneas.

Al principio pensaba probar 4 y 8. Lo cambié antes de medir, al ver que ninguna petición pasa de 599 tokens: quedarme en 8 huecos habría favorecido a vLLM.

## Consecuencias

Son más mediciones, pero también se verá cuánto se gana sin cambiar de herramienta.
