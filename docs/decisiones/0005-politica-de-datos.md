# 0005. La política de datos está en Python, antes de LiteLLM

Fecha: 22-12-2026. Estado: aceptada.

## Contexto

Una alerta solo puede salir a un proveedor externo si es pública y no contiene datos sensibles. Hay que decidir dónde se comprueba.

## Alternativas

- **Una regla dentro de LiteLLM.** Protegería a cualquier programa que use la pasarela, pero es más difícil de probar y depende de cómo LiteLLM ejecute código propio.
- **Que lo decida el modelo.** Descartado: un texto malicioso podría convencerlo.

## Decisión

Una función de Python elige la ruta. LiteLLM solo reintenta y pasa de "externo" a "propio" si el primero falla. La ruta externa viene apagada.

El detector busca formatos conocidos y prefiere equivocarse por exceso. Por ejemplo, una huella SHA-256 pública cuenta como posible clave y se queda dentro.

## Consecuencias

- Quien tenga la clave de LiteLLM puede pedir "externo" y saltarse la comprobación. En una empresa la pondría también en la pasarela.
- Los nombres de personas y otros datos sin formato fijo no se detectan. Por eso no basta con el detector: la alerta también tiene que estar marcada como pública.
