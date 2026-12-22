"""Hardware, versiones y estado de la GPU que acompañan a cada resultado."""

import hashlib
import json
import platform
import re
import subprocess
import threading
import time
from pathlib import Path

import httpx

from triaje.clasificador import INSTRUCCIONES, MAX_TOKENS_SALIDA
from triaje.cliente import MODELO

CAMPOS_GPU = {
    "memory.used": "vram_mib",
    "temperature.gpu": "temperatura_c",
    "clocks.sm": "frecuencia_mhz",
    "power.draw": "consumo_w",
}

METRICAS_VLLM = {
    "vllm:num_requests_waiting": "en_espera",
    "vllm:num_requests_running": "en_curso",
    "vllm:kv_cache_usage_perc": "uso_kv",
    "vllm:num_preemptions_total": "expulsiones",
}


def _ejecutar(*orden: str) -> str:
    return subprocess.run(
        orden, check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout.strip()


def _numero(texto: str) -> float | None:
    # nvidia-smi escribe [N/A] cuando la gráfica no da un dato.
    try:
        return float(texto)
    except ValueError:
        return None


def leer_gpu() -> dict[str, float | None]:
    salida = _ejecutar(
        "nvidia-smi", f"--query-gpu={','.join(CAMPOS_GPU)}", "--format=csv,noheader,nounits"
    )
    valores = [_numero(valor.strip()) for valor in salida.splitlines()[0].split(",")]
    return dict(zip(CAMPOS_GPU.values(), valores, strict=True))


def leer_metricas_vllm(texto: str) -> dict[str, float]:
    """Saca las métricas que interesan del formato de Prometheus."""
    encontradas = {}
    for linea in texto.splitlines():
        partes = re.match(r"([\w:]+)(?:\{.*\})?\s+(\S+)", linea)
        if partes and partes[1] in METRICAS_VLLM:
            nombre = METRICAS_VLLM[partes[1]]
            encontradas[nombre] = encontradas.get(nombre, 0.0) + float(partes[2])
    return encontradas


class Muestreador:
    """Lee la GPU, y las métricas de vLLM si las hay, mientras dura la prueba."""

    def __init__(self, url: str, con_metricas_vllm: bool, cada_s: float = 1.0) -> None:
        self.muestras: list[dict] = []
        self._url = url
        self._con_metricas = con_metricas_vllm
        self._cada_s = cada_s
        self._fin = threading.Event()
        self._hilo = threading.Thread(target=self._bucle, daemon=True)

    def __enter__(self) -> "Muestreador":
        self._inicio = time.perf_counter()
        self._hilo.start()
        return self

    def __exit__(self, *_) -> None:
        self._fin.set()
        self._hilo.join()

    def _bucle(self) -> None:
        while True:
            muestra = {"t_s": time.perf_counter() - self._inicio}
            try:
                muestra.update(leer_gpu())
                if self._con_metricas:
                    respuesta = httpx.get(f"{self._url}/metrics", timeout=5)
                    respuesta.raise_for_status()
                    muestra.update(leer_metricas_vllm(respuesta.text))
            except (subprocess.SubprocessError, OSError, httpx.HTTPError) as fallo:
                muestra["fallo"] = type(fallo).__name__
            self.muestras.append(muestra)
            if self._fin.wait(self._cada_s):
                return

    def maximo(self, campo: str) -> float | None:
        valores = [m[campo] for m in self.muestras if m.get(campo) is not None]
        return max(valores, default=None)


def comprobar_ollama_en_gpu(url: str) -> dict:
    """Se niega a medir si una parte del modelo ha acabado en la CPU."""
    cargados = httpx.get(f"{url}/api/ps", timeout=10).raise_for_status().json()["models"]
    if len(cargados) != 1:
        raise RuntimeError(f"Se esperaba un modelo cargado y hay {len(cargados)}")
    modelo = cargados[0]
    if modelo["size_vram"] < modelo["size"]:
        raise RuntimeError(f"Solo {modelo['size_vram']} de {modelo['size']} bytes están en la GPU")
    return modelo


def version_motor(url: str, escenario: str) -> str:
    ruta = "/version" if escenario == "vllm" else "/api/version"
    return httpx.get(f"{url}{ruta}", timeout=10).raise_for_status().json()["version"]


def describir(url: str, escenario: str, alertas: Path) -> dict:
    gpu, driver, vram = (
        _ejecutar(
            "nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"
        )
        .splitlines()[0]
        .split(", ")
    )
    servicios = json.loads(
        _ejecutar("docker", "compose", "--profile", escenario, "config", "--format", "json")
    )["services"]
    # Solo se guarda el motor: el servicio de LiteLLM lleva claves.
    servicio = servicios[escenario]
    return {
        "escenario": escenario,
        "gpu": gpu,
        "driver": driver,
        "vram_total": vram,
        "sistema": platform.platform(),
        "procesador": platform.processor(),
        "version_motor": version_motor(url, escenario),
        "imagen": servicio["image"],
        "parametros": servicio.get("command"),
        "variables": servicio.get("environment"),
        "modelo": MODELO,
        "max_tokens_salida": MAX_TOKENS_SALIDA,
        "sha256_alertas": hashlib.sha256(alertas.read_bytes()).hexdigest(),
        "sha256_instrucciones": hashlib.sha256(INSTRUCCIONES.encode()).hexdigest(),
    }


def guardar(carpeta: Path, nombre: str, datos: dict) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{nombre}_{time.strftime('%Y%m%d-%H%M%S')}.json"
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destino
