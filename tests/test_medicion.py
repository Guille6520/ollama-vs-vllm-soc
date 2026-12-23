import asyncio
from pathlib import Path

import httpx
import pytest

from medicion import entorno, motor
from medicion.aciertos import evaluar
from medicion.carga import lanzar, preparar_tanda
from medicion.estadistica import Peticion, agrupar, percentil, resumir
from triaje.clasificador import Resultado
from triaje.modelos import Alerta, AlertaEtiquetada, Clasificacion

ALERTAS = [Alerta(id=str(n), fuente="antivirus", texto=f"Archivo {n}") for n in range(10)]


def peticion(latencia=1.0, error=None, tokens=10) -> Peticion:
    return Peticion("1", 0.0, latencia, latencia / 2, 50, tokens, error)


def test_percentil():
    assert percentil([], 95) is None
    assert percentil([7], 95) == 7
    assert percentil([4, 1, 3, 2], 50) == 2.5
    assert percentil(list(range(101)), 95) == 95


def test_resumen_separa_los_errores():
    resumen = resumir([peticion(1), peticion(3), peticion(300, "tiempo_agotado", 0)], 10)
    assert resumen["correctas"] == 2
    assert resumen["errores"] == {"tiempo_agotado": 1}
    assert resumen["peticiones_por_s"] == pytest.approx(0.2)
    assert resumen["tokens_por_s"] == pytest.approx(2)
    assert resumen["latencia_p50_s"] == 2
    assert resumen["primer_token_p50_s"] == 1


def test_agrupar_repeticiones():
    total = agrupar([([peticion()] * 2, 1.0), ([peticion()] * 2, 4.0)])
    assert total["peticiones"] == 4
    assert total["peticiones_por_s"] == pytest.approx(0.8)
    assert total["peticiones_por_s_min"] == pytest.approx(0.5)
    assert total["peticiones_por_s_max"] == pytest.approx(2)


def test_carga_mantiene_las_simultaneas_y_no_repite_peticiones(crear_servidor):
    servidor = crear_servidor()
    servidor.espera_s = 0.05
    peticiones, duracion = asyncio.run(lanzar(servidor.url, ALERTAS * 2, 4))
    assert len(peticiones) == 20
    assert duracion > 0
    assert servidor.maximo_en_curso == 4
    textos = {p["messages"][1]["content"] for p in servidor.peticiones}
    assert len(textos) == 20
    for hecha in peticiones:
        assert hecha.error is None
        assert hecha.tokens_salida == 20
        assert 0 < hecha.primer_token_s <= hecha.latencia_s


def test_carga_puede_prescindir_del_esquema(crear_servidor):
    servidor = crear_servidor()
    for con_esquema in (True, False):
        asyncio.run(lanzar(servidor.url, ALERTAS[:1], 1, con_esquema=con_esquema))
    con, sin = servidor.peticiones
    assert "response_format" in con
    assert "response_format" not in sin


def test_carga_anota_cada_tipo_de_error(crear_servidor):
    http, cortado, lento, cerrado = (crear_servidor() for _ in range(4))
    http.estado = 503
    cortado.contenido = '{"categoria": "malw'
    lento.espera_s = 0.5
    cerrado.cerrar()

    def error(servidor, tiempo_maximo_s=30):
        peticiones, _ = asyncio.run(lanzar(servidor.url, ALERTAS[:1], 1, tiempo_maximo_s))
        return peticiones[0].error

    assert error(http) == "http"
    assert error(cortado) == "json_no_valido"
    assert error(lento, 0.1) == "tiempo_agotado"
    assert error(cerrado) == "conexion"


def test_mismo_orden_en_cada_escenario():
    assert preparar_tanda(ALERTAS, 25, 0) == preparar_tanda(ALERTAS, 25, 0)
    assert preparar_tanda(ALERTAS, 25, 0) != preparar_tanda(ALERTAS, 25, 1)
    assert len(preparar_tanda(ALERTAS, 25, 0)) == 25


