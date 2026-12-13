"""
app.py - RXP Translator V6
Interfaz con PyQt5 + QWebEngineView (Chromium embebido).
No se congela, renderiza HTML exacto, soporta frameless.
"""

import sys
import os
import json
import threading
from pathlib import Path

from PyQt5.QtCore import QObject, pyqtSlot, pyqtSignal, QUrl, Qt
from PyQt5.QtWidgets import QApplication, QMainWindow, QFileDialog
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEnginePage, QWebEngineProfile
from PyQt5.QtWebChannel import QWebChannel

# ── Paths ──
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
    RESOURCE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = BASE_DIR

WORK_DIR = Path(os.environ.get('RXP_WORKDIR', Path(sys.executable).parent if getattr(sys, 'frozen', False) else BASE_DIR))
sys.path.insert(0, str(BASE_DIR))

from locales_config import SUPPORTED_LOCALES, get_output_suffix, get_locale_config

# ── Messages (same as before) ──
MSG = {
    "esES": {"ready": "✅ RXP Translator V6 — Listo", "no_guides": "⚠ Selecciona una guía", "translating": "═══ Traduciendo a {}", "completed": "═══ Completado ═══", "no_pairs": "⚠ No hay archivos traducidos para validar. Traduce primero.", "validating": "═══ Validando ═══", "ok": "✅ OK", "fail": "❌ ERROR", "busy": "⚠ Operación en progreso...", "starting": "▶ Iniciando...", "done": "✅ Traducción completada", "error": "❌ ERROR:", "line": "Línea", "google": "Google", "cache": "Caché", "npcnames": "NPCnames", "official": "Oficial", "pending": "Pendientes"},
    "en": {"ready": "✅ RXP Translator V6 — Ready", "no_guides": "⚠ Select a guide", "translating": "═══ Translating to {}", "completed": "═══ Completed ═══", "no_pairs": "⚠ No translated files to validate. Translate first.", "validating": "═══ Validating ═══", "ok": "✅ OK", "fail": "❌ ERROR", "busy": "⚠ Operation in progress...", "starting": "▶ Starting...", "done": "✅ Translation completed", "error": "❌ ERROR:", "line": "Line", "google": "Google", "cache": "Cache", "npcnames": "NPCnames", "official": "Official", "pending": "Pending"},
    "ptBR": {"ready": "✅ Pronto", "no_guides": "⚠ Selecione um guia", "translating": "═══ Traduzindo para {}", "completed": "═══ Concluído ═══", "no_pairs": "⚠ Nenhum arquivo traduzido.", "validating": "═══ Validando ═══", "ok": "✅ OK", "fail": "❌ ERRO", "busy": "⚠ Em andamento...", "starting": "▶ Iniciando...", "done": "✅ Tradução concluída", "error": "❌ ERRO:", "line": "Linha", "google": "Google", "cache": "Cache", "npcnames": "NPCnames", "official": "Oficial", "pending": "Pendentes"},
    "deDE": {"ready": "✅ Bereit", "no_guides": "⚠ Guide wählen", "translating": "═══ Übersetze nach {}", "completed": "═══ Abgeschlossen ═══", "no_pairs": "⚠ Keine übersetzten Dateien.", "validating": "═══ Validiere ═══", "ok": "✅ OK", "fail": "❌ FEHLER", "busy": "⚠ Läuft...", "starting": "▶ Startet...", "done": "✅ Übersetzung abgeschlossen", "error": "❌ FEHLER:", "line": "Zeile", "google": "Google", "cache": "Cache", "npcnames": "NPCnames", "official": "Offiziell", "pending": "Ausstehend"},
    "frFR": {"ready": "✅ Prêt", "no_guides": "⚠ Sélectionnez un guide", "translating": "═══ Traduction vers {}", "completed": "═══ Terminé ═══", "no_pairs": "⚠ Aucun fichier traduit.", "validating": "═══ Validation ═══", "ok": "✅ OK", "fail": "❌ ERREUR", "busy": "⚠ En cours...", "starting": "▶ Démarrage...", "done": "✅ Traduction terminée", "error": "❌ ERREUR:", "line": "Ligne", "google": "Google", "cache": "Cache", "npcnames": "NPCnames", "official": "Officiel", "pending": "En attente"},
    "ruRU": {"ready": "✅ Готов", "no_guides": "⚠ Выберите гайд", "translating": "═══ Перевод на {}", "completed": "═══ Завершено ═══", "no_pairs": "⚠ Нет переведённых файлов.", "validating": "═══ Проверка ═══", "ok": "✅ OK", "fail": "❌ ОШИБКА", "busy": "⚠ Выполняется...", "starting": "▶ Начинаем...", "done": "✅ Перевод завершён", "error": "❌ ОШИБКА:", "line": "Строка", "google": "Google", "cache": "Кэш", "npcnames": "NPCnames", "official": "Официальный", "pending": "Ожидающие"},
    "koKR": {"ready": "✅ 준비됨", "no_guides": "⚠ 가이드를 선택하세요", "translating": "═══ 번역 중: {}", "completed": "═══ 완료 ═══", "no_pairs": "⚠ 번역된 파일 없음.", "validating": "═══ 검증 ═══", "ok": "✅ OK", "fail": "❌ 오류", "busy": "⚠ 진행 중...", "starting": "▶ 시작...", "done": "✅ 번역 완료", "error": "❌ 오류:", "line": "줄", "google": "Google", "cache": "캐시", "npcnames": "NPCnames", "official": "공식", "pending": "대기"},
    "zhTW": {"ready": "✅ 就緒", "no_guides": "⚠ 請選擇指南", "translating": "═══ 翻譯至 {}", "completed": "═══ 完成 ═══", "no_pairs": "⚠ 無已翻譯檔案.", "validating": "═══ 驗證 ═══", "ok": "✅ OK", "fail": "❌ 錯誤", "busy": "⚠ 進行中...", "starting": "▶ 開始...", "done": "✅ 翻譯完成", "error": "❌ 錯誤:", "line": "行", "google": "Google", "cache": "快取", "npcnames": "NPCnames", "official": "官方", "pending": "待處理"},
    "zhCN": {"ready": "✅ 就绪", "no_guides": "⚠ 请选择指南", "translating": "═══ 翻译至 {}", "completed": "═══ 完成 ═══", "no_pairs": "⚠ 无已翻译文件.", "validating": "═══ 验证 ═══", "ok": "✅ OK", "fail": "❌ 错误", "busy": "⚠ 进行中...", "starting": "▶ 开始...", "done": "✅ 翻译完成", "error": "❌ 错误:", "line": "行", "google": "Google", "cache": "缓存", "npcnames": "NPCnames", "official": "官方", "pending": "待处理"},
}

