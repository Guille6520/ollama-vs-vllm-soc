# 0006. El código decide qué revisa una persona

Fecha: 22-12-2026. Estado: aceptada.

## Contexto

Las alertas contienen texto escrito por atacantes. Si el modelo pudiera decidir que algo no necesita revisión, bastaría con convencerlo.

## Alternativas

- **Pedir al modelo un campo "necesita revisión".** Más flexible, pero manipulable.
- **Un segundo modelo que busque inyecciones.** Detectaría más, pero no cabe en esta GPU junto al primero y también se puede engañar.

## Decisión

Tres reglas fijas: gravedad alta o crítica, respuesta no válida o texto que parece dar instrucciones. Con una basta. Si el modelo devuelve un campo de más, la respuesta se rechaza.

## Consecuencias

La regla de inyecciones es una lista de patrones y tiene huecos. Una de las seis alertas con inyección, la E03, está escrita como un comentario normal y los patrones no la reconocen. No he añadido un patrón para ella porque sería ajustar el detector a mis propios ejemplos. En la evaluación se escapa con los dos motores: el modelo la clasifica como baja y nadie la revisa.
