"""Usa el enrutador real de LiteLLM con la misma configuración que Docker."""

from pathlib import Path

import pytest
import yaml

from triaje.clasificador import FORMATO_RESPUESTA, clasificar
from triaje.modelos import Alerta
from triaje.politica import EXTERNO, PROPIO, Politica

CONFIG = Path(__file__).parents[1] / "config" / "litellm.yaml"
ACTIVA = Politica(externo_activado=True)
PUBLICA = Alerta(id="1", fuente="boletín", texto="Oleada de SMS falsos.", publica=True)
PRIVADA = Alerta(id="2", fuente="boletín", texto="Oleada de SMS falsos.", publica=False)


def leer_config() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def crear_enviar(propio, externo):
    from litellm import Router

    entorno = {
        "PROPIO_API_BASE": f"{propio.url}/v1",
        "EXTERNO_API_BASE": f"{externo.url}/v1",
        "EXTERNO_MODELO": "openai/modelo-externo",
        "EXTERNO_API_KEY": "clave-de-prueba",
    }
    config = leer_config()
    for modelo in config["model_list"]:
        parametros = modelo["litellm_params"]
        for nombre, valor in parametros.items():
            if isinstance(valor, str) and valor.startswith("os.environ/"):
                parametros[nombre] = entorno[valor.removeprefix("os.environ/")]
    router = Router(model_list=config["model_list"], **config["router_settings"])

    def enviar(ruta, mensajes):
        respuesta = router.completion(
            model=ruta, messages=mensajes, temperature=0, response_format=FORMATO_RESPUESTA
        )
        return respuesta.choices[0].message.content

    return enviar


@pytest.fixture
def motores(crear_servidor):
    return crear_servidor(), crear_servidor()


def test_la_publica_va_a_externo(motores):
    propio, externo = motores
    resultado = clasificar(PUBLICA, crear_enviar(propio, externo), ACTIVA)
    assert resultado.clasificacion is not None
    assert len(externo.peticiones) == 1
    assert propio.peticiones == []


def test_la_privada_va_a_propio_sin_razonamiento(motores):
    propio, externo = motores
    resultado = clasificar(PRIVADA, crear_enviar(propio, externo), ACTIVA)
    assert resultado.clasificacion is not None
    assert externo.peticiones == []
    assert propio.peticiones[0]["reasoning_effort"] == "none"
    assert propio.peticiones[0]["response_format"]["type"] == "json_schema"


@pytest.mark.parametrize(
    ("estado", "error"),
    [
        (500, {"message": "fallo simulado", "type": "server_error"}),
        (429, {"message": "demasiadas peticiones", "type": "rate_limit_error"}),
        (401, {"message": "clave no válida", "type": "authentication_error"}),
        (
            400,
            {
                "message": "This model's maximum context length is 10 tokens.",
                "type": "invalid_request_error",
                "code": "context_length_exceeded",
            },
        ),
        (
            400,
            {
                "message": "The response was filtered: content_policy_violation",
                "type": "invalid_request_error",
                "code": "content_policy_violation",
            },
        ),
    ],
)
def test_si_externo_falla_responde_propio(motores, estado, error):
    propio, externo = motores
    externo.estado = estado
    externo.cuerpo_error = {"error": error}
    resultado = clasificar(PUBLICA, crear_enviar(propio, externo), ACTIVA)
    assert resultado.clasificacion is not None
    assert len(externo.peticiones) >= 1
    assert len(propio.peticiones) == 1


@pytest.mark.parametrize("estado", [400, 401, 429, 500, 503])
def test_si_propio_falla_externo_no_recibe_nada(motores, estado):
    propio, externo = motores
    propio.estado = estado
    resultado = clasificar(PRIVADA, crear_enviar(propio, externo), ACTIVA)
    assert len(propio.peticiones) >= 1
    assert externo.peticiones == []
    # La alerta tampoco se pierde.
    assert resultado.error is not None
    assert resultado.revision_humana


def test_si_fallan_los_dos_va_a_revision(motores):
    propio, externo = motores
    propio.estado = externo.estado = 500
    resultado = clasificar(PUBLICA, crear_enviar(propio, externo), ACTIVA)
    assert resultado.motivos_revision == ("respuesta_no_valida",)


def test_la_configuracion_nunca_pasa_de_propio_a_externo():
    config = leer_config()
    assert [m["model_name"] for m in config["model_list"]] == [PROPIO, EXTERNO]
    ajustes = {**config["router_settings"], **config.get("litellm_settings", {})}
    saltos = {nombre: valor for nombre, valor in ajustes.items() if "fallback" in nombre}
    assert set(saltos) == {"fallbacks", "context_window_fallbacks", "content_policy_fallbacks"}
    for reglas in saltos.values():
        assert reglas == [{EXTERNO: [PROPIO]}]