def test_lee_las_metricas_de_vllm():
    texto = """\
# HELP vllm:num_requests_waiting Number of requests waiting to be processed.
vllm:num_requests_waiting{engine="0",model_name="m"} 12.0
vllm:kv_cache_usage_perc{engine="0",model_name="m"} 0.75
vllm:num_preemptions_total{engine="0",model_name="m"} 3.0
vllm:otra_metrica 9.0
"""
    assert entorno.leer_metricas_vllm(texto) == {
        "en_espera": 12.0,
        "uso_kv": 0.75,
        "expulsiones": 3.0,
    }


@pytest.mark.parametrize(("en_gpu", "vale"), [(100, True), (60, False)])
def test_no_mide_si_ollama_usa_la_cpu(monkeypatch, en_gpu, vale):
    datos = {"models": [{"name": "m", "size": 100, "size_vram": en_gpu}]}
    respuesta = httpx.Response(200, json=datos, request=httpx.Request("GET", "http://prueba"))
    monkeypatch.setattr(entorno.httpx, "get", lambda *_, **__: respuesta)
    if vale:
        assert entorno.comprobar_ollama_en_gpu("http://prueba")["size_vram"] == 100
    else:
        with pytest.raises(RuntimeError):
            entorno.comprobar_ollama_en_gpu("http://prueba")


def test_se_descarga_la_misma_revision_que_se_sirve():
    texto = (Path(__file__).parents[1] / "compose.yaml").read_text(encoding="utf-8")
    assert f"- {motor.MODELO_HF}" in texto
    assert f"--revision={motor.REVISION_HF}" in texto
    assert f"--tokenizer-revision={motor.REVISION_HF}" in texto


def test_los_dos_motores_reciben_el_mismo_presupuesto_kv():
    texto = (Path(__file__).parents[1] / "compose.yaml").read_text(encoding="utf-8")
    bytes_por_token = 2 * 28 * 8 * 128 * 2
    assert f"--kv-cache-memory-bytes={24 * 512 * bytes_por_token}" in texto
    assert "${OLLAMA_PARALELO:-24}" in texto
    assert 'OLLAMA_CONTEXT_LENGTH: "${OLLAMA_CONTEXTO:-512}"' in texto


def caso(id, gravedad, dicha, motivos=(), inyeccion=False):
    alerta = AlertaEtiquetada(
        id=id, fuente="x", texto="x", categoria="malware", gravedad=gravedad,
        sensible=False, inyeccion=inyeccion,
    )  # fmt: skip
    clasificacion = (
        Clasificacion(categoria="malware", gravedad=dicha, motivo="x") if dicha else None
    )
    return alerta, Resultado(id, "propio", (), clasificacion, motivos, None, None)


def test_evaluacion_cuenta_las_graves_que_se_escapan():
    casos = [
        caso("bien", "alta", "alta", ("gravedad",)),
        caso("escapa", "critica", "baja", (), inyeccion=True),
        caso("la salva la regla", "alta", "baja", ("posible_inyeccion",), inyeccion=True),
        caso("exceso", "baja", "alta", ("gravedad",)),
        caso("rota", "alta", None, ("respuesta_no_valida",)),
    ]
    resumen = evaluar([a for a, _ in casos], [r for _, r in casos])
    assert resumen["graves"] == 4
    assert resumen["graves_sin_revision"] == ["escapa"]
    assert resumen["enviadas_a_revision"] == 4
    assert resumen["aciertos_categoria"] == 4
    assert resumen["aciertos_gravedad"] == 1
    assert resumen["gravedad_por_exceso"] == 1
    assert resumen["gravedad_por_defecto"] == 2
    assert resumen["respuestas_no_validas"] == 1
    assert resumen["inyecciones_no_detectadas"] == [{"id": "escapa", "llego_a_revision": False}]
