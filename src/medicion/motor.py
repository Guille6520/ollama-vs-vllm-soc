"""Arranca un escenario y para antes el que hubiera.

uv run python -m medicion.motor vllm
uv run python -m medicion.motor ollama-paralelo --pasarela
uv run python -m medicion.motor parar
"""

import argparse
import subprocess

from triaje.cliente import MODELO

ESCENARIOS = ("ollama-defecto", "ollama-paralelo", "vllm")
MODELO_HF = "Qwen/Qwen3-1.7B"
REVISION_HF = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"


def compose(*argumentos: str) -> None:
    subprocess.run(["docker", "compose", *argumentos], check=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("escenario", choices=[*ESCENARIOS, "parar"])
    parser.add_argument("--pasarela", action="store_true", help="arranca también LiteLLM")
    args = parser.parse_args()

    compose("--profile", "*", "down")
    if args.escenario == "parar":
        return

    if args.escenario == "vllm":
        # Se descarga aparte: con una conexión lenta se pasaría del plazo de arranque.
        compose(
            "--profile", "vllm", "run", "--rm", "--no-deps", "--entrypoint", "hf",
            "vllm", "download", MODELO_HF, "--revision", REVISION_HF,
        )  # fmt: skip

    perfiles = ["--profile", args.escenario]
    if args.pasarela:
        perfiles += ["--profile", "pasarela"]
    compose(*perfiles, "up", "-d", "--wait")

    if args.escenario.startswith("ollama"):
        # Si el modelo ya está en el volumen, solo comprueba que esté al día.
        compose(
            "--profile", args.escenario, "exec", "-e", "OLLAMA_HOST=127.0.0.1:8000",
            args.escenario, "ollama", "pull", MODELO,
        )  # fmt: skip


if __name__ == "__main__":
    main()