UI_TO_LOCALE = {"es": "esES", "en": "en", "pt": "ptBR", "de": "deDE", "fr": "frFR", "ru": "ruRU", "ko": "koKR", "zh-tw": "zhTW", "zh-cn": "zhCN"}


class Bridge(QObject):
    """Python ↔ JavaScript bridge via QWebChannel."""

    # Signal to send messages to JS
    js_log = pyqtSignal(str)
    js_progress = pyqtSignal(int, str)
    js_loading = pyqtSignal(str)  # 'start', 'stop', 'pulse'

    def __init__(self):
        super().__init__()
        self.window = None
        self.selected_files = []
        self.output_dir = str(WORK_DIR / "output")
        self.translating = False
        self.stop_requested = False
        self.ui_lang = "esES"
        self.addon_dir = ""
        self.guides_dir = ""
        self.base_input_dir = None
        self._config_file = WORK_DIR / "config.json"
        self._load_config()

    def set_window(self, win):
        self.window = win

    def _msg(self, key):
        return MSG.get(self.ui_lang, MSG["esES"]).get(key, key)

    def _log(self, text):
        safe = text.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
        self.js_log.emit(safe)

    def _update_progress(self, pct, text=""):
        safe = text.replace("'", "\\'")
        self.js_progress.emit(pct, safe)

    @pyqtSlot(str)
    def set_language(self, lang_code):
        self.ui_lang = UI_TO_LOCALE.get(lang_code, "esES")

    def _load_config(self):
        """Load saved folder paths and guide selection from config.json."""
        try:
            if self._config_file.exists():
                with open(self._config_file, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                if cfg.get("output_dir"):
                    self.output_dir = cfg["output_dir"]
                if isinstance(cfg.get("selected_files"), list):
                    self.selected_files = [str(p) for p in cfg["selected_files"] if p]
                if cfg.get("base_input_dir"):
                    self.base_input_dir = cfg["base_input_dir"]
                if cfg.get("addon_dir"):
                    self.addon_dir = cfg["addon_dir"]
                    if cfg.get("guides_dir"):
                        self.guides_dir = cfg["guides_dir"]
        except Exception:
            pass

    def _save_config(self):
        """Save folder paths and guide selection to config.json."""
        try:
            cfg = {
                "output_dir": self.output_dir,
                "selected_files": list(self.selected_files),
                "base_input_dir": self.base_input_dir,
                "addon_dir": getattr(self, "addon_dir", ""),                "guides_dir": getattr(self, "guides_dir", ""),
            }
            with open(self._config_file, 'w', encoding='utf-8') as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @pyqtSlot()
    def stop_translation(self):
        """Request translation stop."""
        self.stop_requested = True
        self._log("⏹ Deteniendo...")

    @pyqtSlot(result=str)
    def select_guide_files(self):
        self.base_input_dir = None
        files, _ = QFileDialog.getOpenFileNames(
            self.window, "Seleccionar guía", "", "Guías Lua (*.lua);;Todos (*.*)"
        )
        if files:
            self.selected_files = files
            # Rutas relativas al padre común: evita que archivos homónimos
            # de subcarpetas distintas (p. ej. forever/ y forever/dungeon/)
            # pisen la misma salida.
            try:
                parents = [str(Path(f).resolve().parent) for f in files]
                self.base_input_dir = os.path.commonpath(parents)
            except Exception:
                self.base_input_dir = None
            names = [Path(f).name for f in files]
            self._log(f"📁 {len(files)} guía(s) seleccionada(s)")
            self._save_config()
            return json.dumps({"files": files, "names": names})
        return json.dumps({"files": [], "names": []})


    @pyqtSlot(result=str)
    def select_guide_folder(self):
        folder = QFileDialog.getExistingDirectory(self.window, "Seleccionar carpeta de guías")
        if folder:
            self.base_input_dir = folder
            self.selected_files = []
            names = []
            base_dir = Path(folder)
            for file_path in base_dir.rglob("*.lua"):
                self.selected_files.append(str(file_path))
                names.append(file_path.name)
            
            self._log(f"📁 {len(self.selected_files)} guía(s) encontradas en carpeta")
            self._save_config()
            return json.dumps({"files": self.selected_files, "names": [base_dir.name + "/* (" + str(len(names)) + " archivos)"]})
        return json.dumps({"files": [], "names": []})

    @pyqtSlot(result=str)
    def select_output_dir(self):
        folder = QFileDialog.getExistingDirectory(self.window, "Seleccionar carpeta de salida")
        if folder:
            self.output_dir = folder
            self._save_config()
            return json.dumps({"dir": folder})
        return json.dumps({"dir": self.output_dir})
    
    @pyqtSlot(result=str)
    def select_addon_folder(self):
        """Select RXPGuides addon folder for interface translation."""
        folder = QFileDialog.getExistingDirectory(self.window, "Seleccionar carpeta del addon RXPGuides")
        if folder:
            self.addon_dir = folder
            self._save_config()
            return json.dumps({"dir": folder})
        return json.dumps({"dir": getattr(self, 'addon_dir', '')})

    @pyqtSlot(result=str)
    def select_guides_folder(self):
        """Selecciona la carpeta con las guías traducidas (para Crackear)."""
        folder = QFileDialog.getExistingDirectory(self.window, "Seleccionar carpeta de guías traducidas")
        if folder:
            self.guides_dir = folder
            self._save_config()
            return json.dumps({"dir": folder})
        return json.dumps({"dir": getattr(self, "guides_dir", "")})

    @pyqtSlot()
    def open_output_folder(self):
        os.startfile(self.output_dir)

    @pyqtSlot(result=str)
    def fix_addon_guides(self):
        """Repara la instalación del addon para que las guías traducidas aparezcan."""
        if self.translating:
            self._log(self._msg("busy"))
            return '{"status":"busy"}'
        target = getattr(self, "addon_dir", "") or getattr(self, "base_input_dir", "")
        if not target and self.selected_files:
            target = str(Path(self.selected_files[0]).parent)
        if not target:
            self._log("⚠ Selecciona la carpeta del addon RXPGuides (o guías) primero")
            return '{"status":"error"}'
        self.translating = True
        self.js_loading.emit("start")
        threading.Thread(target=self._fix_addon_worker, args=(target,), daemon=True).start()
        return '{"status":"started"}'

    def _fix_addon_worker(self, target):
        try:
            from fix_addon_guides import repair_from_any_path
            src = getattr(self, "guides_dir", "") or ""
            if not src:
                out = Path(self.output_dir)
                for cand in (out / "forever", out):
                    if cand.is_dir() and any(cand.glob("*.lua")):
                        src = str(cand)
                        break
            repair_from_any_path(Path(target), log=self._log,
                                guides_src=Path(src) if src else None)
        except Exception as e:
            self._log(f"❌ Error reparando el addon: {e}")
        finally:
            self.translating = False
            self.js_loading.emit("stop")

    def _auto_fix_after_translate(self):
        """Tras traducir, repara el addon si la ruta apunta a una instalación real."""
        try:
            from fix_addon_guides import find_addon_root, find_wow_root, repair_addon
        except Exception:
            return
        candidates = []
        if getattr(self, "addon_dir", ""):
            candidates.append(Path(self.addon_dir))
        if getattr(self, "base_input_dir", ""):
            candidates.append(Path(self.base_input_dir))
        for p in list(self.selected_files)[:3]:
            candidates.append(Path(p))
        addon = None
        for c in candidates:
            addon = find_addon_root(c)
            if addon:
                break
        if not addon:
            return
        # Solo si parece un cliente real (tiene WTF al lado de Interface)
        if not find_wow_root(addon):
            self._log("ℹ Ruta de guías fuera del cliente — omite la reparación automática del addon")
            return
        self._log("🔧 Auto-crack del addon (para que las guías aparezcan en juego)…")
        src = getattr(self, "guides_dir", "") or ""
        if not src:
            out = Path(self.output_dir)
            for cand in (out / "forever", out):
                if cand.is_dir() and any(cand.glob("*.lua")):
                    src = str(cand)
                    break
        repair_addon(addon, log=self._log, guides_src=Path(src) if src else None)

    @pyqtSlot()
    def close_app(self):
        QApplication.instance().quit()

    @pyqtSlot()
    def start_drag(self):
        """Called from JS when user clicks on the header."""
        if self.window:
            self.window._dragging = True
            cursor_pos = QApplication.desktop().cursor().pos()
            self.window._drag_start_x = cursor_pos.x()
            self.window._drag_start_y = cursor_pos.y()
            self.window._win_start_x = self.window.x()
            self.window._win_start_y = self.window.y()

    @pyqtSlot(int, int)
    def do_drag(self, x, y):
        """Called from JS on mousemove over header."""
        if self.window and self.window._dragging:
            dx = x - self.window._drag_start_x
            dy = y - self.window._drag_start_y
            self.window.move(self.window._win_start_x + dx, self.window._win_start_y + dy)

    @pyqtSlot()
    def stop_drag(self):
        """Called from JS on mouseup."""
        if self.window:
            self.window._dragging = False

    @pyqtSlot(str, str, str, result=str)
    def translate(self, wow_version, locale, categories_json):
        if self.translating:
            self._log(self._msg("busy"))
            return '{"status":"busy"}'
        if not self.selected_files:
            self._log(self._msg("no_guides"))
            return '{"status":"error"}'
        self.translating = True
        self.stop_requested = False
        self.js_loading.emit("start")
        threading.Thread(target=self._translate_worker, args=(wow_version, locale), daemon=True).start()
        return '{"status":"started"}'

    @pyqtSlot(result=str)
    def validate(self):
        if self.translating:
            self._log(self._msg("busy"))
            return '{"status":"busy"}'
        if not self.selected_files:
            self._log(self._msg("no_pairs"))
            return '{"status":"error"}'
        self.translating = True
        self.js_loading.emit("start")
        threading.Thread(target=self._validate_worker, daemon=True).start()
        return '{"status":"started"}'
    
    @pyqtSlot(str, result=str)
    def translate_addon_interface(self, locale):
        """Translate RXPGuides addon interface to the specified locale."""
        if self.translating:
            self._log(self._msg("busy"))
            return '{"status":"busy"}'
        
        addon_dir = getattr(self, 'addon_dir', '')
        if not addon_dir:
            self._log("⚠ Selecciona la carpeta del addon RXPGuides primero")
            return '{"status":"error"}'
        
                # Check if localization_strings.lua exists
        addon_path = Path(addon_dir)
        if not (addon_path / "locale").exists() and (addon_path / "RXPGuides" / "locale").exists():
            addon_path = addon_path / "RXPGuides"
            addon_dir = str(addon_path)
            
        strings_file = addon_path / "locale" / "localization_strings.lua" 
        if not strings_file.exists():
            self._log(f"⚠ No encontré localization_strings.lua en {addon_dir}")
            return '{"status":"error"}'
        
        self.translating = True
        self.js_loading.emit("start")
        threading.Thread(target=self._translate_addon_worker, args=(locale, addon_dir), daemon=True).start()
        return '{"status":"started"}'

    def _translate_worker(self, wow_version, locale):
        try:
            import translate_guides as tg
            from translate_guides import (LocalDatabase, DescriptionTranslator, GuideTranslator,
                                           ensure_dirs, save_json, deduplicate_unresolved, compare_files)

            tg.TARGET_LOCALE = locale
            tg.TARGET_WOW_VERSION = wow_version
            tg.OUTPUT_SUFFIX = get_output_suffix(locale)
            locale_name = get_locale_config(locale)["name"]

            self._log(self._msg("translating").format(f"{locale_name} ({locale}) - {wow_version}"))
            self._update_progress(0, self._msg("starting"))

            ensure_dirs()
            database = LocalDatabase(wow_version=wow_version, locale=locale)
            descriptions = DescriptionTranslator(locale=locale)
            translator = GuideTranslator(database, descriptions)

            # ── Checkpoint: memoriza guía + línea para reanudar tras un corte ──
            checkpoint = tg.TranslationCheckpoint()
            files_meta = []
            file_sources = {}
            for file_path in self.selected_files:
                source = Path(file_path)
                if not source.exists():
                    continue
                if getattr(self, 'base_input_dir', None) and str(source).startswith(self.base_input_dir):
                    rel = str(source.relative_to(self.base_input_dir))
                else:
                    rel = source.name
                text_lines = source.read_text(encoding="utf-8", errors="ignore").splitlines()
                if rel in file_sources:
                    self._log(f"⚠ Duplicado ignorado (mismo nombre de salida): {rel}")
                    continue
                files_meta.append({
                    "name": rel, "rel": rel,
                    "size": source.stat().st_size,
                    "total_lines": len(text_lines),
                })
                file_sources[rel] = (source, text_lines)

            job = checkpoint.start_job(
                locale=locale, wow_version=wow_version,
                output_dir=Path(self.output_dir), files=files_meta,
            )
            if job["reused"]:
                self._log(f"♻ Checkpoint: {job['done_count']}/{job['total']} guías ya completadas — se retoma donde quedó.")
                for name, line in job["resumed_from"].items():
                    self._log(f"   ↳ Reanudando «{name}» desde la línea {line}")
                for name in job["restarted"]:
                    self._log(f"   ⚠ «{name}»: no se pudo precisar el progreso — se reinicia esa guía")

            total_lines = sum(m["total_lines"] for m in files_meta)
            done_lines = 0
            lock = threading.Lock()
            for m in files_meta:
                if job["plan"].get(m["name"], 1) == 0:
                    done_lines += m["total_lines"]

            def process_file(rel):
                nonlocal done_lines
                if self.stop_requested:
                    return
                source, lines = file_sources[rel]
                start_line = max(int(job["plan"].get(rel, 1) or 1), 1)
                if start_line == 0:
                    return  # ya completada en el checkpoint

                destination = Path(self.output_dir) / rel
                handle, keep = tg.prepare_destination(destination, start_line)
                if start_line > 1 and keep == 0:
                    self._log(f"⚠ «{rel}»: no se precisó la línea guardada — se reinicia esa guía")
                buffer = []
                written = keep
                errors = 0

                for line_no in range(keep + 1, len(lines) + 1):
                    if self.stop_requested:
                        break
                    line = lines[line_no - 1]
                    try:
                        buffer.append(translator.translate_line(line, file=source.name, line_no=line_no))
                    except Exception:
                        buffer.append(line)
                        errors += 1
                    written += 1

                    if len(buffer) >= tg.CHECKPOINT_FLUSH_EVERY or line_no == len(lines):
                        handle.write("\n".join(buffer) + "\n")
                        handle.flush()
                        buffer.clear()
                        checkpoint.mark_progress(rel, written)

                    with lock:
                        done_lines += 1
                        if done_lines % 50 == 0 or done_lines == total_lines:
                            pct = int(done_lines / max(total_lines, 1) * 100)
                            stats = f"Procesando {len(self.selected_files)} guías | MT: {descriptions.stats.get('mt', 0)} | Caché: {descriptions.stats['cache']}"
                            self._update_progress(pct, stats)

                if buffer:
                    handle.write("\n".join(buffer) + "\n")
                    handle.flush()
                    checkpoint.mark_progress(rel, written, force=True)
                handle.close()
                if written >= len(lines):
                    checkpoint.mark_done(rel)

            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
                list(executor.map(process_file, [m["name"] for m in files_meta]))

            descriptions.save()
            unresolved = deduplicate_unresolved(database.unresolved)
            save_json(tg.CACHE_DIR / f"unresolved_{locale}.json", {
                "count": len(unresolved),
                "locale": locale,
                "items": unresolved
            })

            if self.stop_requested:
                self._log("⏸ Traducción detenida — el progreso queda guardado. Pulsa Traducir para continuar donde quedó.")
            else:
                checkpoint.finish()
                self._log(f"✅ ¡{len(self.selected_files)} guías traducidas al {locale}!")
                self._auto_fix_after_translate()
            self._update_progress(100, self._msg("done"))
            
        except Exception as e:
            self._log(f"❌ Error fatal: {str(e)}")
        finally:
            self.translating = False
            self.js_loading.emit("stop")


    def _validate_worker(self):
        try:
            from validate_output import compare_files
            output_dir = Path(self.output_dir)
            if not output_dir.exists():
                self._log(self._msg("no_pairs"))
                return
            pairs = []
            for fp in self.selected_files:
                orig = Path(fp)
                trans = output_dir / orig.name
                if trans.exists():
                    pairs.append((orig, trans))
            if not pairs:
                self._log(self._msg("no_pairs"))
                return
            self._log(self._msg("validating"))
            overall_ok = True
            for orig, trans in pairs:
                report = compare_files(orig, trans)
                ok = report["ok"]
                overall_ok = overall_ok and ok
                err_c = len(report["errors"])
                status = self._msg("ok") if ok else f"{self._msg('fail')} {err_c} errores"
                self._log(f"  {orig.name} → {status}")
                if not ok:
                    for err in report["errors"][:3]:
                        self._log(f"    {self._msg('line')} {err.get('line','?')}: {err['type']}")
            self._log(self._msg("ok") if overall_ok else self._msg("fail"))
        except Exception as e:
            self._log(f"{self._msg('error')} {str(e)}")
        finally:
            self.translating = False
            self.js_loading.emit("stop")
    
    def _translate_addon_worker(self, locale, addon_dir):
        """Worker thread for translating addon interface.
        Scans ALL .lua files for L("text") calls AND localization_strings.lua.
        Generates a complete locale file matching ChatGPT's approach."""
        try:
            import re
            from pathlib import Path
            
            addon_path = Path(addon_dir)
            
            # Detectar si el usuario seleccion la carpeta contenedora en lugar de RXPGuides
            if not (addon_path / "locale").exists() and (addon_path / "RXPGuides" / "locale").exists():
                addon_path = addon_path / "RXPGuides"
                self._log("Carpeta RXPGuides detectada automticamente.")
                
            locale_dir = addon_path / "locale"
            strings_file = locale_dir / "localization_strings.lua" 
            
            self._log(f"═══ Traduciendo interfaz del addon a {locale} ═══")
            
            # Step 1: Collect ALL translatable strings from the addon
            all_strings = {}  # key -> english text (deduplicated)
            
            # 1a. From localization_strings.lua: L["key"] = "value"
            if strings_file.exists():
                content = strings_file.read_text(encoding="utf-8-sig")
                pattern = r'L\["([^"]+)"\]\s*=\s*"((?:[^"\\]|\\.|"")*)"'
                for key, value in re.findall(pattern, content, re.DOTALL):
                    if len(value) >= 3 and key not in all_strings:
                        all_strings[key] = value
                self._log(f"  localization_strings.lua: {len(all_strings)} strings")
            
            # 1b. From ALL .lua files in addon root: L("text")
            lua_files = list(addon_path.glob("*.lua"))
            l_call_count = 0
            for lua_file in lua_files:
                try:
                    fc = lua_file.read_text(encoding="utf-8-sig", errors="ignore")
                    # Match L("text") - the most common pattern
                    for match in re.finditer(r'L\("([^"]+)"\)', fc):
                        text = match.group(1)
                        if len(text) >= 3 and text not in all_strings:
                            all_strings[text] = text
                            l_call_count += 1
                except Exception:
                    pass
            
            # Also scan UI/*.lua files
            for lua_file in (addon_path / "UI").glob("**/*.lua"):
                try:
                    fc = lua_file.read_text(encoding="utf-8-sig", errors="ignore")
                    for match in re.finditer(r'L\("([^"]+)"\)', fc):
                        text = match.group(1)
                        if len(text) >= 3 and text not in all_strings:
                            all_strings[text] = text
                            l_call_count += 1
                except Exception:
                    pass
            
            self._log(f"  Archivos .lua: +{l_call_count} strings adicionales")
            self._log(f"  TOTAL: {len(all_strings)} strings únicos")
            
            if not all_strings:
                self._log("⚠ No se encontraron strings para traducir")
                return
            
            # Step 2: Setup translator
            import translate_guides as tg
            # cache/ debe existir: DescriptionTranslator guarda ahí su JSON
            tg.ensure_dirs()
            translator = tg.DescriptionTranslator(locale)
            
            # Load permanent database
            ui_db = {}
            db_path = tg.DATABASE_DIR / "addon_ui.json"
            if db_path.exists():
                try:
                    import json
                    ui_db = json.loads(db_path.read_text(encoding="utf-8")).get("ui", {})
                except Exception:
                    pass
            
            translated_count = 0
            skipped_count = 0
            
            def get_ui_translation(eng_text):
                # 1. Try permanent DB (una entrada vacía NO debe bloquear el respaldo)
                if eng_text in ui_db:
                    val = str(ui_db[eng_text].get(locale) or "").strip()
                    if val:
                        return val
                # 2. Fallback to API (Google/MyMemory)
                return translator.translate(eng_text)
            
            # Step 3: Generate translated locale file
            output_file = locale_dir / f"{locale}.lua"
            lines = []
            lines.append("local addonName, addon = ...")
            lines.append("")
            lines.append(f"-- Traduccin automtica para {locale}")
            lines.append("-- Generado por RXP Translator V6")
            lines.append(f'local L = LibStub("AceLocale-3.0"):NewLocale(addonName, "{locale}", false)')
            lines.append("if not L then return end")
            lines.append("")
            
            # Binding names
            binding_names = [
                ("RXPItemFrameButton1", "Active Item 1"), ("RXPItemFrameButton2", "Active Item 2"),
                ("RXPItemFrameButton3", "Active Item 3"), ("RXPItemFrameButton4", "Active Item 4"),
                ("RXPTargetFrame_FriendlyButton1", "Friendly Active Target 1"),
                ("RXPTargetFrame_FriendlyButton2", "Friendly Active Target 2"),
                ("RXPTargetFrame_FriendlyButton3", "Friendly Active Target 3"),
                ("RXPTargetFrame_FriendlyButton4", "Friendly Active Target 4"),
                ("RXPTargetFrame_EnemyButton1", "Enemy Active Target 1"),
                ("RXPTargetFrame_EnemyButton2", "Enemy Active Target 2"),
                ("RXPTargetFrame_EnemyButton3", "Enemy Active Target 3"),
                ("RXPTargetFrame_EnemyButton4", "Enemy Active Target 4"),
            ]
            
            lines.append("-- Binding names")
            for btn, default_name in binding_names:
                tr = get_ui_translation(default_name)
                name = tr if tr else default_name
                safe_name = name.replace('"', '\"')
                lines.append(f'_G["BINDING_NAME_" .. "CLICK {btn}:LeftButton"] = "{safe_name}"')
            lines.append("")
            
            # L.delimiter and L.words
            words_default = {
                "Accept": "Accept", "Kill": "Kill", "Talk to": "Talk to",
                "Turn in": "Turn in", "Collect": "Collect", "Buy": "Buy",
                "Use": "Use", "Set": "Set"
            }
            
            lines.append("L.delimiter = ' '")
            words_str_list = []
            for eng, val in words_default.items():
                tr = get_ui_translation(val)
                translated_val = tr if tr else val
                words_str_list.append(f'["{eng}"] = "{translated_val}"')
            
            words_str = ", ".join(words_str_list)
            lines.append(f"L.words = {{ {words_str} }}")
            lines.append("")
            
            # Step 4: Translate all strings
            total = len(all_strings)
            self._log(f"Traduciendo {total} strings...")
            
            for i, (key, value) in enumerate(all_strings.items()):
                if len(value) >= 3:
                    tr = get_ui_translation(value)
                    if tr:
                        safe_key = key.replace('\\', '\\\\').replace('"', '\\"')
                        safe_val = tr.replace('\\', '\\\\').replace('"', '\\"')
                        lines.append(f'L["{safe_key}"] = "{safe_val}"')
                        translated_count += 1
                    else:
                        safe_key = key.replace('\\', '\\\\').replace('"', '\\"')
                        lines.append(f'L["{safe_key}"] = "{value}"')
                        skipped_count += 1
                else:
                    safe_key = key.replace('\\', '\\\\').replace('"', '\\"')
                    lines.append(f'L["{safe_key}"] = "{value}"')
                    skipped_count += 1
                
                if (i + 1) % 25 == 0:
                    pct = int((i + 1) / total * 90)
                    self._update_progress(pct, f"Traduciendo: {i+1}/{total}")
                    self._log(f"  {i+1}/{total}...")
                    translator.save()
            
            translator.save()
            
            # Alliance/Horde
            al = get_ui_translation("Alliance")
            ho = get_ui_translation("Horde")
            lines.append(f'L["Alliance"] = "{al if al else "Alliance"}"')
            lines.append(f'L["Horde"] = "{ho if ho else "Horde"}"')
            # Write the file
            output_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self._log(f"✅ {output_file.name} ({translated_count} traducidos, {skipped_count} sin traducir)")
            
            # Generar ambos archivos en espaol (esES y esMX) si se traduce cualquiera
            if locale in ("esES", "esMX"):
                other_locale = "esMX" if locale == "esES" else "esES"
                other_content = output_file.read_text(encoding="utf-8-sig").replace(f'"{locale}"', f'"{other_locale}"')
                other_file = locale_dir / f"{other_locale}.lua"
                other_file.write_text(other_content, encoding="utf-8")
                self._log(f"\u2705 {other_locale}.lua generado autmticamente como copia")
            
            # Update locales.xml
            locales_xml = locale_dir / "locales.xml"
            if locales_xml.exists():
                xml_content = locales_xml.read_text(encoding="utf-8-sig")
                if f'{locale}.lua' not in xml_content:
                    xml_content = xml_content.replace(
                        '    <Script file="NPCnames.lua"/>',
                        f'    <Script file="{locale}.lua"/>\n    <Script file="NPCnames.lua"/>'
                    )
                    locales_xml.write_text(xml_content, encoding="utf-8")
                    self._log(f"✅ locales.xml actualizado")
            
            # Update Locale.lua
            locale_lua = addon_path / "Locale.lua"
            if locale_lua.exists():
                locale_content = locale_lua.read_text(encoding="utf-8-sig")
                if f"'{locale}'" not in locale_content:
                    old = "or locale == 'ruRU' then"
                    new = f"or locale == 'ruRU' or locale == '{locale}' then"
                    if old in locale_content:
                        locale_content = locale_content.replace(old, new)
                        locale_lua.write_text(locale_content, encoding="utf-8")
                        self._log(f"✅ Locale.lua actualizado")
            
                        # Update TOC files
            toc_files = list(addon_path.glob("*.toc"))
            for toc_file in toc_files:
                toc_content = toc_file.read_text(encoding="utf-8-sig")
                modified = False
                
                # Check for Title
                title_match = re.search(r'^## Title:\s*(.*)', toc_content, re.MULTILINE)
                if title_match:
                    title_eng = title_match.group(1).strip()
                    title_loc = f"## Title-{locale}:"
                    if title_loc not in toc_content:
                        tr_title = translator.translate(title_eng)
                        if tr_title:
                            toc_content = re.sub(r'(^## Title:\s*.*?$)', f'\\1\n{title_loc} {tr_title}', toc_content, flags=re.MULTILINE)
                            modified = True
                            
                # Check for Notes
                notes_match = re.search(r'^## Notes:\s*(.*)', toc_content, re.MULTILINE)
                if notes_match:
                    notes_eng = notes_match.group(1).strip()
                    notes_loc = f"## Notes-{locale}:"
                    if notes_loc not in toc_content:
                        tr_notes = translator.translate(notes_eng)
                        if tr_notes:
                            toc_content = re.sub(r'(^## Notes:\s*.*?$)', f'\\1\n{notes_loc} {tr_notes}', toc_content, flags=re.MULTILINE)
                            modified = True
                            
                if modified:
                    toc_file.write_text(toc_content, encoding="utf-8")
                    self._log(f"?? {toc_file.name} actualizado con metadatos traducidos")
            
            self._update_progress(100, f"✅ Interfaz traducida a {locale}")
            self._log("═══ Traducción del addon completada ═══")
            
        except Exception as e:
            import traceback
            self._log(f"{self._msg('error')} {str(e)}")
            for line in traceback.format_exc().strip().split('\n')[-3:]:
                self._log(f"  {line.strip()}")
        finally:
            self.translating = False
            self.js_loading.emit("stop")


class MainWindow(QMainWindow):
    def __init__(self, bridge):
        super().__init__()
        self.bridge = bridge
        self.setWindowTitle("RXP Translator V6")

        # ── Frameless + transparent ──
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(580, 660)
        self.setMinimumSize(540, 600)
        self.setContentsMargins(0, 0, 0, 0)

        # Try icon
        try:
            from PyQt5.QtGui import QIcon
            ico = BASE_DIR / "icon.ico"
            if ico.exists():
                self.setWindowIcon(QIcon(str(ico)))
        except Exception:
            pass

        # ── WebEngine view ──
        self.view = QWebEngineView(self)
        self.setCentralWidget(self.view)

        # Remove layout margins
        if self.layout():
            self.layout().setContentsMargins(0, 0, 0, 0)
            self.layout().setSpacing(0)

        # Make page background transparent
        page = self.view.page()
        page.setBackgroundColor(Qt.transparent)

        # Close window when JS calls window.close()
        page.windowCloseRequested.connect(self.close)

        # Inject CSS to make body transparent on every load
        page.loadFinished.connect(self._inject_transparency)

        # ── WebChannel ──
        self.channel = QWebChannel()
        self.channel.registerObject("bridge", self.bridge)
        page.setWebChannel(self.channel)

        # Connect signals
        self.bridge.js_log.connect(self._on_log)
        self.bridge.js_progress.connect(self._on_progress)
        self.bridge.js_loading.connect(self._on_loading)

        # Load HTML
        html_path = self._find_html()
        if html_path:
            self.view.setUrl(QUrl.fromLocalFile(str(html_path)))
        else:
            self.view.setHtml("<h1>ERROR: No se encontró RXP_Guide_Translator_ES.html</h1>")

        # Drag state
        self._dragging = False
        self._drag_start_x = 0
        self._drag_start_y = 0
        self._win_start_x = 0
        self._win_start_y = 0

    def _inject_transparency(self, ok):
        """Inject CSS to make body transparent after page loads."""
        if ok:
            js = """
            document.documentElement.style.background = 'transparent';
            document.body.style.background = 'transparent';
            document.documentElement.style.margin = '0';
            document.body.style.margin = '0';
            """
            self.view.page().runJavaScript(js)
            if not getattr(self, "_session_restored", False):
                self._session_restored = True
                self._restore_session()

    def _restore_session(self):
        """Recupera la selección de guías y avisa si hay una traducción pendiente.

        Así, cerrar el programa (con o sin Detener) y volver a abrirlo permite
        continuar exactamente donde quedó con solo pulsar Traducir.
        """
        sel = getattr(self.bridge, "selected_files", []) or []
        if sel:
            base = getattr(self.bridge, "base_input_dir", None)
            if base:
                label = f"{Path(base).name}/* ({len(sel)} archivos)"
            else:
                names = [Path(f).name for f in sel[:3]]
                label = ", ".join(names) + ("…" if len(sel) > 3 else "")
            safe = label.replace("\\", "\\\\").replace("'", "\\'")
            self._run_js(f"document.getElementById('guidePath').textContent = '{safe}';")
            self.bridge._log(f"📁 Selección restaurada: {len(sel)} guía(s)")
        addon_dir = getattr(self.bridge, "addon_dir", "") or ""
        if addon_dir:
            safe = addon_dir.replace("\\", "\\\\").replace("'", "\\'")
            self._run_js(f"document.getElementById('addonPath').textContent = '{safe}';")
        try:
            import translate_guides as tg
            if (tg.CACHE_DIR / "translation_checkpoint.json").exists():
                self.bridge._log(
                    "♻ Hay una traducción pendiente guardada — pulsa Traducir para continuar donde quedó."
                )
        except Exception:
            pass

    def _find_html(self):
        candidates = [
            RESOURCE_DIR / "RXP_Guide_Translator_ES.html",
            BASE_DIR / "RXP_Guide_Translator_ES.html",
            WORK_DIR / "RXP_Guide_Translator_ES.html",
        ]
        for p in candidates:
            if p.exists():
                return p
        return None

    def _run_js(self, code):
        self.view.page().runJavaScript(code)

    def _on_log(self, text):
        self._run_js(f"addLog('{text}')")

    def _on_progress(self, pct, text):
        self._run_js(f"updateProgress({pct}, '{text}')")

    def _on_loading(self, action):
        if action == "start":
            self._run_js("startLoading()")
        elif action == "stop":
            self._run_js("stopLoading()")
        elif action == "pulse":
            self._run_js("pulseLoading()")

    # Allow dragging the frameless window
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if hasattr(self, '_drag_pos') and event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
            event.accept()


def main():
    # High DPI support
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)

    app = QApplication(sys.argv)
    app.setApplicationName("RXP Translator V6")

    # ── Set icon for taskbar + title bar + task manager ──
    from PyQt5.QtGui import QIcon
    icon_path = BASE_DIR / "icon.ico"
    if not icon_path.exists():
        # Fallback: look next to the .exe
        icon_path = Path(sys.executable).parent / "icon.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
        # Windows-specific: set AppUserModelID so taskbar shows the correct icon
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RXPTranslatorV6")
        except Exception:
            pass

    bridge = Bridge()
    window = MainWindow(bridge)
    bridge.set_window(window)
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
