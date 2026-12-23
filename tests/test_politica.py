import re

import pytest

from triaje.politica import (
    EXTERNO,
    LONGITUD_MAXIMA,
    PROPIO,
    Politica,
    datos_sensibles,
    elegir_ruta,
)

ACTIVA = Politica(externo_activado=True)
LIMPIO = "Aviso publicado: oleada de mensajes falsos de una empresa de paquetería."


def test_publica_y_limpia_sale_si_externo_esta_activado():
    assert elegir_ruta(LIMPIO, True, ACTIVA).ruta == EXTERNO


def test_por_defecto_nada_sale():
    assert elegir_ruta(LIMPIO, True, Politica()).ruta == PROPIO
    assert elegir_ruta(LIMPIO, True, Politica.desde_entorno({})).ruta == PROPIO


def test_privada_se_queda_aunque_este_limpia():
    assert elegir_ruta(LIMPIO, False, ACTIVA).ruta == PROPIO


@pytest.mark.parametrize("valor", ["si", "SI", " sí "])
def test_externo_se_activa_solo_con_un_si(valor):
    assert Politica.desde_entorno({"EXTERNO_ACTIVADO": valor}).externo_activado


@pytest.mark.parametrize("valor", ["", "no", "true", "1", "quizas"])
def test_cualquier_otro_valor_lo_deja_apagado(valor):
    assert not Politica.desde_entorno({"EXTERNO_ACTIVADO": valor}).externo_activado


@pytest.mark.parametrize(
    ("dato", "tipo"),
    [
        ("192.0.2.10", "ip"),
        ("192.0.2[.]10", "ip"),
        ("192.0.​2.10", "ip"),
        ("2001:db8::5", "ip"),
        ("2001:db8:44::19:", "ip"),
        ("IP:2001:db8::1", "ip"),
        ("src:2001:db8::1", "ip"),
        ("host_2001:db8::1", "ip"),
        ("a:2001:db8:0:0:0:0:0:1", "ip"),
        ("::1", "ip"),
        ("192.0.\u202e2.10", "ip"),
        ("ana@example.com", "correo"),
        ("ana[@]example[.]com", "correo"),
        ("00000000T", "dni"),
        ("00.000.000-T", "dni"),
        ("00000000A", "dni"),
        ("X0000000T", "dni"),
        ("AKIAIOSFODNN7EXAMPLE", "token"),
        ("password=ejemplo", "token"),
        ("pwd=ejemplo", "token"),
        ("pass: ejemplo", "token"),
        # Partidas en dos para que ningún buscador de claves las tome por reales.
        ("sk_live_" + "ejemplo" * 3, "token"),
        ("xoxb-" + "ejemplo" * 3, "token"),
        ("Authorization: Bearer abcdefghijkl123", "token"),
        ("-----BEGIN RSA PRIVATE KEY-----", "token"),
        ("SRV-WEB-02", "equipo_interno"),
        ("nominas.corp.example", "equipo_interno"),
        ("intranet.internal", "equipo_interno"),
    ],
)
def test_un_dato_sensible_impide_salir_aunque_sea_publica(dato, tipo):
    decision = elegir_ruta(f"{LIMPIO} Detalle: {dato}", True, ACTIVA)
    assert decision.ruta == PROPIO
    assert tipo in decision.motivos


@pytest.mark.parametrize("texto", ["a las 10:32:15", "el 22-12-2026", "1.240 intentos", LIMPIO])
def test_textos_normales_no_se_confunden_con_datos(texto):
    assert datos_sensibles(texto, ACTIVA.equipos) == ()


def test_un_texto_enorme_no_se_analiza_y_se_queda():
    assert elegir_ruta("a" * LONGITUD_MAXIMA, True, ACTIVA).ruta == EXTERNO
    decision = elegir_ruta("a" * (LONGITUD_MAXIMA + 1), True, ACTIVA)
    assert decision.ruta == PROPIO
    assert decision.motivos == ("demasiado_largo",)


def test_los_motivos_no_repiten_el_dato():
    decision = elegir_ruta("Contacto: ana@example.com", True, ACTIVA)
    assert "ana" not in " ".join(decision.motivos)


def test_patrones_de_equipos_desde_env():
    politica = Politica.desde_entorno(
        {"EXTERNO_ACTIVADO": "si", "PATRONES_EQUIPOS": r"\bcaja\d+\b; \btpv\d+\b"}
    )
    assert elegir_ruta("Fallo en TPV12", True, politica).ruta == PROPIO
    # Los que trae el código siguen activos.
    assert elegir_ruta("Fallo en SRV-01", True, politica).ruta == PROPIO


def test_un_patron_mal_escrito_falla_al_arrancar():
    with pytest.raises(re.error):
        Politica.desde_entorno({"PATRONES_EQUIPOS": "("})
