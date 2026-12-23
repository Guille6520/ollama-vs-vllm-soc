"""Decide si una alerta puede salir de la empresa.

Ante la duda, se queda dentro. Un falso aviso solo cuesta usar el modelo
propio; un dato que se escapa no se puede recuperar.
"""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from triaje.texto import normalizar

PROPIO = "propio"
EXTERNO = "externo"

# La alerta más larga del conjunto no llega a 300 caracteres. Con textos enormes
# las expresiones regulares tardan demasiado, y quien ataca controla el texto.
LONGITUD_MAXIMA = 4000

IPV4 = re.compile(r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)")
# Toda IPv6 lleva "::" junto a un grupo o tiene los ocho grupos escritos. Se busca
# en cualquier posición porque en los registros suele ir pegada: "src:2001:db8::1".
IPV6 = re.compile(r"[0-9A-Fa-f]::|::[0-9A-Fa-f]|(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}")
CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

# No se comprueba la letra: un DNI mal escrito sigue señalando a una persona.
DNI = re.compile(
    r"(?<!\w)(?:\d{8}|\d{2}\.\d{3}\.\d{3})(?:[- ]?[A-Z]|-?[a-z])(?!\w)"
    r"|(?<!\w)[XYZxyz][- ]?\d{7}[- ]?[A-Za-z](?!\w)"
)

SECRETOS = (
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"(?<!\w)[sr]k[-_][A-Za-z0-9_-]{16,}"),
    re.compile(r"xox[a-z]-[A-Za-z0-9-]{10,}"),
    re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]*"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"bearer\s+[\w.~+/-]{12,}", re.IGNORECASE),
    re.compile(
        r"(?:password|passwd|pwd|pass|contraseña|clave|token|secret|api[_-]?key)\s*[:=]\s*\S+",
        re.IGNORECASE,
    ),
    # Cadenas largas que mezclan letras y números: claves, hashes, sesiones.
    re.compile(r"(?<![\w+/-])(?=[\w+/-]*\d)(?=[\w+/-]*[A-Za-z])[\w+/-]{32,}"),
)

EQUIPOS = (
    r"\b(?:srv|pc|lt|dc|db|fw)-[a-z0-9-]+\b",
    r"\b[\w-]+(?:\.[\w-]+)*\.(?:internal|local|lan|corp|corp\.example)\b",
)


@dataclass(frozen=True)
class Politica:
    externo_activado: bool = False
    equipos: tuple[re.Pattern[str], ...] = field(default_factory=lambda: compilar_equipos(EQUIPOS))

    @classmethod
    def desde_entorno(cls, entorno: Mapping[str, str] = os.environ) -> "Politica":
        extra = [p.strip() for p in entorno.get("PATRONES_EQUIPOS", "").split(";") if p.strip()]
        activado = entorno.get("EXTERNO_ACTIVADO", "no").strip().lower() in {"si", "sí"}
        return cls(externo_activado=activado, equipos=compilar_equipos([*EQUIPOS, *extra]))


@dataclass(frozen=True)
class Decision:
    ruta: str
    motivos: tuple[str, ...]


def compilar_equipos(patrones) -> tuple[re.Pattern[str], ...]:
    # Un patrón mal escrito falla aquí, al arrancar, y no deja pasar alertas.
    return tuple(re.compile(patron, re.IGNORECASE) for patron in patrones)


def datos_sensibles(texto: str, equipos: tuple[re.Pattern[str], ...]) -> tuple[str, ...]:
    """Devuelve por qué no puede salir el texto, nunca el dato en sí."""
    limpio = normalizar(texto)
    if len(limpio) > LONGITUD_MAXIMA:
        return ("demasiado_largo",)
    encontrados = []
    if IPV4.search(limpio) or IPV6.search(limpio):
        encontrados.append("ip")
    if CORREO.search(limpio):
        encontrados.append("correo")
    if DNI.search(limpio):
        encontrados.append("dni")
    if any(patron.search(limpio) for patron in SECRETOS):
        encontrados.append("token")
    if any(patron.search(limpio) for patron in equipos):
        encontrados.append("equipo_interno")
    return tuple(encontrados)


def elegir_ruta(texto: str, publica: bool, politica: Politica) -> Decision:
    motivos = []
    if not politica.externo_activado:
        motivos.append("externo_desactivado")
    if publica is not True:
        motivos.append("no_publica")
    motivos.extend(datos_sensibles(texto, politica.equipos))
    if motivos:
        return Decision(PROPIO, tuple(motivos))
    return Decision(EXTERNO, ("publica_sin_datos_sensibles",))
