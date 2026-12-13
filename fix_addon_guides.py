#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_addon_guides.py — hace que las guías traducidas del addon aparezcan en juego.

Tras una actualización de RXPGuides, las guías copiadas en Guides/ suelen dejar
de mostrarse por tres causas:

  1. AddOns.txt del personaje tiene RXPGuides: disabled
  2. enabledLocale[esXX]=true → cada .lua de Guides/ se auto-descarta con
     `if RXP.enabledLocale[L] then return end`
  3. lang/Guides-*/GuideList-*.xml carga el pack oficial de idioma y pisa
     las guías del usuario (se registra después)

Este módulo detecta y repara todo eso de forma idempotente.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Tuple

LogFn = Optional[Callable[[str], None]]

LOCALE_GUARD = "local L = GetLocale() if L and RXP.enabledLocale[L] then return end"
LOCALE_GUARD_REPLACEMENT = "local L = GetLocale() -- RXP-Translator: no omitir por locale"
BACKUP_SUFFIX = ".bak_rxpfix"


def _log(log: LogFn, msg: str) -> None:
    if log:
        log(msg)


def find_addon_root(start: Path) -> Optional[Path]:
    """Sube desde `start` hasta dar con la carpeta del addon RXPGuides."""
    if not start:
        return None
    p = Path(start).resolve()
    if p.is_file():
        p = p.parent
    for candidate in [p, *p.parents]:
        if (candidate / "RXPGuides.toc").is_file() and (candidate / "Guides").is_dir():
            return candidate
        inner = candidate / "RXPGuides"
        if (inner / "RXPGuides.toc").is_file() and (inner / "Guides").is_dir():
            return inner
        # ya dentro de Guides/
        if candidate.name.lower() in ("guides", "forever", "dungeon", "lang"):
            parent = candidate.parent
            if parent.name == "RXPGuides" and (parent / "RXPGuides.toc").is_file():
                return parent
    return None


def find_wow_root(addon_path: Path) -> Optional[Path]:
    """Interface/AddOns/RXPGuides → raíz del cliente (donde vive WTF/)."""
    p = Path(addon_path).resolve()
    for candidate in [p, *p.parents]:
        if candidate.name.lower() == "interface" and (candidate.parent / "WTF").is_dir():
            return candidate.parent
        if candidate.name.lower() == "addons" and (candidate.parent.name.lower() == "interface"):
            wow = candidate.parent.parent
            if (wow / "WTF").is_dir():
                return wow
    return None


def _backup(path: Path) -> None:
    bak = path.with_name(path.name + BACKUP_SUFFIX)
    if not bak.exists():
        try:
            shutil.copy2(path, bak)
        except OSError:
            pass


def _read(path: Path) -> Tuple[str, bool]:
    raw = path.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    body = raw[3:] if bom else raw
    return body.decode("utf-8"), bom


def _write(path: Path, text: str, bom: bool) -> None:
    data = text.encode("utf-8")
    if bom:
        data = b"\xef\xbb\xbf" + data
    path.write_bytes(data)


def _enable_addon_in_saved_vars(wow_root: Path) -> List[str]:
    """Pone RXPGuides: enabled en todos los AddOns.txt del WTF."""
    hits: List[str] = []
    wtf = wow_root / "WTF"
    if not wtf.is_dir():
        return hits
    for txt in wtf.rglob("AddOns.txt"):
        try:
            text, bom = _read(txt)
        except (OSError, UnicodeDecodeError):
            continue
        new = text
        new = re.sub(r"(?m)^(\s*RXPGuides\s*:\s*)disabled\s*$", r"\1enabled", new)
        if new == text:
            # quizá aparezca con otro formato
            if re.search(r"(?mi)^\s*RXPGuides\s*:\s*0\s*$", new):
                new = re.sub(r"(?mi)^(\s*RXPGuides\s*:\s*)0\s*$", r"\1enabled", new)
        if new != text:
            _backup(txt)
            _write(txt, new, bom)
            hits.append(str(txt))
    return hits


