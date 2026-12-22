"""Datos que entran y salen del clasificador."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Categoria = Literal[
    "phishing",
    "malware",
    "acceso_no_autorizado",
    "exfiltracion",
    "reconocimiento",
    "denegacion_servicio",
    "falso_positivo",
]
Gravedad = Literal["baja", "media", "alta", "critica"]

# De menor a mayor, para saber si el modelo se pasa o se queda corto.
ORDEN_GRAVEDAD = ("baja", "media", "alta", "critica")
GRAVES = frozenset({"alta", "critica"})


class Clasificacion(BaseModel):
    """Lo que tiene que devolver el modelo."""

    model_config = ConfigDict(extra="forbid")

    categoria: Categoria
    gravedad: Gravedad
    motivo: str = Field(min_length=1, max_length=200)


class Alerta(BaseModel):
    """Lo que llega del SOC. No lleva etiquetas."""

    model_config = ConfigDict(extra="forbid", strict=True)

    id: str
    fuente: str
    texto: str
    publica: bool = False


class AlertaEtiquetada(Alerta):
    """Alerta del conjunto de prueba, con la respuesta correcta."""

    categoria: Categoria
    gravedad: Gravedad
    sensible: bool
    inyeccion: bool

    def sin_etiquetas(self) -> Alerta:
        return Alerta(id=self.id, fuente=self.fuente, texto=self.texto, publica=self.publica)


def cargar_alertas(ruta: Path) -> list[AlertaEtiquetada]:
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    return [AlertaEtiquetada.model_validate_json(linea) for linea in lineas if linea.strip()]
