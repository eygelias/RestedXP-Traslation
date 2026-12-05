#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_polestar_names.py
Extrae nombres de entidades por ID desde los datos de Polestar (release ZIP):

  - Polestar_Codex/Npcs*.lua, Items*.lua, Quests*.lua, Objects*.lua
        -> nombres EN por ID  (formato: "<id>\\t<campos>\\t<name>" en cadenas Register)
  - Polestar_<locale>/Names.lua  -> nombres localizados por ID y tipo
        (chunks R("<kind>", lo, hi, [[ <id>\\t<name> ... ]]))
  - Codex/Zones1.lua, Factions1.lua, Recipes1.lua, Spells1.lua -> extras

Los %XX del formato se decodifican. Salida: database/polestar_names.json con
{ "npc": {"<id>": {"en": ..., "esES": ..., ...}}, "item": ..., "quest": ...,
  "object": ..., "zone": ..., ... }
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT = BASE_DIR / "database" / "polestar_names.json"

# tipo Polestar -> sección de nuestro traductor (None = extra aparte)
SECTION_MAP = {"npc": "npcs", "item": "items", "quest": "quests", "object": "objects",
               "zone": "zones", "faction": "factions", "recipe": "recipes",
               "spell": "spells", "rare": "npcs", "mount": "mounts", "pet": "pets"}

PCT = re.compile(r"%([0-9A-Fa-f]{2})")


def unescape(s: str) -> str:
    return PCT.sub(lambda m: chr(int(m.group(1), 16)), s)


REGISTER_RE = re.compile(r'C\.Register\("([a-z]+)",\s*"((?:[^"\\]|\\.)*)"')
CHUNK_RE = re.compile(r'R\("([a-z]+)",\s*\d+,\s*\d+,\s*\[\[(.*?)\]\]', re.DOTALL)
TICKER_RE = re.compile(r'^(\d+)\t(.*)$')


def parse_codex_en(data: bytes) -> dict:
    """Codex: Register(kind, "<id>\\t<campos...>\\t<name>\\n...") -> {id: name}"""
    out = {}
    text = data.decode("utf-8", "replace")
    for m in REGISTER_RE.finditer(text):
        body = m.group(2).encode().decode("unicode_escape")
        for line in body.split("\n"):
            if "\t" not in line:
                continue
            parts = line.split("\t")
            try:
                eid = int(parts[0])
            except ValueError:
                continue
            name = parts[-1].strip()
            if name:
                out[eid] = unescape(name)
    return out


def parse_names_locale(data: bytes) -> dict:
    """Names.lua: R(kind, lo, hi, [[id\\tname ...]]) -> {kind: {id: name}}"""
    out: dict = {}
    text = data.decode("utf-8", "replace")
    for m in CHUNK_RE.finditer(text):
        kind = m.group(1)
        bucket = out.setdefault(kind, {})
        for line in m.group(2).split("\n"):
            t = TICKER_RE.match(line)
            if t:
                bucket[int(t.group(1))] = unescape(t.group(2).strip())
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", default=r"C:\Users\ELIA\rxpbuild\Polestar-0.4.4.2.zip")
    args = ap.parse_args()

    zf = zipfile.ZipFile(args.zip)
    names = zf.namelist()

    # 1) inglés desde el Codex
    en_by_kind: dict = {}
    codex_files = {
        "npc": "Npcs", "item": "Items", "quest": "Quests", "object": "Objects",
        "zone": "Zones", "faction": "Factions", "recipe": "Recipes", "spell": "Spells",
        "mount": "Mounts", "pet": "Pets", "rare": "Rares",
    }
    for kind, pref in codex_files.items():
        bucket = {}
        for n in names:
            base = n.rsplit("/", 1)[-1]
            if n.startswith("Polestar_Codex/") and base.startswith(pref) and base.endswith(".lua") and base != "Meta.lua":
                bucket.update(parse_codex_en(zf.read(n)))
        if bucket:
            en_by_kind[kind] = bucket
            print(f"Codex {kind:8}: {len(bucket)} nombres EN")

    # 2) localizados desde cada pack de idioma
    locales = {}
    for n in names:
        m = re.match(r"Polestar_([a-z]{2}[A-Z]{2})/Names\.lua$", n)
        if m:
            locales[m.group(1)] = n
    print("\npacks de idioma:", sorted(locales))

    result: dict = {}
    for loc, path in sorted(locales.items()):
        by_kind = parse_names_locale(zf.read(path))
        for kind, rows in by_kind.items():
            sect = SECTION_MAP.get(kind, kind)
            target = result.setdefault(sect, {})
            for eid, nm in rows.items():
                cell = target.setdefault(str(eid), {})
                cell[loc] = nm
        counts = {k: len(v) for k, v in by_kind.items()}
        print(f"  {loc}: {counts}")

    # 3) fusionar EN por id
    for kind, rows in en_by_kind.items():
        sect = SECTION_MAP.get(kind, kind)
        target = result.setdefault(sect, {})
        for eid, nm in rows.items():
            cell = target.setdefault(str(eid), {})
            cell.setdefault("en", nm)
            if not cell.get("en"):
                cell["en"] = nm

    total = sum(len(v) for v in result.values())
    print(f"\nTOTAL entidades: {total} | secciones: { {k: len(v) for k, v in result.items()} }")
    # muestra
    for sect in ("quests", "npcs", "items"):
        if result.get(sect):
            k = sorted(result[sect], key=int)[:3]
            for eid in k:
                print(f"  {sect}[{eid}]: {result[sect][eid]}")

    OUT.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"\nEscrito: {OUT} ({OUT.stat().st_size / 1048576:.2f} MB)")


if __name__ == "__main__":
    main()
