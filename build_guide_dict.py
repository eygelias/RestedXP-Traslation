#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_guide_dict.py
Genera database/descriptions_esMX.json y descriptions_esES.json (diccionario base
del texto de guías) a partir de:
  - guide_text_es.GUIDE_ES   (traducciones curadas)
  - familias por patrón      (Fly/Hearth/Travel/Teleport/Return/Grind a <Zona>)
Sobre las claves reales recolectadas de las guías (guide_strings.json).
Las zonas se dejan en inglés: después el motor las traduce con su tabla de zonas.
"""
import json
import re
import sys
from pathlib import Path

BASE = Path(r"repo-extract\RestedXP-Traslation-main")
sys.path.insert(0, str(BASE))
from guide_text_es import GUIDE_ES  # noqa: E402

frec = json.loads(Path("guide_strings.json").read_text(encoding="utf-8"))

FAMILIES = [
    (re.compile(r"^Fly to (.+)$"), "Vuela a {}"),
    (re.compile(r"^Hearth to (.+)$"), "Piedra de hogar a {}"),
    (re.compile(r"^Travel to (.+)$"), "Viaja a {}"),
    (re.compile(r"^Travel toward (.+)$"), "Viaja hacia {}"),
    (re.compile(r"^Travel towards (.+)$"), "Viaja hacia {}"),
    (re.compile(r"^Teleport to (.+)$"), "Teletransporte a {}"),
    (re.compile(r"^Return to (.+)$"), "Regresa a {}"),
    (re.compile(r"^Grind to (.+)$"), "Farmea hasta {}"),
    (re.compile(r"^Get the (.+)$"), "Consigue la {}"),
]

out = {}
sin_trad = []
LOOT = re.compile(r"^(\*?)(\.?)\s*Loot\s+(him|her|it|them)\b.*$", re.IGNORECASE)

for key in frec:
    if key in GUIDE_ES:
        out[key] = GUIDE_ES[key]
        continue
    m = LOOT.match(key)
    if m:
        star, dot, who = m.groups()
        obj = "sus" if who.lower() == "them" else "su"
        out[key] = f"{star}{dot} Despoja {obj}"
        continue
    hit = False
    for pat, tpl in FAMILIES:
        m = pat.match(key)
        if m:
            out[key] = tpl.format(m.group(1))
            hit = True
            break
    if not hit:
        sin_trad.append(key)

BASE.joinpath("database").mkdir(exist_ok=True)
for locale in ("esMX", "esES"):
    path = BASE / "database" / f"descriptions_{locale}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"escrito {path.name}: {len(out)} entradas")

total = sum(frec.values())
cubierto = sum(n for k, n in frec.items() if k in out)
print(f"\nclaves: {len(out)}/{len(frec)} | cobertura de apariciones: {cubierto}/{total} ({100*cubierto/total:.1f}%)")
print(f"sin traducir (quedan para red): {len(sin_trad)} claves, {sum(frec[k] for k in sin_trad)} apariciones")
print("ejemplos sin traducir:")
for k in sorted(sin_trad, key=lambda x: -frec[x])[:15]:
    print(f"  {frec[k]:>4}x {k[:90]!r}")
