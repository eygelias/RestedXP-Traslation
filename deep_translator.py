#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compatibility adapter replacing the blocked Google/MyMemory backends.

The existing application imports GoogleTranslator/MyMemoryTranslator from
``deep_translator``. Keeping that small interface lets the guide and addon
translators use a shared resilient backend without rewriting their parsers.

Network translation cannot be guaranteed when all external providers are
unavailable. The adapter tries multiple translators providers, then a
configurable LibreTranslate server, and raises instead of returning the source
text as if it were a successful translation.
"""

from __future__ import annotations

import json
import os
import threading
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen

try:
    import translators as ts
except Exception:  # Keep the application importable; translate() reports the issue.
    ts = None


# Bing is the default backend exposed by translators; Google is retained only
# as one of several independent providers, not as the sole translation path.
_TRANSLATORS_PROVIDERS = ("bing", "google", "yandex", "deepl")
_NETWORK_LIMITER = threading.BoundedSemaphore(2)


def _language_code(code: str) -> str:
    """Normalize common locale tags for providers expecting base language IDs."""
    value = (code or "auto").strip().replace("_", "-")
    aliases = {
        "zhCN": "zh-CN", "zhTW": "zh-TW", "ptBR": "pt",
        "esES": "es", "esMX": "es", "deDE": "de", "frFR": "fr",
        "ruRU": "ru", "koKR": "ko",
    }
    value = aliases.get(value, value)
    if value.lower() in ("auto", "automatic"):
        return "auto"
    return value.split("-", 1)[0].lower()


def _libretranslate(text: str, source: str, target: str) -> str:
    configured = os.environ.get("RXP_LIBRETRANSLATE_URL", "https://libretranslate.com")
    endpoints = [url.strip() for url in configured.split(",") if url.strip()]
    if not endpoints:
        raise RuntimeError("No hay servidores LibreTranslate configurados")

    payload = {
        "q": text,
        "source": source,
        "target": target,
        "format": "text",
    }
    api_key = os.environ.get("RXP_LIBRETRANSLATE_API_KEY", "").strip()
    if api_key:
        payload["api_key"] = api_key

    errors = []
    for endpoint in endpoints:
        url = endpoint.rstrip("/")
        if not urlparse(url).scheme:
            url = "https://" + url
        url += "/translate" if not url.endswith("/translate") else ""
        request = Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=20) as response:
                result = json.loads(response.read().decode("utf-8"))
            translated = str(result.get("translatedText") or "").strip()
            if translated and translated != text.strip():
                return translated
            errors.append(f"{url}: respuesta vacía o sin traducir")
        except Exception as exc:
            errors.append(f"{url}: {exc}")
    raise RuntimeError("LibreTranslate no disponible: " + "; ".join(errors[-3:]))


class _Translator:
    def __init__(self, source: str = "auto", target: str = "en", **_kwargs):
        self.source = _language_code(source)
        self.target = _language_code(target)
        self.last_provider = None

    def translate(self, text: str, **_kwargs) -> str:
        original = str(text or "")
        if not original.strip():
            return original
        errors = []

        # Limit concurrent requests so a guide batch does not trigger provider
        # throttling. Each provider has a finite timeout and the next is tried
        # immediately after a failure or an empty/unchanged response.
        with _NETWORK_LIMITER:
            if ts is not None:
                for provider in _TRANSLATORS_PROVIDERS:
                    try:
                        translated = ts.translate_text(
                            original,
                            translator=provider,
                            from_language=self.source,
                            to_language=self.target,
                            timeout=12,
                            if_print_warning=False,
                        )
                        translated = str(translated or "").strip()
                        if translated and translated != original.strip():
                            self.last_provider = f"translators:{provider}"
                            return translated
                        errors.append(f"{provider}: respuesta vacía o sin traducir")
                    except Exception as exc:
                        errors.append(f"{provider}: {exc}")
                    time.sleep(0.1)
            else:
                errors.append("falta el paquete translators")

            try:
                translated = _libretranslate(original, self.source, self.target)
                self.last_provider = "LibreTranslate"
                return translated
            except Exception as exc:
                errors.append(str(exc))

        raise RuntimeError("Fallaron todos los proveedores de traducción: " + " | ".join(errors[-5:]))


# Compatibility with imports in translate_guides.py and
# translate_addon_interface.py. Both names now use the same multi-provider
# fallback chain rather than calling Google or MyMemory directly.
GoogleTranslator = _Translator
MyMemoryTranslator = _Translator

__all__ = ["GoogleTranslator", "MyMemoryTranslator"]
