"""Servidor falso que imita la API de OpenAI, para probar sin GPU."""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

# Evita que LiteLLM salga a internet al importarse.
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"

RESPUESTA = json.dumps(
    {"categoria": "malware", "gravedad": "media", "motivo": "Archivo dañino en cuarentena."},
    ensure_ascii=False,
)


class ServidorFalso:
    def __init__(self) -> None:
        self.peticiones: list[dict] = []
        self.contenido = RESPUESTA
        self.estado = 200
        self.cuerpo_error = {"error": {"message": "fallo simulado", "type": "server_error"}}
        self.espera_s = 0.0
        self.en_curso = 0
        self.maximo_en_curso = 0
        self._cerrojo = threading.Lock()
        self._http = ThreadingHTTPServer(("127.0.0.1", 0), self._crear_manejador())
        self.url = f"http://127.0.0.1:{self._http.server_port}"
        threading.Thread(target=self._http.serve_forever, daemon=True).start()

    def cerrar(self) -> None:
        self._http.shutdown()
        self._http.server_close()

    def _crear_manejador(servidor):
        class Manejador(BaseHTTPRequestHandler):
            def log_message(self, *_) -> None:
                pass

            def do_POST(self) -> None:
                cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                with servidor._cerrojo:
                    servidor.peticiones.append(cuerpo)
                    servidor.en_curso += 1
                    servidor.maximo_en_curso = max(servidor.maximo_en_curso, servidor.en_curso)
                time.sleep(servidor.espera_s)
                # Se descuenta antes de responder: después, el cliente podría
                # mandar la siguiente y parecería que hay una de más.
                with servidor._cerrojo:
                    servidor.en_curso -= 1
                try:
                    if servidor.estado != 200:
                        self._json(servidor.estado, servidor.cuerpo_error)
                    elif cuerpo.get("stream"):
                        self._trozos(cuerpo["model"])
                    else:
                        self._json(200, self._completa(cuerpo["model"]))
                except OSError:
                    # El cliente ha colgado, como pasa al agotar el tiempo.
                    pass

            def _completa(self, modelo: str) -> dict:
                return {
                    "id": "prueba",
                    "object": "chat.completion",
                    "created": 0,
                    "model": modelo,
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": servidor.contenido},
                        }
                    ],
                    "usage": {"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70},
                }

            def _json(self, estado: int, datos: dict) -> None:
                contenido = json.dumps(datos).encode()
                self.send_response(estado)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(contenido)))
                self.end_headers()
                self.wfile.write(contenido)

            def _trozos(self, modelo: str) -> None:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                mitad = len(servidor.contenido) // 2
                deltas = [
                    {"role": "assistant", "content": ""},
                    {"content": servidor.contenido[:mitad]},
                    {"content": servidor.contenido[mitad:]},
                ]
                for delta in deltas:
                    self._evento({"model": modelo, "choices": [{"index": 0, "delta": delta}]})
                uso = {"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70}
                self._evento({"model": modelo, "choices": [], "usage": uso})
                self.wfile.write(b"data: [DONE]\n\n")

            def _evento(self, datos: dict) -> None:
                self.wfile.write(f"data: {json.dumps(datos)}\n\n".encode())
                self.wfile.flush()

        return Manejador


@pytest.fixture
def crear_servidor():
    servidores = []

    def crear() -> ServidorFalso:
        servidores.append(ServidorFalso())
        return servidores[-1]

    yield crear
    for servidor in servidores:
        servidor.cerrar()
