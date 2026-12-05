#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mt_engines.py
Traducción automática multi-motor con garantía de resultado.

Cadena (en orden), con "motor pegajoso" (si uno funciona, se reutiliza):
  1. translators (UlionTse) — rotación de ~10 motores: bing, google, yandex,
     reverso, argos (LibreTranslate), mymemory, lingvanex, alibaba, iciba, youdao.
  2. LibreTranslate directo (instancia propia vía RXP_LIBRETRANSLATE_URL, o
     instancias públicas conocidas) — respaldo open-source.
  3. deep_translator MyMemory — último recurso en red.

Si TODO falla, el llamador aplica su diccionario local (nunca deja texto sin tocar).
"""

from __future__ import annotations

import json
import os
import urllib.request

try:
    import translators as ts
except Exception:  # pragma: no cover
    ts = None

try:
    from deep_translator import MyMemoryTranslator
except Exception:  # pragma: no cover
    MyMemoryTranslator = None

# locale del proyecto -> códigos candidatos por motor (se prueba en orden)
TARGET_CODES = {
    "esES": ["es"], "esMX": ["es"], "ptBR": ["pt"], "deDE": ["de"], "frFR": ["fr"],
    "ruRU": ["ru"], "koKR": ["ko"],
    "zhCN": ["zh-CHS", "zh", "zh-CN"],
    "zhTW": ["zh-Hant", "zh-TW", "zh-CHT"],
}

# Orden de motores de la librería translators (el primero que responda queda fijo)
TS_ENGINES = [
    "bing", "google", "yandex", "reverso", "argos",
    "mymemory", "lingvanex", "alibaba", "iciba", "youdao",
]

# Instancias LibreTranslate de respaldo (la primera es la propia si se configura)
LIBRE_INSTANCES = [
    os.environ.get("RXP_LIBRETRANSLATE_URL", "").rstrip("/"),
    "https://translate.terraprint.co",
    "https://lt.vern.cc",
]


class MachineTranslator:
    """Traduce texto garantizando el mayor número posible de intentos."""

    def __init__(self, locale: str) -> None:
        self.locale = locale
        self.codes = TARGET_CODES.get(locale, ["es"])
        self.sticky: str | None = None
        self.stats = {"ts": 0, "libre": 0, "mymemory": 0, "fail": 0}

    # ── 1) librería translators ──
    def _via_translators(self, text: str) -> str | None:
        if ts is None:
            return None
        order = ([self.sticky] if self.sticky else []) + [
            e for e in TS_ENGINES if e != self.sticky
        ]
        for engine in order:
            if not engine:
                continue
            for code in self.codes:
                try:
                    out = ts.translate_text(
                        text, translator=engine, from_language="en", to_language=code,
                        timeout=12, if_use_preacceleration=False, if_print_warning=False,
                    )
                except Exception:
                    continue
                if isinstance(out, str) and out.strip() and "using an older version" not in out:
                    self.sticky = engine
                    self.stats["ts"] += 1
                    return out.strip()
        return None

    # ── 2) LibreTranslate directo ──
    def _via_libre(self, text: str) -> str | None:
        target = "zh-Hant" if self.locale == "zhTW" else (
            "zh" if self.locale == "zhCN" else self.codes[0])
        payload = json.dumps({"q": text, "source": "en", "target": target, "format": "text"}).encode()
        for base in LIBRE_INSTANCES:
            if not base:
                continue
            try:
                req = urllib.request.Request(f"{base}/translate", data=payload, method="POST")
                req.add_header("Content-Type", "application/json")
                with urllib.request.urlopen(req, timeout=15) as r:
                    out = json.loads(r.read().decode()).get("translatedText")
                if out and str(out).strip():
                    self.stats["libre"] += 1
                    return str(out).strip()
            except Exception:
                continue
        return None

    # ── 3) MyMemory (deep_translator) ──
    def _via_mymemory(self, text: str) -> str | None:
        if MyMemoryTranslator is None:
            return None
        mm = f"{self.locale[:2]}-{self.locale[2:]}"
        try:
            out = MyMemoryTranslator(source="en-US", target=mm).translate(text)
            if out and out.strip():
                self.stats["mymemory"] += 1
                return out.strip()
        except Exception:
            pass
        return None

    def translate(self, text: str) -> str | None:
        """Devuelve la traducción o None si todos los motores fallaron."""
        for fn in (self._via_translators, self._via_libre, self._via_mymemory):
            out = fn(text)
            if out:
                return out
        self.stats["fail"] += 1
        return None
