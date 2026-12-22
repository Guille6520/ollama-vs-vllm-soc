"""Llamadas HTTP a LiteLLM o directamente a un motor."""

import httpx

from triaje.clasificador import FORMATO_RESPUESTA, MAX_TOKENS_SALIDA, Enviar, Mensajes

MODELO = "qwen3:1.7b-fp16"


def cuerpo_peticion(modelo: str, mensajes: Mensajes) -> dict:
    return {
        "model": modelo,
        "messages": mensajes,
        "temperature": 0,
        "max_tokens": MAX_TOKENS_SALIDA,
        "response_format": FORMATO_RESPUESTA,
    }


def cuerpo_directo(mensajes: Mensajes) -> dict:
    """Petición para hablar con un motor sin LiteLLM. Es idéntica en los dos."""
    return {**cuerpo_peticion(MODELO, mensajes), "reasoning_effort": "none"}


def _contenido(respuesta: httpx.Response) -> str:
    respuesta.raise_for_status()
    return respuesta.json()["choices"][0]["message"]["content"] or ""


def por_litellm(cliente: httpx.Client, url: str, clave: str) -> Enviar:
    def enviar(ruta: str, mensajes: Mensajes) -> str:
        return _contenido(
            cliente.post(
                f"{url}/v1/chat/completions",
                json=cuerpo_peticion(ruta, mensajes),
                headers={"Authorization": f"Bearer {clave}"},
            )
        )

    return enviar


def directo(cliente: httpx.Client, url: str) -> Enviar:
    def enviar(ruta: str, mensajes: Mensajes) -> str:
        return _contenido(cliente.post(f"{url}/v1/chat/completions", json=cuerpo_directo(mensajes)))

    return enviar