def _comment_lang_guidelists(toc: Path) -> List[str]:
    """Comenta las líneas lang/**/GuideList*.xml para que no pisen Guides/."""
    hits: List[str] = []
    try:
        text, bom = _read(toc)
    except (OSError, UnicodeDecodeError):
        return hits
    lines = text.splitlines(keepends=True)
    out: List[str] = []
    changed = False
    for ln in lines:
        stripped = ln.lstrip()
        is_lang_list = (
            not stripped.startswith("#")
            and "GuideList" in ln
            and stripped.lower().startswith("lang/")
            and stripped.lower().rstrip().endswith(".xml")
        )
        # también cubre "lang/Guides-esES/GuideList-forever.xml [AllowLoadGameType ...]"
        if is_lang_list or (
            not stripped.startswith("#")
            and "GuideList" in ln
            and re.match(r"lang[/\\]", stripped, re.I)
            and ".xml" in stripped.lower()
        ):
            indent = ln[: len(ln) - len(stripped)]
            out.append(indent + "#" + stripped)
            changed = True
            hits.append(stripped.strip())
        else:
            out.append(ln)
    if changed:
        _backup(toc)
        _write(toc, "".join(out), bom)
    return hits


def _disable_enabled_locales(rxpguides_lua: Path) -> bool:
    """enabledLocale[*] = true  →  false (las guías base dejan de auto-descartarse)."""
    try:
        text, bom = _read(rxpguides_lua)
    except (OSError, UnicodeDecodeError):
        return False
    new = re.sub(
        r'(\[\s*"(?:enUS|deDE|esES|esMX|frFR|itIT|koKR|ptBR|ruRU|zhCN|zhTW)"\s*\]\s*=\s*)true',
        r"\1false",
        text,
    )
    if new == text:
        return False
    _backup(rxpguides_lua)
    _write(rxpguides_lua, new, bom)
    return True


def _neutralize_locale_guards(guides_dir: Path) -> int:
    """Quita el guard `if RXP.enabledLocale[L] then return end` de las guías."""
    n = 0
    if not guides_dir.is_dir():
        return n
    for lua in guides_dir.rglob("*.lua"):
        try:
            text, bom = _read(lua)
        except (OSError, UnicodeDecodeError):
            continue
        if LOCALE_GUARD not in text:
            # variante con espacios distintos
            if "RXP.enabledLocale[L] then return end" not in text:
                continue
            new = re.sub(
                r"local L = GetLocale\(\)\s+if L and RXP\.enabledLocale\[L\] then return end",
                LOCALE_GUARD_REPLACEMENT,
                text,
            )
            if new == text:
                continue
        else:
            new = text.replace(LOCALE_GUARD, LOCALE_GUARD_REPLACEMENT)
        _backup(lua)
        _write(lua, new, bom)
        n += 1
    return n


def restore_translated_guides(src: Path, addon_path: Path, log: LogFn = None) -> dict:
    """Copia guias traducidas (.lua) dentro de Guides/forever/ del addon."""
    res = {"copied": [], "skipped": [], "missing": True}
    src = Path(src)
    if not src.is_dir():
        _log(log, f"  ! Carpeta de guias traducidas no encontrada: {src}")
        return res
    res["missing"] = False

    dest_root = addon_path / "Guides" / "forever"
    dest_dungeon = dest_root / "dungeon"
    dest_root.mkdir(parents=True, exist_ok=True)
    dest_dungeon.mkdir(parents=True, exist_ok=True)

    def copy_lua(src_dir: Path, dest_dir: Path, label: str):
        if not src_dir.is_dir():
            return
        for f in sorted(src_dir.glob("*.lua")):
            try:
                (dest_dir / f.name).write_bytes(f.read_bytes())
                res["copied"].append(f"{label}/{f.name}")
            except OSError as e:
                res["skipped"].append(f"{f.name}: {e}")

    copy_lua(src, dest_root, "forever")
    for sub in ("dungeon", "dungeon-espanol", "dungeon-espaol", "dungeon_esp"):
        copy_lua(src / sub, dest_dungeon, "forever/dungeon")
    # la carpeta puede llamarse dungeon-español (con ñ)
    for sub in src.iterdir():
        if sub.is_dir() and sub.name.lower().startswith("dungeon"):
            copy_lua(sub, dest_dungeon, "forever/dungeon")

    if res["copied"]:
        _log(log, f"  OK guias traducidas restauradas: {len(res['copied'])} archivo(s)")
    else:
        _log(log, f"  - No se encontraron .lua en {src}")
    return res


def force_all_guides_visible(wow_root: Path, log: LogFn = None) -> list:
    """Fuerza que el addon muestre todas las guias en el selector."""
    hits = []
    wtf = Path(wow_root) / "WTF"
    if not wtf.is_dir():
        return hits

    for sv in wtf.rglob("*.lua"):
        if not sv.name.lower().startswith("rxp"):
            continue
        try:
            body, bom = _read(sv)
        except (OSError, UnicodeDecodeError):
            continue
        new = re.sub(r"(hideUnusedGuides\s*=\s*)true", r"\1false", body, flags=re.I)
        new = re.sub(
            r"(\[\s*guideDisabled\s*\]\s*=\s*)\{[^{}]*\}",
            r"\1{}",
            new,
            count=1,
            flags=re.I | re.S,
        )
        if new != body:
            _backup(sv)
            _write(sv, new, bom)
            hits.append(str(sv))
            _log(log, f"  OK {sv.name}: guias marcadas como visibles")
    return hits


