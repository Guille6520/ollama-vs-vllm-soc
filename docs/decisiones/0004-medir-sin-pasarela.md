# 0004. Medir sin pasar por LiteLLM

Fecha: 22-12-2026. Estado: aceptada.

## Contexto

En el uso normal las alertas pasan por LiteLLM. En la prueba de carga quiero ver el motor.

## Alternativas

- **Medir a través de LiteLLM.** Se parece más al uso real, pero mezcla dos tiempos y gasta RAM en un portátil que va justo.

## Decisión

La prueba habla directamente con el motor. Los dos escuchan en el mismo puerto, con el mismo nombre de modelo, y reciben exactamente la misma petición.

Cada petición lleva una referencia única al principio de la alerta. Así ningún motor reutiliza una alerta ya vista, aunque sí las instrucciones comunes.

## Consecuencias

Las cifras no incluyen el tiempo que añade LiteLLM. No lo he medido.
