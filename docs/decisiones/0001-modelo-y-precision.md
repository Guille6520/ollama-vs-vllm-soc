# 0001. Qwen3 1.7B en FP16 en los dos motores

Fecha: 22-12-2026. Estado: aceptada.

## Contexto

Tengo 6 GB de VRAM y quiero comparar motores, no modelos. Los dos tienen que ejecutar lo mismo.

## Alternativas

- **Un modelo mayor cuantizado.** Clasificaría mejor, pero Ollama y vLLM usan formatos de cuantización distintos. No sabría si la diferencia viene del motor o del formato.
- **BF16 en vLLM.** Es el formato original del modelo, pero la versión de Ollama está en FP16.

## Decisión

Uso Qwen3 1.7B en FP16 en los dos, sin razonamiento. Fijo la revisión del modelo en vLLM y el nombre completo de la etiqueta en Ollama.

## Consecuencias

Los pesos ocupan 3282 MiB y dejan poco margen. Además, un modelo tan pequeño se equivocará más, así que esta demo dice más sobre velocidad que sobre calidad.
