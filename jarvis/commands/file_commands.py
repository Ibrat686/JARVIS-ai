"""
jarvis/commands/file_commands.py
File system commands: create, delete, open folder, search, rename.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from jarvis.core.command_router import CommandResult, CommandRouter
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

DEFAULT_SEARCH_ROOT = Path.home()


def register(router: CommandRouter) -> None:

    # --- Create file: EN + RU ---
    @router.register(r"create (?:file|a file)(?: called| named)?\s+(.+)")
    def _h_create_file(m: re.Match) -> CommandResult:
        return _create_file(m.group(1).strip())

    @router.register(r"создай (?:файл)(?: с именем| с названием| называемый)?\s+(.+)")
    def _h_create_file_ru(m: re.Match) -> CommandResult:
        return _create_file(m.group(1).strip())

    # --- Create folder: RU ---
    @router.register(r"создай (?:папку|директорию)(?: с именем| с названием)?\s+(.+)")
    def _h_create_folder_ru(m: re.Match) -> CommandResult:
        name = m.group(1).strip()
        path = Path.home() / "Desktop" / name
        try:
            path.mkdir(parents=True, exist_ok=True)
            return CommandResult(reply=f"Папка создана: {path}", action="create_folder")
        except Exception as exc:
            return CommandResult(reply=f"Не удалось создать папку: {exc}", success=False)

    # --- Delete file: EN + RU ---
    @router.register(r"delete (?:file|the file)(?: called| named)?\s+(.+)")
    def _h_delete_file(m: re.Match) -> CommandResult:
        return _delete_file(m.group(1).strip())

    @router.register(r"удали (?:файл|папку)(?: с именем| с названием)?\s+(.+)")
    def _h_delete_file_ru(m: re.Match) -> CommandResult:
        return _delete_file(m.group(1).strip())

    # --- Open folder: EN + RU ---
    @router.register(r"open (?:folder|directory)(?: called| named)?\s+(.+)")
    def _h_open_folder(m: re.Match) -> CommandResult:
        return _open_folder(m.group(1).strip())

    @router.register(r"открой (?:папку|директорию)(?: с именем| с названием)?\s+(.+)")
    def _h_open_folder_ru(m: re.Match) -> CommandResult:
        return _open_folder(m.group(1).strip())

    # --- Search file: EN + RU ---
    @router.register(r"(?:search|find) (?:file|a file)(?: called| named)?\s+(.+)")
    def _h_search_file(m: re.Match) -> CommandResult:
        return _search_file(m.group(1).strip())

    @router.register(r"(?:найди|поищи) (?:файл)(?: с именем| с названием)?\s+(.+)")
    def _h_search_file_ru(m: re.Match) -> CommandResult:
        return _search_file(m.group(1).strip())

    # --- Rename file: EN + RU ---
    @router.register(r"rename (?:file )?([\w\.\-]+)\s+to\s+([\w\.\-]+)")
    def _h_rename(m: re.Match) -> CommandResult:
        return _rename_file(m.group(1).strip(), m.group(2).strip())

    @router.register(r"переименуй (?:файл )?([\w\.\-]+)\s+(?:в|на)\s+([\w\.\-]+)")
    def _h_rename_ru(m: re.Match) -> CommandResult:
        return _rename_file(m.group(1).strip(), m.group(2).strip())

    log.info("File commands registered.")


def _create_file(name: str) -> CommandResult:
    path = Path.home() / "Desktop" / name
    try:
        path.touch(exist_ok=True)
        return CommandResult(reply=f"Файл создан: {path}", action="create_file")
    except Exception as exc:
        return CommandResult(reply=f"Не удалось создать файл: {exc}", success=False)


def _delete_file(name: str) -> CommandResult:
    path = Path.home() / "Desktop" / name
    try:
        if path.exists():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            return CommandResult(reply=f"Удалено: {name}", action="delete_file")
        return CommandResult(reply=f"Файл не найден: {name}", success=False)
    except Exception as exc:
        return CommandResult(reply=f"Не удалось удалить: {exc}", success=False)


def _open_folder(name: str) -> CommandResult:
    candidates = [
        Path(name),
        Path.home() / name,
        Path.home() / "Desktop" / name,
        Path.home() / "Documents" / name,
    ]
    for path in candidates:
        if path.is_dir():
            subprocess.Popen(["explorer", str(path)])
            return CommandResult(reply=f"Открываю папку: {path}", action="open_folder")
    return CommandResult(reply=f"Папка не найдена: {name}", success=False)


def _search_file(name: str) -> CommandResult:
    matches: list[Path] = []
    try:
        for root, _, files in os.walk(DEFAULT_SEARCH_ROOT):
            for f in files:
                if name.lower() in f.lower():
                    matches.append(Path(root) / f)
                    if len(matches) >= 10:
                        break
            if len(matches) >= 10:
                break
    except PermissionError:
        pass
    if not matches:
        return CommandResult(reply=f"Файлы не найдены: '{name}'.", success=False)
    reply = "Найдено:\n" + "\n".join(str(p) for p in matches)
    return CommandResult(reply=reply, speak=f"Найдено {len(matches)} файлов.", action="search_file")


def _rename_file(src_name: str, dst_name: str) -> CommandResult:
    src = Path.home() / "Desktop" / src_name
    dst = src.parent / dst_name
    try:
        src.rename(dst)
        return CommandResult(reply=f"Переименовано: '{src_name}' → '{dst_name}'.", action="rename_file")
    except FileNotFoundError:
        return CommandResult(reply=f"Файл не найден: {src_name}", success=False)
    except Exception as exc:
        return CommandResult(reply=f"Переименование не удалось: {exc}", success=False)