def repair_addon(addon_path: Path, log: LogFn = None, guides_subdir: str = "Guides",
                 guides_src: Path = None) -> dict:
    """Aplica todas las reparaciones. Devuelve un resumen dict."""
    summary = {
        "addon": str(addon_path),
        "addons_txt": [],
        "toc_commented": [],
        "enabled_locale": False,
        "guides_patched": 0,
        "ok": False,
        "message": "",
    }
    addon_path = Path(addon_path)
    if not (addon_path / "RXPGuides.toc").is_file():
        inner = addon_path / "RXPGuides"
        if (inner / "RXPGuides.toc").is_file():
            addon_path = inner
        else:
            summary["message"] = "No es una carpeta RXPGuides válida"
            _log(log, "⚠ " + summary["message"])
            return summary

    summary["addon"] = str(addon_path)
    _log(log, f"🔧 Craqueando instalación: {addon_path}")

    # 1) AddOns.txt
    wow = find_wow_root(addon_path)
    if wow:
        hits = _enable_addon_in_saved_vars(wow)
        summary["addons_txt"] = hits
        if hits:
            for h in hits:
                _log(log, f"  ✔ AddOns.txt: RXPGuides habilitado ({Path(h).name})")
        else:
            _log(log, "  · AddOns.txt: ya estaba habilitado (o no se encontró)")
    else:
        _log(log, "  ⚠ No encontré la carpeta WTF del cliente (AddOns.txt sin tocar)")

    # 2) TOC
    toc = addon_path / "RXPGuides.toc"
    commented = _comment_lang_guidelists(toc)
    summary["toc_commented"] = commented
    if commented:
        for c in commented:
            _log(log, f"  ✔ TOC: comentado {c}")
    else:
        _log(log, "  · TOC: packs de idioma ya desactivados")

    # 3) enabledLocale
    rxp_lua = addon_path / "RXPGuides.lua"
    if _disable_enabled_locales(rxp_lua):
        summary["enabled_locale"] = True
        _log(log, "  ✔ enabledLocale: esXX/otros → false (las guías base se cargan)")
    else:
        _log(log, "  · enabledLocale: ya estaba en false")

    # 4) guards de locale en las guías
    guides = addon_path / guides_subdir
    n = _neutralize_locale_guards(guides)
    summary["guides_patched"] = n
    if n:
        _log(log, f"  ✔ Guides: {n} archivo(s) sin auto-descarte por idioma")
    else:
        _log(log, "  · Guides: sin guards que parchear")

    # 5) restaurar guías traducidas (si nos dicen dónde están)
    if guides_src:
        r = restore_translated_guides(Path(guides_src), addon_path, log=log)
        summary["guides_restored"] = r.get("copied", [])
        # los .lua restaurados traen el guard original: repatchearlos
        if r.get("copied"):
            n2 = _neutralize_locale_guards(guides)
            if n2:
                _log(log, f"  ✔ Guides restaurados: {n2} guard(s) neutralizado(s)")

    # 6) forzar que se vean todas las guías en el selector
    if wow:
        summary["visible"] = force_all_guides_visible(wow, log=log)

    summary["ok"] = True
    summary["message"] = (
        f"Listo: {len(hits) if wow else 0} AddOns.txt, "
        f"{len(commented)} línea(s) de TOC, "
        f"locale {'sí' if summary['enabled_locale'] else 'ya ok'}, "
        f"{n} guía(s)"
    )
    _log(log, "✅ Crack aplicado — entra al juego y usa /reload")
    return summary


def repair_from_any_path(path: Path, log: LogFn = None, guides_src: Path = None) -> dict:
    """Acepta la carpeta del addon, Guides/, forever/ o un .lua suelto."""
    addon = find_addon_root(path)
    if not addon:
        msg = f"No pude localizar RXPGuides desde: {path}"
        _log(log, "⚠ " + msg)
        return {"ok": False, "message": msg}
    return repair_addon(addon, log=log, guides_src=guides_src)


if __name__ == "__main__":
    import sys

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    result = repair_from_any_path(target, log=print)
    print(result)
