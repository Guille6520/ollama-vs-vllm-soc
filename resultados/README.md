# Qué hay en cada carpeta

Las cifras del README principal salen de estos ficheros, todos de la ronda final salvo las tres pruebas de `ajuste-ollama` con memoria fija, que son de la segunda:

- **Esta carpeta:** carga y aciertos de los tres escenarios.
- **`vllm-json-compacto`:** lo mismo para vLLM con JSON compacto.
- **`ajuste-ollama`:** los repartos de memoria que probé en Ollama con 32 peticiones a la vez.
- **`sin-esquema`:** los dos motores sin obligarlos a escribir JSON. Los fallos altos son normales: solo interesa la velocidad.

## Rondas anteriores

No las uso en las conclusiones, pero las guardo en `previas`:

- **`ronda-1`:** Ollama tenía encendida la caché en RAM y se cayó en la última repetición. El fichero de 18 huecos está vacío porque el modelo no cabía entero en la GPU y el programa se negó a medir.
- **`ronda-2`:** Ollama ya no se caía, pero repartía la memoria en partes fijas. Los números favorecían a vLLM.
