import pytest

from medicion.informe import NOMBRES, RAIZ, bloques, compensa, grafico, niveles, rellenar

RESULTADOS = RAIZ / "resultados"


def test_las_cifras_del_readme_salen_de_los_json():
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert rellenar(readme, bloques(RESULTADOS)) == readme


def test_el_grafico_esta_al_dia():
    carga = {escenario: niveles(RESULTADOS, escenario) for escenario in NOMBRES}
    guardado = (RAIZ / "docs" / "peticiones_por_segundo.svg").read_text(encoding="utf-8")
    assert guardado == grafico(carga)


def resumen(ritmo, p95, correctas=100):
    return {
        "peticiones": 100,
        "correctas": correctas,
        "peticiones_por_s": ritmo,
        "latencia_p95_s": p95,
    }


@pytest.mark.parametrize(
    ("vllm", "ollama", "esperado"),
    [
        (resumen(3, 2), resumen(2, 2), True),
        (resumen(2.9, 2), resumen(2, 2), False),
        (resumen(3, 2.1), resumen(2, 2), False),
        (resumen(2, 10), resumen(2, 10.1), True),
        (resumen(9, 1, correctas=99), resumen(2, 20), False),
    ],
)
def test_regla_de_compensa(vllm, ollama, esperado):
    assert compensa(vllm, ollama) is esperado
