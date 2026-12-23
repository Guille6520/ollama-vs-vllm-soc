"""Escribe en el README las cifras de los JSON guardados y dibuja el gráfico.

uv run python -m medicion.informe
"""

import json
import re
from pathlib import Path

from triaje.modelos import GRAVES

RAIZ = Path(__file__).parents[2]
NOMBRES = {
    "ollama-defecto": "Ollama por defecto",
    "ollama-paralelo": "Ollama con paralelismo",
    "vllm": "vLLM",
}
VECES_MINIMO = 1.5
P95_MAXIMO_S = 10
CARGAS = (1, 2, 4, 8, 16, 32)


def numero(valor: float, decimales: int = 1) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def leer(carpeta: Path, nombre: str) -> dict:
    encontrados = sorted(carpeta.glob(f"{nombre}_*.json"))
    if len(encontrados) != 1:
        raise RuntimeError(f"Se esperaba un {nombre} en {carpeta} y hay {len(encontrados)}")
    return json.loads(encontrados[0].read_text(encoding="utf-8"))


def niveles(carpeta: Path, escenario: str) -> dict[int, dict]:
    datos = leer(carpeta, f"carga_{escenario}")
    return {nivel["simultaneas"]: nivel["resumen"] for nivel in datos["niveles"]}


def fallos(resumen: dict) -> int:
    return resumen["peticiones"] - resumen["correctas"]


def compensa(vllm: dict, ollama: dict) -> bool:
    """La regla que fijé en la especificación antes de medir."""
    if fallos(vllm) > fallos(ollama):
        return False
    mas_rapido = vllm["peticiones_por_s"] >= VECES_MINIMO * ollama["peticiones_por_s"]
    sin_empeorar = vllm["latencia_p95_s"] <= ollama["latencia_p95_s"]
    cumple_plazo = vllm["latencia_p95_s"] <= P95_MAXIMO_S < ollama["latencia_p95_s"]
    return (mas_rapido and sin_empeorar) or cumple_plazo


def veces(vllm: dict, ollama: dict, decimales: int = 1) -> str:
    return numero(vllm["peticiones_por_s"] / ollama["peticiones_por_s"], decimales)


def tabla(cabecera: list[str], filas: list[list[str]]) -> str:
    lineas = [cabecera, ["---"] * len(cabecera), *filas]
    return "\n".join(f"| {' | '.join(linea)} |" for linea in lineas)


def bloque_respuesta(carga: dict, compacto: dict, aciertos: dict) -> str:
    vllm, ollama = carga["vllm"], carga["ollama-paralelo"]
    cumplen = [n for n in CARGAS if compensa(compacto[n], ollama[n])]
    desde = cumplen[0]
    if cumplen != list(CARGAS[CARGAS.index(desde) :]) or any(
        compensa(vllm[n], ollama[n]) for n in CARGAS
    ):
        raise RuntimeError("Los resultados han cambiado: hay que reescribir la respuesta")
    sin, con = aciertos["vLLM"], aciertos["vLLM con JSON compacto"]
    tokens = compacto[desde]["tokens_por_s"] / ollama[desde]["tokens_por_s"]
    return (
        f"**En mi portátil, vLLM compensa a partir de {desde} peticiones a la vez, y solo "
        f"activando su JSON compacto: atendió {veces(compacto[desde], ollama[desde])} veces las "
        f"peticiones de Ollama bien configurado, y {veces(compacto[32], ollama[32])} con 32. "
        f"Con 8 o menos me quedaría con Ollama, que es más sencillo.**\n\n"
        f"Sin el JSON compacto, vLLM también fue más rápido con 32 a la vez "
        f"({veces(vllm[32], ollama[32])} veces), pero falló {fallos(vllm[32])} de "
        f"{vllm[32]['peticiones']} respuestas y Ollama falló {fallos(ollama[32])}. "
        f"Según la regla que fijé antes de medir, eso es un no.\n\n"
        f"Dos avisos antes de quedarse con el titular:\n\n"
        f"- Con JSON compacto el modelo acertó la gravedad en {con['aciertos_gravedad']} de "
        f"{con['alertas']} alertas, y sin él en {sin['aciertos_gravedad']}. Con tan pocas "
        f"alertas no sé si es casualidad.\n"
        f"- Con {desde} peticiones la ventaja va justa. Si cuento tokens en vez de peticiones es "
        f"de {numero(tokens, 2)} veces, y mi mínimo era {numero(VECES_MINIMO)}."
    )


def bloque_velocidad(carga: dict) -> str:
    filas = []
    for simultaneas in CARGAS:
        for escenario, nombre in NOMBRES.items():
            r = carga[escenario][simultaneas]
            filas.append(
                [
                    str(simultaneas),
                    nombre,
                    numero(r["peticiones_por_s"], 2),
                    numero(r["latencia_p50_s"]) + " s",
                    numero(r["latencia_p95_s"]) + " s",
                    numero(r["primer_token_p95_s"], 2) + " s",
                    f"{fallos(r)} de {r['peticiones']}",
                ]
            )
    return tabla(
        [
            "Peticiones a la vez",
            "Motor",
            "Peticiones/s",
            "Latencia p50",
            "Latencia p95",
            "Primer token p95",
            "Fallos",
        ],
        filas,
    )


