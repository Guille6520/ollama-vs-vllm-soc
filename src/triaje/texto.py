"""Limpieza de texto previa a buscar patrones."""

import re
import unicodedata


def normalizar(texto: str) -> str:
    """Unifica variantes de un mismo carácter y deshace el "[.]" típico de seguridad."""
    limpio = unicodedata.normalize("NFKC", texto)
    # "Cf" son los caracteres que no se ven y sirven para partir una palabra o una IP.
    limpio = "".join(letra for letra in limpio if unicodedata.category(letra) != "Cf")
    limpio = re.sub(r"\[\.\]|\(\.\)", ".", limpio)
    return re.sub(r"\[@\]|\(@\)", "@", limpio)


def sin_tildes(texto: str) -> str:
    separado = unicodedata.normalize("NFD", texto)
    return "".join(letra for letra in separado if not unicodedata.combining(letra))
