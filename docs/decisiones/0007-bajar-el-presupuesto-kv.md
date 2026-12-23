# 0007. Bajar la memoria KV a 12.288 tokens

Fecha: 23-12-2026. Estado: aceptada.

## Contexto

En el primer arranque, con 16.384 tokens, Ollama puso en la GPU 22 de las 29 capas y dejó el resto en la CPU. Respondía bien, pero compararlo así con vLLM habría sido injusto.

El registro explica por qué:

- la gráfica tiene 6140 MiB, pero Ollama solo ve libres 5072, menos de los 5920 que calculé con `nvidia-smi`;
- de esos, reserva 1024 MiB de margen;
- el modelo, la memoria KV y los cálculos intermedios necesitan 5127 MiB. No caben ni sin margen.

## Alternativas

- **Medir con parte del modelo en la CPU.** Es lo que se encontraría alguien que no mire el registro, pero mediría el procesador y no el motor.
- **Bajar solo el presupuesto de Ollama.** vLLM saldría ganando por tener más memoria.
- **Bajar a unos 6500 tokens en los dos y respetar el margen de Ollama.** Quedarían 3 huecos de 2048 tokens. Deja sin usar 1 GB de una gráfica de 6.
- **Bajar a 12.288 en los dos y reducir el margen de Ollama.** Es lo que ya preveía la especificación, más un ajuste.

## Decisión

Doy 12.288 tokens a cada motor, 1344 MiB, y bajo el margen de Ollama a 256 MiB con `LLAMA_ARG_FIT_TARGET`. Los huecos que probaré pasan a ser 6 de 2048, 12 de 1024 y 16 de 768. Pensaba usar 18 de 682, pero Ollama redondea el contexto a múltiplos de 256 y se pasaba del presupuesto.

El escenario por defecto no lleva este ajuste, porque quiero medirlo tal como viene.

## Consecuencias

Con este cambio entran las 29 capas, y Ollama prevé usar 4680 MiB. Lo decidí antes de hacer ninguna medición.

Con menos memoria KV caben menos peticiones a la vez en los dos motores. `LLAMA_ARG_FIT_TARGET` es una variable de llama.cpp, el motor que Ollama lleva dentro, así que podría dejar de funcionar en otra versión.
