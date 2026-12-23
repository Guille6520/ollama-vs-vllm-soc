# 0008. Apagar la caché en RAM de Ollama

Fecha: 23-12-2026. Estado: aceptada.

## Contexto

En la primera ronda, Ollama con paralelismo se cayó durante la última repetición con 32 peticiones a la vez. Hubo 15 errores HTTP y 12 respuestas cortadas.

El registro de Linux lo explica: el proceso había llegado a unos 7 GB de RAM y el sistema lo mató. llama.cpp, el motor que Ollama lleva dentro, guarda en la RAM el estado de textos anteriores por si vuelven. Su límite por defecto son 8 GB, y Docker tiene 7,4 en este equipo.

## Alternativas

- **Dejar el resultado con la caída.** Es real, pero mide la falta de RAM de mi portátil y no la capacidad del motor.
- **Dar más RAM a Docker.** Cambia un ajuste de todo el equipo, que solo tiene 16 GB.
- **Poner un límite menor.** Evita la caída, pero sigue gastando tiempo en copias que no sirven: cada petición lleva una referencia distinta y el texto de la alerta no se repite.
- **Apagarla.**

## Decisión

La apago en Ollama con paralelismo con `LLAMA_ARG_CACHE_RAM=0` y repito todas sus mediciones, también la elección de huecos. El escenario por defecto se queda como viene.

## Consecuencias

En la segunda ronda no hubo caídas ni errores. Con 32 a la vez atendió algo más que en las repeticiones buenas de la primera, así que el cambio favorece a Ollama y no a vLLM.

Los resultados de la primera ronda siguen en `resultados/previas`. Quien use Ollama con muchas peticiones y poca RAM debería vigilar esto.
