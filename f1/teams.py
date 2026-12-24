"""Lista as equipes do banco e o nome de arquivo esperado para o logo de cada uma.

    python -m f1.teams
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from f1 import db

LOGOS = Path(__file__).resolve().parent.parent / "dashboard" / "static" / "teams"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def main() -> int:
    con = db.connect()
    teams = [r[0] for r in con.execute("SELECT DISTINCT team FROM results WHERE team IS NOT NULL ORDER BY team")]
    if not teams:
        print("Nenhuma equipe no banco ainda. Rode a coleta primeiro.")
        return 1
    print(f"Coloque os logos em: {LOGOS}\n")
    for team in teams:
        found = next((f.name for ext in (".svg", ".png", ".webp") if (f := LOGOS / f"{slug(team)}{ext}").exists()), None)
        print(f"{'ok      ' if found else 'faltando'}  {team:<28} -> {slug(team)}.svg (ou .png)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
