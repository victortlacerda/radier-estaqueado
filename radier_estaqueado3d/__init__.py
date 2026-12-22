# -*- coding: utf-8 -*-
"""Radier estaqueado no PLAXIS 3D. Usa, sem copiar, o código dos modeladores vizinhos: estacas3d e radier3d."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _achar(pasta, pacote):
    """Pasta vizinha (C:\\Users\\User\\estacas) ou dentro do clone de plaxis3d-automacao vizinho."""
    lugares = (RAIZ.parent / pasta, RAIZ.parent / "plaxis3d-automacao" / pasta)
    for p in lugares:
        if (p / pacote / "__init__.py").is_file():
            return str(p)
    raise SystemExit(f"Falta o código de {pasta} ({pacote}). Procurei em:\n  " + "\n  ".join(map(str, lugares))
                     + "\nDeixe as pastas estacas, radier e radier-estaqueado lado a lado.")


for _pasta, _pacote in (("estacas", "estacas3d"), ("radier", "radier3d")):      # radier3d precisa de estacas3d
    _p = _achar(_pasta, _pacote)
    if _p not in sys.path:
        sys.path.append(_p)
