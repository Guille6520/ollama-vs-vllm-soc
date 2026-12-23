"""Prueba de carga contra el motor que esté arrancado.

uv run python -m medicion.carga vllm
"""

import argparse
import asyncio
import json
import random
import secrets
import time
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

import httpx

from medicion import entorno
from medicion.estadistica import Peticion, agrupar, resumir
from medicion.motor import ESCENARIOS
from triaje.clasificador import crear_mensajes, validar
from triaje.cliente import cuerpo_directo
from triaje.modelos import Alerta, cargar_alertas

# Peticiones simultáneas y total de cada repetición.
NIVELES = {1: 40, 2: 40, 4: 60, 8: 80, 16: 120, 32: 160}
REPETICIONES = 3
TIEMPO_MAXIMO_S = 300
SEMILLA = 2026


async def pedir(
    cliente: httpx.AsyncClient,
    url: str,
    alerta: Alerta,
    referencia: str,
    origen: float,
    tiempo_maximo_s: float = TIEMPO_MAXIMO_S,
    con_esquema: bool = True,
) -> Peticion:
    cuerpo = {
        **cuerpo_directo(crear_mensajes(alerta, referencia)),
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if not con_esquema:
        del cuerpo["response_format"]
    inicio = time.perf_counter()
    primer_token = None
    partes: list[str] = []
    uso: dict = {}
    error = None
    detalle = None
    try:
        async with asyncio.timeout(tiempo_maximo_s):
            async with cliente.stream(
                "POST", f"{url}/v1/chat/completions", json=cuerpo
            ) as respuesta:
                respuesta.raise_for_status()
                async for linea in respuesta.aiter_lines():
                    if not linea.startswith("data:"):
                        continue
                    dato = linea.removeprefix("data:").strip()
                    if dato == "[DONE]":
                        continue
                    trozo = json.loads(dato)
                    uso = trozo.get("usage") or uso
                    for opcion in trozo.get("choices", []):
                        texto = opcion["delta"].get("content")
                        if texto:
                            if primer_token is None:
                                primer_token = time.perf_counter() - inicio
                            partes.append(texto)
    except TimeoutError:
        error = "tiempo_agotado"
    except httpx.HTTPStatusError as fallo:
        error = "http"
        detalle = str(fallo.response.status_code)
    except (httpx.HTTPError, json.JSONDecodeError) as fallo:
        error = "conexion"
        detalle = type(fallo).__name__
    latencia = time.perf_counter() - inicio

    completo = "".join(partes)
    if error is None and validar(completo) is None:
        error = "json_no_valido"
        detalle = completo[:500]
    return Peticion(
        id_alerta=alerta.id,
        inicio_s=inicio - origen,
        latencia_s=latencia,
        primer_token_s=primer_token,
        tokens_entrada=uso.get("prompt_tokens", 0),
        tokens_salida=uso.get("completion_tokens", 0),
        error=error,
        detalle=detalle,
    )


async def lanzar(
    url: str,
    alertas: Sequence[Alerta],
    simultaneas: int,
    tiempo_maximo_s: float = TIEMPO_MAXIMO_S,
    con_esquema: bool = True,
) -> tuple[list[Peticion], float]:
    """Mantiene siempre el mismo número de peticiones en marcha."""
    pendientes = iter(alertas)
    # Distinta en cada tanda, para que el motor no reutilice alertas ya vistas.
    tanda = secrets.token_hex(4)
    hechas: list[Peticion] = []
    limites = httpx.Limits(max_connections=simultaneas)
    async with httpx.AsyncClient(timeout=None, limits=limites) as cliente:
        origen = time.perf_counter()

        async def trabajador(numero: int) -> None:
            for orden, alerta in enumerate(pendientes):
                referencia = f"{tanda}-{numero:02d}-{orden:03d}"
                hechas.append(
                    await pedir(
                        cliente, url, alerta, referencia, origen, tiempo_maximo_s, con_esquema
                    )
                )

        async with asyncio.TaskGroup() as grupo:
            for numero in range(simultaneas):
                grupo.create_task(trabajador(numero))
        duracion = time.perf_counter() - origen
    return hechas, duracion


def preparar_tanda(alertas: Sequence[Alerta], total: int, repeticion: int) -> list[Alerta]:
    """Mismo orden en todos los escenarios, distinto en cada repetición."""
    azar = random.Random(SEMILLA + repeticion)
    tanda: list[Alerta] = []
    while len(tanda) < total:
        tanda.extend(azar.sample(alertas, len(alertas)))
    return tanda[:total]


def esperar_enfriamiento(maximo_c: float, limite_s: float = 300) -> float | None:
    fin = time.monotonic() + limite_s
    while True:
        temperatura = entorno.leer_gpu()["temperatura_c"]
        if temperatura is None or temperatura <= maximo_c or time.monotonic() > fin:
            return temperatura
        time.sleep(5)


def medir_nivel(
    url: str,
    escenario: str,
    alertas: Sequence[Alerta],
    simultaneas: int,
    temperatura_c: float,
    con_esquema: bool = True,
) -> dict:
    inicial = esperar_enfriamiento(temperatura_c)
    calentamiento = preparar_tanda(alertas, max(4, simultaneas), -1)
    asyncio.run(lanzar(url, calentamiento, simultaneas, con_esquema=con_esquema))
    carga_ollama = None
    if escenario != "vllm":
        carga_ollama = entorno.comprobar_ollama_en_gpu(url)

    repeticiones = []
    detalle = []
    for repeticion in range(REPETICIONES):
        tanda = preparar_tanda(alertas, NIVELES[simultaneas], repeticion)
        with entorno.Muestreador(url, escenario == "vllm") as muestreador:
            peticiones, duracion = asyncio.run(
                lanzar(url, tanda, simultaneas, con_esquema=con_esquema)
            )
        repeticiones.append((peticiones, duracion))
        resumen = resumir(peticiones, duracion)
        detalle.append(
            {
                "resumen": resumen,
                "vram_max_mib": muestreador.maximo("vram_mib"),
                "temperatura_max_c": muestreador.maximo("temperatura_c"),
                "muestras": muestreador.muestras,
                "peticiones": [asdict(p) for p in peticiones],
            }
        )
        print(
            f"{simultaneas} simultáneas, repetición {repeticion + 1}: "
            f"{resumen['peticiones_por_s']:.2f} peticiones/s, errores {resumen['errores']}"
        )
    return {
        "simultaneas": simultaneas,
        "temperatura_inicial_c": inicial,
        "resumen": agrupar(repeticiones),
        "vram_max_mib": max((d["vram_max_mib"] or 0 for d in detalle), default=0) or None,
        "ollama_cargado": carga_ollama,
        "repeticiones": detalle,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("escenario", choices=ESCENARIOS)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--alertas", type=Path, default=Path("datos/alertas.jsonl"))
    parser.add_argument("--resultados", type=Path, default=Path("resultados"))
    parser.add_argument("--niveles", type=int, nargs="+", choices=NIVELES, default=list(NIVELES))
    parser.add_argument("--temperatura", type=float, default=60, help="espera hasta bajar de aquí")
    parser.add_argument(
        "--sin-esquema",
        action="store_true",
        help="no obliga a escribir JSON; sirve para ver cuánto cuesta obligar",
    )
    args = parser.parse_args()

    alertas = [alerta.sin_etiquetas() for alerta in cargar_alertas(args.alertas)]
    datos = {
        "tipo": "carga",
        "completa": False,
        "fecha": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "entorno": entorno.describir(args.url, args.escenario, args.alertas),
        "tiempo_maximo_s": TIEMPO_MAXIMO_S,
        "con_esquema": not args.sin_esquema,
        "niveles": [],
    }
    try:
        for simultaneas in args.niveles:
            datos["niveles"].append(
                medir_nivel(
                    args.url,
                    args.escenario,
                    alertas,
                    simultaneas,
                    args.temperatura,
                    not args.sin_esquema,
                )
            )
        datos["completa"] = args.niveles == list(NIVELES)
    finally:
        # Si algo se rompe a medias, lo medido se guarda marcado como incompleto.
        destino = entorno.guardar(args.resultados, f"carga_{args.escenario}", datos)
        print(f"Guardado en {destino}")


if __name__ == "__main__":
    main()