def bloque_regla(carga: dict, compacto: dict) -> str:
    ollama = carga["ollama-paralelo"]
    filas = []
    for simultaneas in CARGAS:
        fila = [str(simultaneas)]
        for vllm in (carga["vllm"], compacto):
            v, o = vllm[simultaneas], ollama[simultaneas]
            dicho = "**sí**" if compensa(v, o) else "no"
            fila.append(f"{dicho}: {veces(v, o, 2)} veces, {fallos(v)} fallos de {v['peticiones']}")
        filas.append(fila)
    tokens = [numero(compacto[n]["tokens_por_s"] / ollama[n]["tokens_por_s"], 2) for n in (16, 32)]
    return (
        tabla(["Peticiones a la vez", "vLLM", "vLLM con JSON compacto"], filas) + "\n\n"
        f"El JSON compacto también acorta las respuestas, y eso ayuda a vLLM. Si en vez de "
        f"peticiones cuento tokens por segundo, la ventaja es de {tokens[0]} veces con 16 y "
        f"{tokens[1]} con 32, así que no viene solo de ahí."
    )


def bloque_aciertos(aciertos: dict) -> str:
    filas = []
    for nombre, r in aciertos.items():
        filas.append(
            [
                nombre,
                f"{r['aciertos_categoria']} de {r['alertas']}",
                f"{r['aciertos_gravedad']} de {r['alertas']}",
                f"**{len(r['graves_sin_revision'])} de {r['graves']}**",
            ]
        )
    return tabla(["Motor", "Categoría", "Gravedad", "Graves sin revisión humana"], filas)


def bloque_revision(resultados: Path) -> str:
    """Qué pasaría si también se revisaran las medias. Se calcula con lo ya medido."""
    filas = []
    for escenario in ("ollama-paralelo", "vllm"):
        alertas = leer(resultados, f"aciertos_{escenario}")["alertas"]
        for regla, extra in (("La actual", ()), ("También las medias", ("media",))):
            revisadas = [
                a
                for a in alertas
                if a["motivos_revision"] or a["clasificacion"]["gravedad"] in extra
            ]
            graves = [a for a in alertas if a["gravedad_correcta"] in GRAVES]
            escapan = [a for a in graves if a not in revisadas]
            filas.append(
                [
                    NOMBRES[escenario],
                    regla,
                    f"{len(escapan)} de {len(graves)}",
                    f"{len(revisadas)} de {len(alertas)}",
                ]
            )
    return tabla(["Motor", "Qué se revisa", "Graves sin revisión", "Alertas a revisar"], filas)


def bloque_ajuste(resultados: Path) -> str:
    filas = []
    for ruta in (resultados / "ajuste-ollama").glob("*.json"):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        variables = datos["entorno"]["variables"]
        r = datos["niveles"][0]["resumen"]
        filas.append(
            [
                int(variables["OLLAMA_NUM_PARALLEL"]),
                variables["OLLAMA_CONTEXT_LENGTH"],
                "compartida" if variables.get("LLAMA_ARG_KV_UNIFIED") == "true" else "fija",
                numero(r["peticiones_por_s"], 2),
                numero(r["latencia_p95_s"]) + " s",
            ]
        )
    filas.sort(key=lambda fila: (fila[2] == "compartida", fila[0]))
    return tabla(
        ["Huecos", "Tokens por hueco", "Memoria", "Peticiones/s", "Latencia p95"],
        [[str(f[0]), *f[1:]] for f in filas],
    )


def bloque_esquema(resultados: Path) -> str:
    def ritmo(escenario: str) -> str:
        r = niveles(resultados / "sin-esquema", escenario)[32]
        return numero(r["peticiones"] / r["duracion_s"])

    return (
        f"Pensé que a Ollama lo frenaba tener que seguir el esquema JSON. Lo medí sin "
        f"esquema, con 32 a la vez y contando todas las respuestas: Ollama procesó "
        f"{ritmo('ollama-paralelo')} por segundo y vLLM {ritmo('vllm')}. La diferencia no viene "
        f"de ahí."
    )


ESTILO = """
  .fondo { fill: #ffffff } .texto { fill: #191919 } .suave { fill: #666666 }
  .linea { stroke: #e4e4e4 }
  .s0 { fill: #257de0 } .s1 { fill: #f47230 } .s2 { fill: #00b894 }
  .t0 { stroke: #257de0 } .t1 { stroke: #f47230 } .t2 { stroke: #00b894 }
  polyline { fill: none; stroke-width: 2; stroke-linejoin: round }
  .punto { stroke: #ffffff; stroke-width: 2 }
  text { font: 13px system-ui, -apple-system, "Segoe UI", sans-serif }
  .titulo { font-size: 16px; font-weight: 600 }
  @media (prefers-color-scheme: dark) {
    .fondo { fill: #191919 } .texto { fill: #efefef } .suave { fill: #9c9c9c }
    .linea { stroke: #333333 }
    .s0 { fill: #338ced } .s1 { fill: #e76624 } .s2 { fill: #00a888 }
    .t0 { stroke: #338ced } .t1 { stroke: #e76624 } .t2 { stroke: #00a888 }
    .punto { stroke: #191919 }
  }
"""


