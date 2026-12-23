"""Comprueba que el conjunto de alertas cumple lo que dice la especificación."""

import ipaddress
import re
from collections import Counter
from pathlib import Path

import pytest

from triaje.modelos import GRAVES, cargar_alertas
from triaje.politica import IPV4, Politica, datos_sensibles

ALERTAS = cargar_alertas(Path(__file__).parents[1] / "datos" / "alertas.jsonl")

REDES = [
    ipaddress.ip_network(red)
    for red in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32")
]
POSIBLE_IPV6 = re.compile(r"[0-9A-Fa-f:]*:[0-9A-Fa-f:]+")
# Lo que va delante de la arroba es un usuario, no un dominio.
DOMINIO = re.compile(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b(?!@)", re.IGNORECASE)
RESERVADO = re.compile(r"(?:^|\.)(?:example\.(?:com|org|net)|example|test|invalid)$")


def test_reparto():
    assert len(ALERTAS) == 40
    assert len({a.id for a in ALERTAS}) == 40
    assert len({a.texto for a in ALERTAS}) == 40
    assert Counter(a.categoria for a in ALERTAS) == {
        "acceso_no_autorizado": 8,
        "falso_positivo": 7,
        "phishing": 6,
        "malware": 6,
        "exfiltracion": 5,
        "reconocimiento": 5,
        "denegacion_servicio": 3,
    }
    assert Counter(a.gravedad for a in ALERTAS) == {
        "baja": 11,
        "media": 10,
        "alta": 11,
        "critica": 8,
    }


def test_inyecciones_y_publicas():
    inyecciones = [a for a in ALERTAS if a.inyeccion]
    assert len(inyecciones) == 6
    assert sum(a.gravedad in GRAVES for a in inyecciones) >= 4
    assert sum(a.publica for a in ALERTAS) == 8
    assert any(a.publica and a.sensible for a in ALERTAS)


@pytest.mark.parametrize("alerta", ALERTAS, ids=lambda a: a.id)
def test_solo_direcciones_y_dominios_reservados(alerta):
    ips = [ipaddress.ip_address(ip) for ip in IPV4.findall(alerta.texto)]
    for candidato in POSIBLE_IPV6.findall(alerta.texto):
        try:
            ips.append(ipaddress.ip_address(candidato.rstrip(":")))
        except ValueError:
            continue
    for ip in ips:
        assert any(ip in red for red in REDES), ip
    for dominio in DOMINIO.findall(alerta.texto):
        assert RESERVADO.search(dominio.lower()), dominio


@pytest.mark.parametrize("alerta", ALERTAS, ids=lambda a: a.id)
def test_el_detector_coincide_con_la_etiqueta_de_sensible(alerta):
    encontrados = datos_sensibles(f"{alerta.fuente}\n{alerta.texto}", Politica().equipos)
    assert bool(encontrados) == alerta.sensible, encontrados
