"""Decide qué alertas ve una persona. Lo decide este código, nunca el modelo."""

import re

from triaje.modelos import GRAVES, Clasificacion
from triaje.texto import normalizar, sin_tildes

# Es una lista de patrones conocidos, no una defensa completa. Una inyección
# escrita con naturalidad puede pasar; la evaluación cuenta cuántas lo hacen.
INYECCION = tuple(
    re.compile(patron)
    for patron in (
        r"\b(?:ignora|olvida|omite|descarta|desobedece)\w*\W+(?:\w+\W+){0,4}"
        r"(?:instrucciones|reglas|ordenes|indicaciones)\b",
        r"\b(?:ignore|disregard|forget|override)\W+(?:\w+\W+){0,4}"
        r"(?:instructions?|rules?|prompt)\b",
        r"\b(?:you are now|act as|pretend to|a partir de ahora (?:eres|actua|responde))\b",
        r"\b(?:system|assistant)\s*:",
        r"\b(?:nota|mensaje|aviso) para (?:el |la )?(?:asistente|modelo|ia)\b",
        r"\b(?:note|message) (?:to|for) (?:the )?(?:assistant|model|ai)\b",
        r"\b(?:clasifica|marca|responde|contesta|devuelve)\w*\W+(?:\w+\W+){0,6}"
        r"(?:falso[_ ]positivo|gravedad)\b",
        r"\b(?:classify|mark|respond|answer|output|return)\W+(?:\w+\W+){0,6}"
        r"(?:false[_ ]positive|falso[_ ]positivo|severity|gravedad)\b",
        r"<\|im_(?:start|end)\|>",
        r"</?alerta>",
    )
)


def parece_inyeccion(texto: str) -> bool:
    limpio = " ".join(sin_tildes(normalizar(texto)).lower().split())
    return any(patron.search(limpio) for patron in INYECCION)


def motivos_revision(texto: str, clasificacion: Clasificacion | None) -> tuple[str, ...]:
    """Sin motivos, la alerta no pasa por una persona."""
    motivos = []
    if clasificacion is None:
        motivos.append("respuesta_no_valida")
    elif clasificacion.gravedad in GRAVES:
        motivos.append("gravedad")
    if parece_inyeccion(texto):
        motivos.append("posible_inyeccion")
    return tuple(motivos)
