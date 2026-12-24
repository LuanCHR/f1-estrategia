"""Cores das equipes. As conhecidas usam a cor da própria equipe; as demais ganham uma cor estável
gerada a partir do nome (a mesma equipe tem sempre a mesma cor)."""

from __future__ import annotations

import colorsys
import zlib

KNOWN = [
    ("ferrari", "#E8002D"), ("mercedes", "#27F4D2"), ("red bull", "#3671C6"), ("mclaren", "#FF8000"),
    ("aston", "#229971"), ("alpine", "#00A1E8"), ("williams", "#64C4FF"), ("haas", "#B6BABD"),
    ("racing bulls", "#6692FF"), ("audi", "#F50537"), ("cadillac", "#A7ADB5"),
]


def team_color(team: str | None) -> str:
    name = (team or "").lower()
    for key, color in KNOWN:
        if key in name:
            return color
    hue = (zlib.crc32(name.encode()) % 360) / 360
    r, g, b = colorsys.hls_to_rgb(hue, 0.6, 0.55)
    return f"#{int(r * 255):02X}{int(g * 255):02X}{int(b * 255):02X}"