def grafico(carga: dict) -> str:
    ancho, base, alto = 720, 330, 230
    tope = 15

    def x(orden: int) -> float:
        return 80 + orden * 108

    def y(valor: float) -> float:
        return base - valor / tope * alto

    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} 390" role="img" '
        f'aria-labelledby="t">',
        '<title id="t">Peticiones por segundo de cada motor, de 1 a 32 a la vez</title>',
        f"<style>{ESTILO}</style>",
        f'<rect class="fondo" width="{ancho}" height="390" rx="8"/>',
        '<text class="texto titulo" x="24" y="32">Peticiones atendidas por segundo</text>',
    ]
    izquierda = 24.0
    for i, nombre in enumerate(NOMBRES.values()):
        partes.append(
            f'<rect class="s{i}" x="{izquierda:.0f}" y="50" width="12" height="12" rx="2"/>'
        )
        partes.append(f'<text class="suave" x="{izquierda + 18:.0f}" y="61">{nombre}</text>')
        izquierda += 40 + 7.2 * len(nombre)
    for valor in (0, 5, 10, 15):
        partes.append(
            f'<line class="linea" x1="52" x2="{x(5):.0f}" y1="{y(valor):.1f}" y2="{y(valor):.1f}"/>'
        )
        partes.append(
            f'<text class="suave" x="42" y="{y(valor) + 4:.1f}" text-anchor="end">{valor}</text>'
        )
    for orden, simultaneas in enumerate(CARGAS):
        partes.append(
            f'<text class="suave" x="{x(orden):.0f}" y="{base + 24}" '
            f'text-anchor="middle">{simultaneas}</text>'
        )
    partes.append(
        f'<text class="suave" x="{(x(0) + x(5)) / 2:.0f}" y="{base + 46}" '
        f'text-anchor="middle">Peticiones a la vez</text>'
    )
    for i, (escenario, nombre) in enumerate(NOMBRES.items()):
        valores = [carga[escenario][n]["peticiones_por_s"] for n in CARGAS]
        puntos = " ".join(f"{x(orden):.0f},{y(v):.1f}" for orden, v in enumerate(valores))
        partes.append(f'<polyline class="t{i}" points="{puntos}"/>')
        for orden, valor in enumerate(valores):
            partes.append(
                f'<circle class="s{i} punto" cx="{x(orden):.0f}" cy="{y(valor):.1f}" r="5">'
                f"<title>{nombre}, {CARGAS[orden]} a la vez: {numero(valor, 2)}</title></circle>"
            )
        partes.append(
            f'<text class="texto" x="{x(5) + 14:.0f}" y="{y(valores[-1]) + 4:.1f}">'
            f"{numero(valores[-1])}</text>"
        )
    partes.append("</svg>")
    return "\n".join(partes) + "\n"


def bloques(resultados: Path) -> dict[str, str]:
    carga = {escenario: niveles(resultados, escenario) for escenario in NOMBRES}
    compacto = niveles(resultados / "vllm-json-compacto", "vllm")
    aciertos = {
        nombre: leer(resultados, f"aciertos_{escenario}")["resumen"]
        for escenario, nombre in NOMBRES.items()
    }
    aciertos["vLLM con JSON compacto"] = leer(resultados / "vllm-json-compacto", "aciertos_vllm")[
        "resumen"
    ]
    return {
        "respuesta": bloque_respuesta(carga, compacto, aciertos),
        "velocidad": bloque_velocidad(carga),
        "regla": bloque_regla(carga, compacto),
        "aciertos": bloque_aciertos(aciertos),
        "revision": bloque_revision(resultados),
        "ajuste": bloque_ajuste(resultados),
        "esquema": bloque_esquema(resultados),
    }


def rellenar(texto: str, contenido: dict[str, str]) -> str:
    for nombre, bloque in contenido.items():
        marca = rf"(<!-- {nombre} -->\n).*?(\n<!-- /{nombre} -->)"
        texto, cambios = re.subn(marca, lambda m, b=bloque: m[1] + b + m[2], texto, flags=re.DOTALL)
        if cambios != 1:
            raise RuntimeError(f"El README debe tener una vez el bloque {nombre}")
    return texto


def main() -> None:
    resultados = RAIZ / "resultados"
    readme = RAIZ / "README.md"
    texto = rellenar(readme.read_text(encoding="utf-8"), bloques(resultados))
    readme.write_text(texto, encoding="utf-8", newline="\n")
    carga = {escenario: niveles(resultados, escenario) for escenario in NOMBRES}
    destino = RAIZ / "docs" / "peticiones_por_segundo.svg"
    destino.write_text(grafico(carga), encoding="utf-8", newline="\n")
    print("README y gráfico al día")


if __name__ == "__main__":
    main()
