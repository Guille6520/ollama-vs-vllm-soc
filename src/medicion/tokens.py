"""Cuenta los tokens de cada alerta con el tokenizador real de Qwen3.

Sirve para saber si 2048 tokens de contexto bastan. Descarga unos 11 MB.

uv run python -m medicion.tokens
"""

from pathlib import Path

from tokenizers import Tokenizer

from triaje.clasificador import MAX_TOKENS_SALIDA, crear_mensajes
from triaje.modelos import cargar_alertas

REVISION = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"


def con_plantilla(mensajes: list[dict[str, str]]) -> str:
    """Formato de Qwen3 con el razonamiento apagado."""
    turnos = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in mensajes)
    return f"{turnos}<|im_start|>assistant\n<think>\n\n</think>\n\n"


def main() -> None:
    tokenizador = Tokenizer.from_pretrained("Qwen/Qwen3-1.7B", revision=REVISION)
    conteos = []
    for alerta in cargar_alertas(Path("datos/alertas.jsonl")):
        texto = con_plantilla(crear_mensajes(alerta.sin_etiquetas(), "00000000-00-000"))
        conteos.append((len(tokenizador.encode(texto).ids), alerta.id))
    mayor, id_mayor = max(conteos)
    print(f"Entrada más corta: {min(conteos)[0]} tokens")
    print(f"Entrada más larga: {mayor} tokens ({id_mayor})")
    print(f"Máximo con la respuesta: {mayor + MAX_TOKENS_SALIDA} de 2048")


if __name__ == "__main__":
    main()
