#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""no_console.py — evita que se abra una ventana de consola negra.

En Windows, una app sin consola (como el exe empaquetado con --windowed)
destella una ventana negra cada vez que un subproceso se lanza sin ocultarse.
El culpable típico es cloudscraper (que hace `subprocess.run(['node','--version'],
shell=True)` al importarse) pero puede pasar con cualquier librería.

Solución: envolver subprocess.Popen para que TODOS los subprocesos se lancen
ocultos (CREATE_NO_WINDOW + STARTUPINFO SW_HIDE). run/call/check_output/
check_call pasan por Popen, así que una sola cobertura basta.
"""
import sys

_PATCHED = False


def apply() -> None:
    global _PATCHED
    if _PATCHED or sys.platform != "win32":
        return
    _PATCHED = True

    import subprocess

    CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    orig_popen = subprocess.Popen

    def _hidden_startupinfo(kwargs):
        si = kwargs.get("startupinfo")
        if si is not None:
            return
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 1)
            si.wShowWindow = 0  # SW_HIDE
            kwargs["startupinfo"] = si
        except Exception:
            pass

    def _patched_popen(*args, **kwargs):
        flags = kwargs.get("creationflags") or 0
        kwargs["creationflags"] = flags | CREATE_NO_WINDOW
        _hidden_startupinfo(kwargs)
        return orig_popen(*args, **kwargs)

    subprocess.Popen = _patched_popen


# Se aplica al importar el módulo (app.py lo importa lo primero).
apply()
