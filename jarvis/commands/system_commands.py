"""
jarvis/commands/system_commands.py
Computer control commands: open apps, shutdown, volume, lock, etc.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
import webbrowser

from jarvis.core.command_router import CommandResult, CommandRouter
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

# ------------------------------------------------------------------ #
#  App definitions
# ------------------------------------------------------------------ #

# Static contacts — edit this dict to add your Telegram contacts manually.
# Key: lowercase word(s) you say, Value: exact name as it appears in Telegram.
_STATIC_CONTACTS: dict[str, str] = {
    # Камрон
    "камрон":               "Камрон",
    "камрону":              "Камрон",
    "kamron":               "Камрон",
    # Abduvaliy Jalilov
    "abduvaliy jalilov":    "Abduvaliy Jalilov",
    "abduvaliy":            "Abduvaliy Jalilov",
    "абдувалий":            "Abduvaliy Jalilov",
    # Сардор
    "сардор":               "Сардор",
    "сардору":              "Сардор",
    "sardor":               "Сардор",
    # Абдулазиз
    "абдулазиз":            "Абдулазиз",
    "абдулазизу":           "Абдулазиз",
    "abdulaziz":            "Абдулазиз",
    # Onajon (мама)
    "onajon":               "Onajon ❤️❤️",
    "онажон":               "Onajon ❤️❤️",
    "мама":                 "Onajon ❤️❤️",
    "маме":                 "Onajon ❤️❤️",
    "маму":                 "Onajon ❤️❤️",
    # Nodir aka
    "nodir aka":            "Nodir aka",
    "nodir":                "Nodir aka",
    "нодир":                "Nodir aka",
    "нодиру":               "Nodir aka",
    # Abduvaliy Aka
    "abduvaliy aka":        "Abduvaliy Aka",
    # СенСей
    "сенсей":               "СенСей",
    "сенсею":               "СенСей",
    "sensei":               "СенСей",
    # Abdu
    "abdu":                 "Abdu",
    "абду":                 "Abdu",
    # Rustam Abrasimov
    "rustam abrasimov":     "Rustam Abrasimov",
    "rustam":               "Rustam Abrasimov",
    "рустам":               "Rustam Abrasimov",
    "рустаму":              "Rustam Abrasimov",
    # Зубайр
    "зубайр":               "Зубайр",
    "зубайру":              "Зубайр",
    "zubayr":               "Зубайр",
    # Jiyanla (жиянла)
    "jiyanla":              "Jiyanla 💋",
    "жиянла":               "Jiyanla 💋",
    # Жиянла (отдельный контакт без эмодзи)
    "жиянла группа":        "Жиянла",
    # Jurat
    "jurat":                "Jurat Sota kozi",
    "журат":                "Jurat Sota kozi",
    "журату":               "Jurat Sota kozi",
    # Anvar
    "anvar":                "Anvar",
    "анвар":                "Anvar",
    "анвару":               "Anvar",
    # Jafar
    "jafar":                "Jafar",
    "жафар":                "Jafar",
    "жафару":               "Jafar",
    # Ismail
    "ismail":               "Ismail",
    "исмаил":               "Ismail",
    "исмаилу":              "Ismail",
    # Abrorgun
    "abrorgun":             "Abrorgun Tovu",
    "аброргун":             "Abrorgun Tovu",
    # isroilbek
    "isroilbek":            "isroilbek",
    "исроилбек":            "isroilbek",
    # Pulat
    "pulat":                "Pulat",
    "пулат":                "Pulat",
    "пулату":               "Pulat",
    # Abubakir
    "abubakir":             "Abubakir",
    "абубакир":             "Abubakir",
    "абубакиру":            "Abubakir",
    # Islom
    "islom":                "Islom Soti kozi",
    "ислом":                "Islom Soti kozi",
    "ислому":               "Islom Soti kozi",
    # Toxirbek
    "toxirbek":             "Toxirbek",
    "тохирбек":             "Toxirbek",
    "тохирбеку":            "Toxirbek",
    # Adajon
    "adajon":               "Adajon",
    "адажон":               "Adajon",
    # Masturbek
    "masturbek":            "Masturbek",
    "мастурбек":            "Masturbek",
    # Fakhriddin
    "fakhriddin":           "Fakhriddin",
    "фахриддин":            "Fakhriddin",
    "фахриддину":           "Fakhriddin",
    # Бувижоним (бабушка)
    "бувижоним":            "Бувижоним 💞",
    "бабушка":              "Бувижоним 💞",
    "бабушке":              "Бувижоним 💞",
    # Бехруз
    "бехруз":               "Бехруз",
    "бехрузу":              "Бехруз",
    "behruz":               "Бехруз",
    # Мухаммад амин
    "мухаммад":             "Мухаммад амин",
    "мухаммаду":            "Мухаммад амин",
    "muhammad":             "Мухаммад амин",
    # Группы
    "пацаны":               "Пацаны ❤️❤️",
    "рузиевлар":            "Рузиевлар",
    "фронтенд":             "Фронтенд-998",
    "interns yunusabad":    "Interns Yunusabad Only",
    "fight club":           "Fight Club 18:45",
    "intern mars":          "Intern Mars",
    "devs":                 "DEVS",
    "best osint":           "Best Osint",
    "ansor":                "Ansor-med",
    "flanders":             "Flanders - убежище",
    "лололошка":            "Лололошка фу НОВОСТИ",
    "my profy":             "MY PROFY",
    "bekzod mirzaaliyev":   "FT-1012 | Bekzod Mirzaaliyev",
    "бекзод":               "Бекзод аками туглган кунлари",
}

# Dynamic contacts — merged with static at runtime by Telethon user client.
TELEGRAM_CONTACTS: dict[str, str] = dict(_STATIC_CONTACTS)


def update_telegram_contacts(contacts: dict[str, str]) -> None:
    """Called from main.py when Telethon finishes loading dialogs.
    Merges dynamic contacts with the static ones (static take priority)."""
    TELEGRAM_CONTACTS.update(contacts)          # add dynamic
    TELEGRAM_CONTACTS.update(_STATIC_CONTACTS)  # static always win
    log.info("Telegram contacts updated: %d entries total", len(TELEGRAM_CONTACTS))

APP_MAP: dict[str, str] = {
    # English
    "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "google chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "telegram": r"C:\Users\%USERNAME%\AppData\Roaming\Telegram Desktop\Telegram.exe",
    "vscode": r"C:\Users\%USERNAME%\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "vs code": r"C:\Users\%USERNAME%\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "notepad": "notepad.exe",
    "explorer": "explorer.exe",
    "calculator": "calc.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "paint": "mspaint.exe",
    "task manager": "taskmgr.exe",
    "spotify": r"C:\Users\%USERNAME%\AppData\Roaming\Spotify\Spotify.exe",
    "discord": r"C:\Users\%USERNAME%\AppData\Local\Discord\Discord.exe",
    # Russian aliases
    "хром": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "гугл хром": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "браузер": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "ютуб": "https://www.youtube.com",
    "youtube": "https://www.youtube.com",
    "гугл": "https://www.google.com",
    "google": "https://www.google.com",
    "телеграм": r"C:\Users\%USERNAME%\AppData\Roaming\Telegram Desktop\Telegram.exe",
    "телеграмм": r"C:\Users\%USERNAME%\AppData\Roaming\Telegram Desktop\Telegram.exe",
    "блокнот": "notepad.exe",
    "проводник": "explorer.exe",
    "калькулятор": "calc.exe",
    "командная строка": "cmd.exe",
    "диспетчер задач": "taskmgr.exe",
    "спотифай": r"C:\Users\%USERNAME%\AppData\Roaming\Spotify\Spotify.exe",
    "дискорд": r"C:\Users\%USERNAME%\AppData\Local\Discord\Discord.exe",
}


def _find_telegram_contact(name_lower: str) -> str | None:
    """
    Return display name for a contact, or None.
    Tries: exact match → first-word match → fuzzy first-word prefix.
    """
    if not TELEGRAM_CONTACTS:
        return None
    # Exact key
    contact = TELEGRAM_CONTACTS.get(name_lower)
    if contact:
        return contact
    # First word of the spoken name against contact keys
    first = name_lower.split()[0]
    contact = TELEGRAM_CONTACTS.get(first)
    if contact:
        return contact
    # Prefix match on keys (at least 3 chars)
    if len(first) >= 3:
        for key, val in TELEGRAM_CONTACTS.items():
            if key.startswith(first):
                return val
    return None


def _open_app(name: str) -> CommandResult:
    name_lower = name.lower()
    path = APP_MAP.get(name_lower, "")
    if not path:
        # Check if it's a known Telegram contact (dynamic from Telethon)
        contact = _find_telegram_contact(name_lower)
        if contact:
            return _telegram_message(contact)
        return CommandResult(
            reply=f"Не знаю как открыть '{name}'. Приложение или контакт не найдены.",
            success=False,
        )
    # Expand %USERNAME% and other env vars in the path
    path = os.path.expandvars(path)
    try:
        if path.startswith("http://") or path.startswith("https://"):
            webbrowser.open(path)
        else:
            subprocess.Popen(subprocess.list2cmdline([path]), shell=True)
        return CommandResult(reply=f"Открываю {name}.", action="open_app")
    except Exception as exc:
        log.error("Failed to open %s: %s", name, exc)
        return CommandResult(reply=f"Не удалось открыть {name}: {exc}", success=False)


def _telegram_message(contact: str, message: str = "") -> CommandResult:
    """Open Telegram Desktop, navigate to contact, optionally send a message."""
    tg_path = os.path.expandvars(
        r"C:\Users\%USERNAME%\AppData\Roaming\Telegram Desktop\Telegram.exe"
    )
    if os.path.exists(tg_path):
        subprocess.Popen([tg_path])
    else:
        subprocess.Popen("start telegram:", shell=True)

    time.sleep(3.0)  # Wait for window to appear

    try:
        import pyautogui
        import pyperclip

        pyautogui.FAILSAFE = False

        # Ctrl+K — open contact/chat search in Telegram Desktop
        pyautogui.hotkey("ctrl", "k")
        time.sleep(0.6)

        # Paste contact name (handles Unicode / Cyrillic names)
        pyperclip.copy(contact)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(1.5)

        # Select first result and open the chat
        pyautogui.press("enter")
        time.sleep(0.8)

        if message:
            # Paste message text and send
            pyperclip.copy(message)
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.3)
            pyautogui.press("enter")
            return CommandResult(
                reply=f"Сообщение отправлено {contact} в Telegram.",
                speak=f"Готово. Отправил сообщение {contact}.",
                action="telegram_message",
            )
        else:
            return CommandResult(
                reply=f"Открыт чат с {contact} в Telegram.",
                speak=f"Открываю чат с {contact}.",
                action="telegram_open_chat",
            )
    except ImportError:
        return CommandResult(
            reply="Telegram открыт. Установите pyautogui для авто-навигации.",
            success=True,
        )
    except Exception as exc:
        log.error("Telegram automation error: %s", exc)
        return CommandResult(reply=f"Ошибка Telegram: {exc}", success=False)


def _volume_change(direction: str) -> CommandResult:
    """Adjust system volume via pycaw (Windows only)."""
    if sys.platform != "win32":
        return CommandResult(reply="Управление громкостью поддерживается только на Windows.", success=False)
    try:
        from pycaw.pycaw import AudioUtilities

        device = AudioUtilities.GetSpeakers()
        volume = device.EndpointVolume
        current = volume.GetMasterVolumeLevelScalar()
        step = 0.1
        new_vol = max(0.0, min(1.0, current + step if direction == "up" else current - step))
        volume.SetMasterVolumeLevelScalar(new_vol, None)
        pct = int(new_vol * 100)
        return CommandResult(
            reply=f"Громкость: {pct}%.",
            speak=f"Громкость {pct} процентов.",
            action=f"volume_{direction}",
        )
    except ImportError:
        # Fallback: PowerShell media keys
        script = (
            "(New-Object -com Shell.Application).SendKeys([char]175)"
            if direction == "up"
            else "(New-Object -com Shell.Application).SendKeys([char]174)"
        )
        subprocess.Popen(["powershell", "-Command", script])
        word = "увеличена" if direction == "up" else "уменьшена"
        return CommandResult(reply=f"Громкость {word}.", action=f"volume_{direction}")
    except Exception as exc:
        log.error("Volume error: %s", exc)
        return CommandResult(reply=f"Ошибка громкости: {exc}", success=False)


# ------------------------------------------------------------------ #
#  Registration
# ------------------------------------------------------------------ #

def register(router: CommandRouter) -> None:

    # ---- Telegram: EN ----
    # "message polatbek hello" → contact=polatbek, msg=hello
    @router.register(
        r"(?:open telegram and )?(?:message|text|write to|send (?:a )?(?:telegram )?message to)"
        r"\s+([\w]+)(?:\s+(.+))?$"
    )
    def _h_tg_en(m: re.Match) -> CommandResult:
        spoken = m.group(1).strip()
        contact = _find_telegram_contact(spoken.lower()) or spoken
        return _telegram_message(contact, (m.group(2) or "").strip())

    @router.register(
        r"open\s+(?:contact\s+|chat\s+)?([\w\s]+?)\s+(?:in|on)\s+telegram"
        r"(?:\s+(?:and\s+)?(?:say|write|send)\s+(.+))?$"
    )
    def _h_tg_en2(m: re.Match) -> CommandResult:
        spoken = m.group(1).strip()
        contact = _find_telegram_contact(spoken.lower()) or spoken
        return _telegram_message(contact, (m.group(2) or "").strip())

    # ---- Telegram: RU ----
    # Pattern: "напиши <one_word_name> <message>"
    # First word = contact name, everything after = message text
    @router.register(
        r"(?:открой телеграм и )?(?:напиши|написать|отправь(?: сообщение)?)\s+([\w]+)(?:\s+(.+))?$"
    )
    def _h_tg_ru(m: re.Match) -> CommandResult:
        spoken = m.group(1).strip()
        contact = _find_telegram_contact(spoken.lower()) or spoken
        return _telegram_message(contact, (m.group(2) or "").strip())

    @router.register(
        r"открой\s+(?:контакт\s+|чат\s+)?([\w\s]+?)\s+(?:в|в телеграме|в телеграмме)"
        r"(?:\s+(.+))?$"
    )
    def _h_tg_ru2(m: re.Match) -> CommandResult:
        spoken = m.group(1).strip()
        contact = _find_telegram_contact(spoken.lower()) or spoken
        return _telegram_message(contact, (m.group(2) or "").strip())

    # ---- Open app: RU then EN ----
    @router.register(r"открой\s+(.+)")
    def _h_open_ru(m: re.Match) -> CommandResult:
        return _open_app(m.group(1).strip())

    @router.register(r"open\s+(.+)")
    def _h_open(m: re.Match) -> CommandResult:
        return _open_app(m.group(1).strip())

    # ---- Shutdown ----
    @router.register(r"(shutdown|shut down|power off)\s*(computer|pc|system)?")
    def _h_shutdown(m: re.Match) -> CommandResult:
        subprocess.Popen(["shutdown", "/s", "/t", "5"])
        return CommandResult(reply="Выключаю компьютер через 5 секунд.", action="shutdown")

    @router.register(r"(выключи|выключить)\s*(компьютер|пк|систему)?")
    def _h_shutdown_ru(m: re.Match) -> CommandResult:
        subprocess.Popen(["shutdown", "/s", "/t", "5"])
        return CommandResult(reply="Выключаю компьютер через 5 секунд.", action="shutdown")

    # ---- Restart ----
    @router.register(r"(restart|reboot)\s*(computer|pc|system)?")
    def _h_restart(m: re.Match) -> CommandResult:
        subprocess.Popen(["shutdown", "/r", "/t", "5"])
        return CommandResult(reply="Перезагружаю компьютер через 5 секунд.", action="restart")

    @router.register(r"(перезагрузи|перезагрузить)\s*(компьютер|пк|систему)?")
    def _h_restart_ru(m: re.Match) -> CommandResult:
        subprocess.Popen(["shutdown", "/r", "/t", "5"])
        return CommandResult(reply="Перезагружаю компьютер через 5 секунд.", action="restart")

    # ---- Lock ----
    @router.register(r"(lock|lock computer|lock screen|lock pc)")
    def _h_lock(m: re.Match) -> CommandResult:
        subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"])
        return CommandResult(reply="Экран заблокирован.", action="lock")

    @router.register(r"(заблокируй|заблокируй экран|заблокируй компьютер|заблокировать)")
    def _h_lock_ru(m: re.Match) -> CommandResult:
        subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"])
        return CommandResult(reply="Экран заблокирован.", action="lock")

    # ---- Volume up ----
    @router.register(r"(volume up|increase volume|louder|turn up(?: the)? volume)")
    def _h_vol_up(m: re.Match) -> CommandResult:
        return _volume_change("up")

    @router.register(r"(громче|увеличь громкость|громкость вверх|прибавь звук)")
    def _h_vol_up_ru(m: re.Match) -> CommandResult:
        return _volume_change("up")

    # ---- Volume down ----
    @router.register(r"(volume down|decrease volume|quieter|turn down(?: the)? volume)")
    def _h_vol_down(m: re.Match) -> CommandResult:
        return _volume_change("down")

    @router.register(r"(тише|уменьши громкость|громкость вниз|убавь звук)")
    def _h_vol_down_ru(m: re.Match) -> CommandResult:
        return _volume_change("down")

    # ---- Mute ----
    @router.register(r"(mute|unmute)")
    def _h_mute(m: re.Match) -> CommandResult:
        if sys.platform == "win32":
            subprocess.Popen(["powershell", "-Command",
                "(New-Object -com Shell.Application).SendKeys([char]173)"])
        return CommandResult(reply="Звук переключён.", action="mute")

    @router.register(r"(без звука|отключи звук|выключи звук|включи звук)")
    def _h_mute_ru(m: re.Match) -> CommandResult:
        if sys.platform == "win32":
            subprocess.Popen(["powershell", "-Command",
                "(New-Object -com Shell.Application).SendKeys([char]173)"])
        return CommandResult(reply="Звук переключён.", action="mute")

    # ---- System status ----
    @router.register(r"(system status|cpu usage|memory usage|ram usage)")
    def _h_status(m: re.Match) -> CommandResult:
        return _system_status()

    @router.register(r"(статус системы|загрузка процессора|использование памяти|состояние системы)")
    def _h_status_ru(m: re.Match) -> CommandResult:
        return _system_status()

    log.info("System commands registered.")


def _system_status() -> CommandResult:
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=1)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        reply = (
            f"Процессор: {cpu}%\n"
            f"ОЗУ: {ram.percent}% ({ram.used // 1024**2} МБ / {ram.total // 1024**2} МБ)\n"
            f"Диск: {disk.percent}%"
        )
        speak = f"Процессор загружен на {cpu} процентов. Памяти использовано {ram.percent} процентов."
        return CommandResult(reply=reply, speak=speak, action="system_status")
    except ImportError:
        return CommandResult(reply="psutil не установлен.", success=False)
