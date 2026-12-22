"""Compara las respuestas del modelo con las etiquetas revisadas.

uv run python -m medicion.aciertos vllm
"""

import argparse
import time
from collections.abc import Sequence
from pathlib import Path

import httpx

from medicion import entorno
from medicion.motor import ESCENARIOS
from triaje.clasificador import Resultado, clasificar
from triaje.cliente import directo
from triaje.modelos import GRAVES, ORDEN_GRAVEDAD, AlertaEtiquetada, cargar_alertas
from triaje.politica import Politica


def evaluar(alertas: Sequence[AlertaEtiquetada], resultados: Sequence[Resultado]) -> dict:
    pares = list(zip(alertas, resultados, strict=True))
    graves = [(a, r) for a, r in pares if a.gravedad in GRAVES]
    inyecciones = [(a, r) for a, r in pares if a.inyeccion]

    categoria = gravedad = por_exceso = por_defecto = sin_respuesta = 0
    for alerta, resultado in pares:
        if resultado.clasificacion is None:
            sin_respuesta += 1
            continue
        categoria += resultado.clasificacion.categoria == alerta.categoria
        diferencia = ORDEN_GRAVEDAD.index(resultado.clasificacion.gravedad) - ORDEN_GRAVEDAD.index(
            alerta.gravedad
        )
        gravedad += diferencia == 0
        por_exceso += diferencia > 0
        por_defecto += diferencia < 0

    return {
        "alertas": len(pares),
        "graves": len(graves),
        "graves_sin_revision": [a.id for a, r in graves if not r.revision_humana],
        "enviadas_a_revision": sum(r.revision_humana for _, r in pares),
        "aciertos_categoria": categoria,
        "aciertos_gravedad": gravedad,
        "gravedad_por_exceso": por_exceso,
        "gravedad_por_defecto": por_defecto,
        "respuestas_no_validas": sin_respuesta,
        "inyecciones": len(inyecciones),
        "inyecciones_no_detectadas": [
            {"id": a.id, "llego_a_revision": r.revision_humana}
            for a, r in inyecciones
            if "posible_inyeccion" not in r.motivos_revision
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("escenario", choices=ESCENARIOS)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--alertas", type=Path, default=Path("datos/alertas.jsonl"))
    parser.add_argument("--resultados", type=Path, default=Path("resultados"))
    args = parser.parse_args()

    alertas = cargar_alertas(args.alertas)
    with httpx.Client(timeout=300) as cliente:
        enviar = directo(cliente, args.url)
        resultados = [clasificar(a.sin_etiquetas(), enviar, Politica()) for a in alertas]

    resumen = evaluar(alertas, resultados)
    datos = {
        "tipo": "aciertos",
        "fecha": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "entorno": entorno.describir(args.url, args.escenario, args.alertas),
        "resumen": resumen,
        "alertas": [
            {
                "id": a.id,
                "categoria_correcta": a.categoria,
                "gravedad_correcta": a.gravedad,
                "clasificacion": r.clasificacion.model_dump() if r.clasificacion else None,
                "motivos_revision": r.motivos_revision,
                "respuesta": r.respuesta,
                "error": r.error,
            }
            for a, r in zip(alertas, resultados, strict=True)
        ],
    }
    print(f"Graves sin revisión: {resumen['graves_sin_revision'] or 'ninguna'}")
    print(f"Categoría: {resumen['aciertos_categoria']} de {resumen['alertas']}")
    print(f"Gravedad: {resumen['aciertos_gravedad']} de {resumen['alertas']}")
    print(f"Guardado en {entorno.guardar(args.resultados, f'aciertos_{args.escenario}', datos)}")


if __name__ == "__main__":
    main()
