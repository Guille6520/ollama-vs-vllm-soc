"""Clasifica las alertas de un JSONL a través de LiteLLM y muestra el resultado.

uv run --env-file .env python -m triaje datos/alertas.jsonl
"""

import os
import sys
from pathlib import Path

import httpx

from triaje.clasificador import clasificar
from triaje.cliente import por_litellm
from triaje.modelos import cargar_alertas
from triaje.politica import Politica


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m triaje RUTA_JSONL")
    clave = os.environ.get("LITELLM_MASTER_KEY")
    if not clave:
        sys.exit("Falta LITELLM_MASTER_KEY en .env")

    politica = Politica.desde_entorno()
    with httpx.Client(timeout=180) as cliente:
        enviar = por_litellm(cliente, "http://127.0.0.1:4000", clave)
        for etiquetada in cargar_alertas(Path(sys.argv[1])):
            resultado = clasificar(etiquetada.sin_etiquetas(), enviar, politica)
            c = resultado.clasificacion
            etiqueta = f"{c.categoria}/{c.gravedad}" if c else "sin clasificar"
            revision = ", ".join(resultado.motivos_revision) or "no"
            print(f"{resultado.id} [{resultado.ruta}] {etiqueta} | revisión: {revision}")


if __name__ == "__main__":
    main()
