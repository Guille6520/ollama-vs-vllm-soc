# 0010. Compartir la memoria KV entre los huecos de Ollama

Fecha: 23-12-2026. Estado: aceptada.

## Contexto

Con todo medido, repasé el estudio buscando puntos débiles. En mi configuración, Ollama repartía la memoria KV en partes fijas: 16 huecos de 768 tokens, aunque casi ninguna petición llega a 500. Lo que le sobraba a una no lo podía usar otra.

llama.cpp, el motor que Ollama lleva dentro, tiene una opción para que los huecos compartan esa memoria.

## Alternativas

- **Dejarlo como estaba.** La ventaja de vLLM saldría mayor, pero contra un Ollama mal aprovechado.
- **Compartir la memoria con 16 huecos.**
- **Compartirla con 24 huecos.** Es el máximo con múltiplos de 256: con 32 tocarían 384 tokens, menos de lo que ocupan los textos más largos.

## Decisión

Uso 24 huecos con `LLAMA_ARG_KV_UNIFIED=true`. El total sigue siendo de 12.288 tokens, igual que en vLLM. Es la configuración que más peticiones por segundo atendió con 32 a la vez, que era el criterio fijado para elegir.

Repetí las mediciones de todos los escenarios y añadí 2, 4 y 16 peticiones a la vez, porque entre 1, 8 y 32 quedaba demasiado hueco para decir a partir de cuándo compensa.

## Consecuencias

La conclusión cambió. Antes, vLLM compensaba desde 8 peticiones a la vez. Con Ollama bien ajustado compensa desde 16, y solo con el JSON compacto.

Ollama no tiene un ajuste propio para esto: es una variable de llama.cpp y podría cambiar en otra versión. Comprobé en el registro que no recortó ningún texto.
