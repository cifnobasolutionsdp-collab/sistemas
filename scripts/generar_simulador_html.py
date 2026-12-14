"""Inserta en docs/simulador_cat.html las disposiciones de app/transparencia/disposiciones.py.

El simulador independiente (HTML/JS) replica el motor de app/transparencia/cat.py; la
lista de verificación de disposiciones se genera desde Python para que ambas versiones
muestren exactamente el mismo texto. Ejecutar después de modificar disposiciones.py:

    python scripts/generar_simulador_html.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app.transparencia.cat import FECHA_REFORMA  # noqa: E402
from app.transparencia.disposiciones import ENTIDADES, requisitos  # noqa: E402

HTML = RAIZ / "docs" / "simulador_cat.html"
ANTES = FECHA_REFORMA - timedelta(days=1)


def bloque() -> str:
    datos = {e: {"antes": requisitos(e, ANTES), "despues": requisitos(e, FECHA_REFORMA)} for e in ENTIDADES}
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    return (
        "// <DISPOSICIONES> (generado con scripts/generar_simulador_html.py a partir de "
        "app/transparencia/disposiciones.py)\n"
        f"const ENTIDADES = {j(ENTIDADES)};\n"
        f"const REQUISITOS = {j(datos)};\n"
        "// </DISPOSICIONES>"
    )


def main() -> None:
    texto = HTML.read_text(encoding="utf-8")
    nuevo, n = re.subn(r"// <DISPOSICIONES>.*?// </DISPOSICIONES>", lambda _: bloque(), texto, flags=re.S)
    if n != 1:
        raise SystemExit("No se encontró el bloque <DISPOSICIONES> en docs/simulador_cat.html")
    HTML.write_text(nuevo, encoding="utf-8")
    print(f"Actualizado {HTML.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
