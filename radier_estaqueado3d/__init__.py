# -*- coding: utf-8 -*-
"""Radier estaqueado no PLAXIS 3D. Usa, sem copiar, o código das pastas vizinhas: estaca (estaca.plaxis3d) e radier (radier3d)."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def achar(pasta, pacote):
    """Pasta ao lado desta: C:\\Users\\User\\estaca, ou os repositórios clonados lado a lado."""
    p = RAIZ.parent / pasta
    if not (p / pacote / "__init__.py").is_file():
        raise SystemExit(f"Falta o código de {pasta}: não achei {p / pacote}.\n"
                         "Deixe as pastas estaca, radier e radier-estaqueado lado a lado.")
    return p


for _pasta, _pacote in (("estaca", "estaca/plaxis3d"), ("radier", "radier3d")):      # radier3d precisa de estaca.plaxis3d
    _p = str(achar(_pasta, _pacote))
    if _p not in sys.path:
        sys.path.append(_p)
