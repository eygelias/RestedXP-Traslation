#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_client_quests.py
Extrae los TÍTULOS DE MISIÓN localizados de las cachés WDB del cliente
(magic WQST, ficheros questcache.wdb). Es la verdad de terreno: son los
textos exactos que el juego muestra.

Formato hallado (build 71309):
  - el registro lleva los campos fijos y luego las cadenas pegadas
  - el título va primero; el texto del objetivo empieza justo después,
    en mayúscula y SIN espacio (el título va en Title Case, así que la
    primera transición minúscula->MAYÚSCULA pegada marca la frontera)

Salida: database/client_quests_<locale>.json  { "<id>": "Título", ... }
"""
from __future__ import annotations

import argparse
import json
import re
import struct
from pathlib import Path

DEFAULT_WOW = r"C:\Program Files (x86)\World of Warcraft\_forever_"
BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "database"

TEXT_RUN = re.compile(rb"[\x20-\x7e\xc3][\x20-\x7e\x80-\xbf\xc2-\xf4]{8,}")
BOUND = re.compile("[a-záéíóúñüöä?!]([A-ZÁÉÍÓÚÑÜÖÄ¡¿])")


def parse_container(path: Path):
    data = path.read_bytes()
    if len(data) < 24:
        return None, []
    magic = data[0:4][::-1].decode("ascii", "replace")
    pos = 24
    records = []
    while pos + 8 <= len(data):
        rid, length = struct.unpack_from("<ii", data, pos)
        pos += 8
        if length == 0:
            break
        records.append((rid, data[pos:pos + length]))
        pos += length
    return magic, records


def extract_title(buf: bytes):
    run = ""
    for m in TEXT_RUN.finditer(buf):
        if m.start() < 430:
            continue
        try:
            s = m.group().decode("utf-8")
        except UnicodeDecodeError:
            continue
        if sum(c.isalpha() for c in s) < 6:
            continue
        run = s
        break
    if not run:
        return None
    m = BOUND.search(run)
    if m and 3 <= m.start(1) <= 90:
        return run[: m.start(1)].strip()
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Extrae títulos de misión del WDB del cliente")
    ap.add_argument("--wow", default=DEFAULT_WOW)
    args = ap.parse_args()
    wow = Path(args.wow)
    wdb_root = wow / "Cache" / "WDB"
    if not wdb_root.is_dir():
        print(f"No encuentro {wdb_root}")
        return 1

    OUT_DIR.mkdir(exist_ok=True)
    total = 0
    for wdb in sorted(wdb_root.rglob("questcache.wdb")):
        locale = wdb.parent.name
        magic, records = parse_container(wdb)
        if magic != "WQST":
            continue
        titles = {}
        for qid, buf in records:
            t = extract_title(buf)
            if t:
                titles[str(qid)] = t
        out = OUT_DIR / f"client_quests_{locale}.json"
        out.write_text(json.dumps(titles, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  {locale}: {len(titles)}/{len(records)} títulos -> {out.name}")
        total += len(titles)
    print(f"Total: {total} títulos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
