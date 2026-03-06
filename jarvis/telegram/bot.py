"""
jarvis/telegram/bot.py
Telegram bot — полная панель управления ноутбуком.
"""

from __future__ import annotations

import subprocess
import threading

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import Conflict, NetworkError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from jarvis.config import settings
from jarvis.services.ai_service import ask
from jarvis.services.system_service import get_system_status
from jarvis.utils.logger import get_logger

log = get_logger(__name__)


# ------------------------------------------------------------------ #
#  Auth
# ------------------------------------------------------------------ #

def _ok(update: Update) -> bool:
    uid = update.effective_chat.id
    if settings.TELEGRAM_ALLOWED_USERS and uid not in settings.TELEGRAM_ALLOWED_USERS:
        log.warning("Unauthorised Telegram access from chat_id=%d", uid)
        return False
    return True


async def _deny(update: Update) -> None:
    cid = update.effective_chat.id
    msg = update.message or (update.callback_query and update.callback_query.message)
    if msg:
        await msg.reply_text(
            f"⛔ Нет доступа. Ваш Chat ID: <code>{cid}</code>",
            parse_mode="HTML",
        )


# ------------------------------------------------------------------ #
#  Keyboards
# ------------------------------------------------------------------ #

def kb_main() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🟢 Ноутбук ВКЛЮЧЁН — нажми для статуса", callback_data="pc_online")],
        [InlineKeyboardButton("📊 Статус системы",        callback_data="status")],
        [
            InlineKeyboardButton("⚡ Питание",            callback_data="menu_power"),
            InlineKeyboardButton("🖥 Экран",              callback_data="menu_screen"),
        ],
        [
            InlineKeyboardButton("🔊 Звук",               callback_data="menu_sound"),
            InlineKeyboardButton("🎵 Медиа",              callback_data="menu_media"),
        ],
        [
            InlineKeyboardButton("📁 Файлы",              callback_data="menu_files"),
            InlineKeyboardButton("🌐 Браузер",            callback_data="menu_browser"),
        ],
        [
            InlineKeyboardButton("🛠 Система",            callback_data="menu_system"),
            InlineKeyboardButton("🤖 Команда JARVIS",     callback_data="menu_jarvis"),
        ],
    ])


def kb_power() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔴 Выключить",          callback_data="shutdown"),
            InlineKeyboardButton("🔄 Перезагрузить",      callback_data="restart"),
        ],
        [
            InlineKeyboardButton("😴 Режим сна",          callback_data="sleep"),
            InlineKeyboardButton("🌙 Гибернация",         callback_data="hibernate"),
        ],
        [
            InlineKeyboardButton("🔒 Заблокировать",      callback_data="lock"),
            InlineKeyboardButton("❌ Отмена выключения",  callback_data="cancel_shutdown"),
        ],
        [InlineKeyboardButton("◀️ Назад",                 callback_data="home")],
    ])


def kb_screen() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📸 Скриншот",           callback_data="screenshot"),
            InlineKeyboardButton("📷 Вебкамера",          callback_data="webcam"),
        ],
        [
            InlineKeyboardButton("🌑 Выключить экран",    callback_data="display_off"),
            InlineKeyboardButton("💡 Включить экран",     callback_data="display_on"),
        ],
        [
            InlineKeyboardButton("🔆 Ярче",               callback_data="bright_up"),
            InlineKeyboardButton("🔅 Темнее",             callback_data="bright_down"),
        ],
        [InlineKeyboardButton("◀️ Назад",                 callback_data="home")],
    ])


def kb_sound() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔊 +10%",               callback_data="vol_up"),
            InlineKeyboardButton("🔉 -10%",               callback_data="vol_down"),
            InlineKeyboardButton("🔕 Мут",                callback_data="mute"),
        ],
        [
            InlineKeyboardButton("🔈 0%",                 callback_data="vol_0"),
            InlineKeyboardButton("🔉 25%",                callback_data="vol_25"),
            InlineKeyboardButton("🔊 50%",                callback_data="vol_50"),
        ],
        [
            InlineKeyboardButton("🔊 75%",                callback_data="vol_75"),
            InlineKeyboardButton("🔊 100%",               callback_data="vol_100"),
        ],
        [InlineKeyboardButton("◀️ Назад",                 callback_data="home")],
    ])


def kb_media() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⏮",                     callback_data="media_prev"),
            InlineKeyboardButton("⏯ Play/Pause",          callback_data="media_play"),
            InlineKeyboardButton("⏭",                     callback_data="media_next"),
        ],
        [
            InlineKeyboardButton("⏹ Стоп",               callback_data="media_stop"),
        ],
        [InlineKeyboardButton("◀️ Назад",                 callback_data="home")],
    ])


def kb_files() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🖥 Рабочий стол",       callback_data="open_desktop"),
            InlineKeyboardButton("📥 Загрузки",           callback_data="open_downloads"),
        ],
        [
            InlineKeyboardButton("📄 Документы",          callback_data="open_documents"),
            InlineKeyboardButton("🖼 Изображения",        callback_data="open_pictures"),
        ],
        [
            InlineKeyboardButton("🗂 Проводник",          callback_data="open_explorer"),
            InlineKeyboardButton("📋 Буфер обмена",       callback_data="clipboard_get"),
        ],
        [InlineKeyboardButton("◀️ Назад",                 callback_data="home")],
    ])


def kb_browser() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🌐 Chrome",             callback_data="open_chrome"),
            InlineKeyboardButton("▶️ YouTube",            callback_data="open_youtube"),
        ],
        [
            InlineKeyboardButton("🔍 Google",             callback_data="open_google"),
            InlineKeyboardButton("💬 Telegram Web",       callback_data="open_tgweb"),
        ],
        [
            InlineKeyboardButton("📧 Gmail",              callback_data="open_gmail"),
            InlineKeyboardButton("🎵 Spotify",            callback_data="open_spotify"),
        ],
        [InlineKeyboardButton("◀️ Назад",                 callback_data="home")],
    ])


def kb_system() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🌡 Температура",        callback_data="temperature"),
            InlineKeyboardButton("📶 Сеть",               callback_data="network_info"),
        ],
        [
            InlineKeyboardButton("🕐 Время / дата",       callback_data="datetime_info"),
            InlineKeyboardButton("🔋 Батарея подробно",   callback_data="battery_detail"),
        ],
        [
            InlineKeyboardButton("📋 Процессы",           callback_data="top_processes"),
            InlineKeyboardButton("💾 Диски",              callback_data="disk_detail"),
        ],
        [
            InlineKeyboardButton("🗑 Корзину очистить",   callback_data="empty_recycle"),
            InlineKeyboardButton("🧹 Очистить кэш",       callback_data="clear_temp"),
        ],
        [
            InlineKeyboardButton("🔔 Уведомление",        callback_data="send_notification"),
        ],
        [InlineKeyboardButton("◀️ Назад",                 callback_data="home")],
    ])


def kb_jarvis() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🎙 Начать слушать",     callback_data="jarvis_listen"),
            InlineKeyboardButton("🔇 Остановить",         callback_data="jarvis_stop"),
        ],
        [
            InlineKeyboardButton("📊 Статус JARVIS",      callback_data="jarvis_status"),
        ],
        [InlineKeyboardButton("◀️ Назад",                 callback_data="home")],
    ])


# ------------------------------------------------------------------ #
#  Command handlers
# ------------------------------------------------------------------ #

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _ok(update): await _deny(update); return
    try:
        st = get_system_status()
        bat = st.get("battery_percent")
        bat_str = f" 🔋{bat}%" if bat is not None else ""
        info = f"CPU {st['cpu_percent']}% · RAM {st['ram_percent']}%{bat_str}"
    except Exception:
        info = "онлайн"
    await update.message.reply_text(
        f"🤖 <b>JARVIS — Панель управления</b>\n\n"
        f"✅ Ноутбук работает · {info}\n\n"
        f"Выберите категорию:",
        parse_mode="HTML", reply_markup=kb_main(),
    )


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _ok(update): await _deny(update); return
    await update.message.reply_text("🎮 Панель управления:", reply_markup=kb_main())


async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _ok(update): await _deny(update); return
    current_id = update.message.message_id
    chat_id = update.effective_chat.id
    deleted = 0
    # Delete last 200 messages (current and backwards)
    for msg_id in range(current_id, max(0, current_id - 200), -1):
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=msg_id)
            deleted += 1
        except Exception:
            pass
    # Send fresh confirmation (will appear as only message)
    await context.bot.send_message(
        chat_id=chat_id,
        text="🧹 Чат очищен.",
        reply_markup=kb_main(),
    )


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _ok(update): await _deny(update); return
    text = _status_text()
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb_main())


async def cmd_shutdown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _ok(update): await _deny(update); return
    subprocess.Popen(["shutdown", "/s", "/t", "10"])
    await update.message.reply_text("🔴 Выключение через 10 секунд…")


async def cmd_restart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _ok(update): await _deny(update); return
    subprocess.Popen(["shutdown", "/r", "/t", "10"])
    await update.message.reply_text("🔄 Перезагрузка через 10 секунд…")


async def cmd_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _ok(update): await _deny(update); return
    path = _take_screenshot()
    if path:
        with open(path, "rb") as f:
            await update.message.reply_photo(f, caption="🖥 Скриншот")
    else:
        await update.message.reply_text("Не удалось сделать скриншот.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _ok(update): await _deny(update); return
    text = update.message.text.strip()
    try:
        reply = ask(text)
        await update.message.reply_text(reply[:4096])
    except Exception as exc:
        await update.message.reply_text(f"Ошибка: {exc}")


# ------------------------------------------------------------------ #
#  Button dispatcher
# ------------------------------------------------------------------ #

async def handle_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not _ok(update):
        await query.answer("⛔ Нет доступа"); return
    await query.answer()
    d = query.data

    # --- Navigation ---
    if d == "home":
        await query.edit_message_text("🎮 Панель управления:", reply_markup=kb_main())

    elif d == "menu_power":
        await query.edit_message_text("⚡ *Питание*", parse_mode="Markdown",
                                      reply_markup=kb_power())
    elif d == "menu_screen":
        await query.edit_message_text("🖥 *Экран*", parse_mode="Markdown",
                                      reply_markup=kb_screen())
    elif d == "menu_sound":
        await query.edit_message_text("🔊 *Звук*", parse_mode="Markdown",
                                      reply_markup=kb_sound())
    elif d == "menu_media":
        await query.edit_message_text("🎵 *Медиа*", parse_mode="Markdown",
                                      reply_markup=kb_media())
    elif d == "menu_files":
        await query.edit_message_text("📁 *Файлы*", parse_mode="Markdown",
                                      reply_markup=kb_files())
    elif d == "menu_browser":
        await query.edit_message_text("🌐 *Браузер*", parse_mode="Markdown",
                                      reply_markup=kb_browser())
    elif d == "menu_system":
        await query.edit_message_text("🛠 *Система*", parse_mode="Markdown",
                                      reply_markup=kb_system())
    elif d == "menu_jarvis":
        await query.edit_message_text("🤖 *JARVIS*", parse_mode="Markdown",
                                      reply_markup=kb_jarvis())

    # --- PC online indicator ---
    elif d == "pc_online":
        try:
            st = get_system_status()
            bat = st.get("battery_percent")
            bat_str = f"\n🔋 Батарея: `{bat}%`" if bat is not None else ""
            await query.answer(
                f"✅ Ноутбук включён!\n"
                f"CPU: {st['cpu_percent']}% · RAM: {st['ram_percent']}%",
                show_alert=True,
            )
        except Exception:
            await query.answer("✅ Ноутбук включён и отвечает!", show_alert=True)

    # --- Status ---
    elif d == "status":
        await query.edit_message_text(_status_text(), parse_mode="Markdown",
                                      reply_markup=kb_main())

    # --- Power ---
    elif d == "shutdown":
        subprocess.Popen(["shutdown", "/s", "/t", "10"])
        await query.edit_message_text("🔴 Выключение через 10 секунд…\n/menu — открыть панель",
                                      reply_markup=None)
    elif d == "restart":
        subprocess.Popen(["shutdown", "/r", "/t", "10"])
        await query.edit_message_text("🔄 Перезагрузка через 10 секунд…\n/menu — открыть панель",
                                      reply_markup=None)
    elif d == "sleep":
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0", "1", "0"])
        await query.edit_message_text("😴 Режим сна…\n/menu — открыть панель")
    elif d == "hibernate":
        subprocess.Popen(["shutdown", "/h"])
        await query.edit_message_text("🌙 Гибернация…\n/menu — открыть панель")
    elif d == "lock":
        subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"])
        await query.answer("🔒 Заблокировано", show_alert=False)
    elif d == "cancel_shutdown":
        subprocess.Popen(["shutdown", "/a"])
        await query.answer("❌ Выключение отменено", show_alert=True)

    # --- Screen ---
    elif d == "screenshot":
        path = _take_screenshot()
        if path:
            with open(path, "rb") as f:
                await query.message.reply_photo(f, caption="🖥 Скриншот рабочего стола")
        else:
            await query.answer("Ошибка скриншота", show_alert=True)
    elif d == "webcam":
        path = _take_webcam()
        if path:
            with open(path, "rb") as f:
                await query.message.reply_photo(f, caption="📷 Вебкамера")
        else:
            await query.answer("Вебкамера недоступна", show_alert=True)
    elif d == "display_off":
        subprocess.Popen(["powershell", "-Command",
            "(Add-Type -MemberDefinition '[DllImport(\"user32.dll\")]public static extern int SendMessage(int hWnd,int hMsg,int wParam,int lParam);' "
            "-Name 'Win32SendMessage' -Namespace Win32Functions -PassThru)::SendMessage(-1, 0x0112, 0xF170, 2)"])
        await query.answer("🌑 Экран выключен", show_alert=False)
    elif d == "display_on":
        import ctypes
        try:
            ctypes.windll.user32.mouse_event(0x0001, 0, 0, 0, 0)
        except Exception:
            pass
        await query.answer("💡 Экран включён", show_alert=False)
    elif d == "bright_up":
        subprocess.Popen(["powershell", "-Command",
            "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,[Math]::Min(100, (Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness + 10))"],
            creationflags=0x08000000)
        await query.answer("🔆 Яркость увеличена", show_alert=False)
    elif d == "bright_down":
        subprocess.Popen(["powershell", "-Command",
            "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,[Math]::Max(0, (Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness - 10))"],
            creationflags=0x08000000)
        await query.answer("🔅 Яркость уменьшена", show_alert=False)

    # --- Sound ---
    elif d == "vol_up":
        _volume_change("up"); await query.answer("🔊 Громче", show_alert=False)
    elif d == "vol_down":
        _volume_change("down"); await query.answer("🔉 Тише", show_alert=False)
    elif d == "mute":
        _media_key(0xAD); await query.answer("🔕 Мут переключён", show_alert=False)
    elif d.startswith("vol_"):
        pct = int(d.split("_")[1])
        _set_volume(pct / 100.0)
        await query.answer(f"🔊 Громкость {pct}%", show_alert=False)

    # --- Media ---
    elif d == "media_play":
        _media_key(0xB3); await query.answer("⏯ Play/Pause", show_alert=False)
    elif d == "media_next":
        _media_key(0xB0); await query.answer("⏭ Следующий трек", show_alert=False)
    elif d == "media_prev":
        _media_key(0xB1); await query.answer("⏮ Предыдущий трек", show_alert=False)
    elif d == "media_stop":
        _media_key(0xB2); await query.answer("⏹ Стоп", show_alert=False)

    # --- Files ---
    elif d == "open_desktop":
        import os
        subprocess.Popen(["explorer.exe", os.path.expanduser("~/Desktop")])
        await query.answer("🖥 Рабочий стол открыт", show_alert=False)
    elif d == "open_downloads":
        import os
        subprocess.Popen(["explorer.exe", os.path.expanduser("~/Downloads")])
        await query.answer("📥 Загрузки открыты", show_alert=False)
    elif d == "open_documents":
        import os
        subprocess.Popen(["explorer.exe", os.path.expanduser("~/Documents")])
        await query.answer("📄 Документы открыты", show_alert=False)
    elif d == "open_pictures":
        import os
        subprocess.Popen(["explorer.exe", os.path.expanduser("~/Pictures")])
        await query.answer("🖼 Изображения открыты", show_alert=False)
    elif d == "open_explorer":
        subprocess.Popen(["explorer.exe"])
        await query.answer("🗂 Проводник открыт", show_alert=False)
    elif d == "clipboard_get":
        text = _get_clipboard()
        if text:
            await query.message.reply_text(f"📋 Буфер обмена:\n```\n{text[:500]}\n```",
                                           parse_mode="Markdown")
        else:
            await query.answer("Буфер пуст", show_alert=True)

    # --- Browser ---
    elif d == "open_chrome":
        subprocess.Popen(["start", "chrome"], shell=True)
        await query.answer("🌐 Chrome открыт", show_alert=False)
    elif d == "open_youtube":
        subprocess.Popen(["start", "https://youtube.com"], shell=True)
        await query.answer("▶️ YouTube", show_alert=False)
    elif d == "open_google":
        subprocess.Popen(["start", "https://google.com"], shell=True)
        await query.answer("🔍 Google", show_alert=False)
    elif d == "open_tgweb":
        subprocess.Popen(["start", "https://web.telegram.org"], shell=True)
        await query.answer("💬 Telegram Web", show_alert=False)
    elif d == "open_gmail":
        subprocess.Popen(["start", "https://mail.google.com"], shell=True)
        await query.answer("📧 Gmail", show_alert=False)
    elif d == "open_spotify":
        import os
        sp = os.path.expandvars(r"%APPDATA%\Spotify\Spotify.exe")
        subprocess.Popen([sp] if os.path.exists(sp) else ["start", "spotify:"], shell=not os.path.exists(sp))
        await query.answer("🎵 Spotify", show_alert=False)

    # --- System info ---
    elif d == "temperature":
        text = _get_temperature()
        await query.message.reply_text(text, parse_mode="Markdown", reply_markup=kb_system())
    elif d == "network_info":
        text = _get_network()
        await query.message.reply_text(text, parse_mode="Markdown", reply_markup=kb_system())
    elif d == "datetime_info":
        import datetime
        now = datetime.datetime.now()
        await query.message.reply_text(
            f"🕐 *Время и дата*\n\n"
            f"Время: `{now.strftime('%H:%M:%S')}`\n"
            f"Дата: `{now.strftime('%d.%m.%Y')}`\n"
            f"День: `{['Пн','Вт','Ср','Чт','Пт','Сб','Вс'][now.weekday()]}`",
            parse_mode="Markdown",
        )
    elif d == "battery_detail":
        text = _get_battery_detail()
        await query.message.reply_text(text, parse_mode="Markdown")
    elif d == "top_processes":
        text = _get_top_processes()
        await query.message.reply_text(text, parse_mode="Markdown")
    elif d == "disk_detail":
        text = _get_disk_detail()
        await query.message.reply_text(text, parse_mode="Markdown")
    elif d == "empty_recycle":
        subprocess.Popen(["powershell", "-Command",
            "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"],
            creationflags=0x08000000)
        await query.answer("🗑 Корзина очищена", show_alert=True)
    elif d == "clear_temp":
        import tempfile, shutil, os
        tmp = tempfile.gettempdir()
        freed = 0
        for item in os.listdir(tmp):
            try:
                p = os.path.join(tmp, item)
                s = os.path.getsize(p) if os.path.isfile(p) else 0
                if os.path.isfile(p):
                    os.remove(p)
                    freed += s
                elif os.path.isdir(p):
                    shutil.rmtree(p, ignore_errors=True)
            except Exception:
                pass
        await query.answer(f"🧹 Очищено: {freed // 1024 // 1024} МБ", show_alert=True)
    elif d == "send_notification":
        subprocess.Popen(["powershell", "-Command",
            "Add-Type -AssemblyName System.Windows.Forms; "
            "[System.Windows.Forms.MessageBox]::Show('Уведомление с телефона!', 'JARVIS')"],
            creationflags=0x08000000)
        await query.answer("🔔 Уведомление отправлено", show_alert=False)

    # --- JARVIS ---
    elif d == "jarvis_listen":
        try:
            from jarvis.core.assistant import Assistant
            await query.answer("🎙 Слушаю…", show_alert=False)
        except Exception:
            await query.answer("Не удалось запустить", show_alert=True)
    elif d == "jarvis_stop":
        await query.answer("🔇 Остановлено", show_alert=False)
    elif d == "jarvis_status":
        await query.edit_message_text(_status_text(), parse_mode="Markdown",
                                      reply_markup=kb_jarvis())


# ------------------------------------------------------------------ #
#  Helper functions
# ------------------------------------------------------------------ #

def _status_text() -> str:
    try:
        st = get_system_status()
        bat = st.get("battery_percent")
        bat_str = f"🔋 Батарея: `{bat}%`\n" if bat is not None else ""
        return (
            "📊 *Статус системы*\n\n"
            f"🖥 CPU: `{st['cpu_percent']}%`\n"
            f"🧠 ОЗУ: `{st['ram_percent']}%` ({st['ram_used_mb']} / {st['ram_total_mb']} МБ)\n"
            f"💾 Диск: `{st['disk_percent']}%`\n"
            f"{bat_str}"
        )
    except Exception as e:
        return f"Ошибка: {e}"


def _volume_change(direction: str) -> None:
    try:
        from pycaw.pycaw import AudioUtilities
        vol = AudioUtilities.GetSpeakers().EndpointVolume
        cur = vol.GetMasterVolumeLevelScalar()
        vol.SetMasterVolumeLevelScalar(
            max(0.0, min(1.0, cur + (0.1 if direction == "up" else -0.1))), None)
    except Exception:
        key = 175 if direction == "up" else 174
        _media_key(key)


def _set_volume(level: float) -> None:
    try:
        from pycaw.pycaw import AudioUtilities
        AudioUtilities.GetSpeakers().EndpointVolume.SetMasterVolumeLevelScalar(level, None)
    except Exception:
        pass


def _media_key(vk: int) -> None:
    import ctypes
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)


def _take_screenshot() -> str | None:
    try:
        import tempfile, os
        from PIL import ImageGrab
        img = ImageGrab.grab()
        path = os.path.join(tempfile.gettempdir(), "jarvis_sc.png")
        img.save(path)
        return path
    except Exception as exc:
        log.error("Screenshot: %s", exc)
        return None


def _take_webcam() -> str | None:
    try:
        import tempfile, os
        import cv2
        cap = cv2.VideoCapture(0)
        ret, frame = cap.read()
        cap.release()
        if not ret:
            return None
        path = os.path.join(tempfile.gettempdir(), "jarvis_cam.jpg")
        cv2.imwrite(path, frame)
        return path
    except Exception as exc:
        log.error("Webcam: %s", exc)
        return None


def _get_clipboard() -> str:
    try:
        import subprocess
        result = subprocess.run(
            ["powershell", "-Command", "Get-Clipboard"],
            capture_output=True, text=True, creationflags=0x08000000
        )
        return result.stdout.strip()[:500]
    except Exception:
        return ""


def _get_temperature() -> str:
    try:
        import psutil
        temps = psutil.sensors_temperatures()
        if not temps:
            return "🌡 Данные температуры недоступны на этом устройстве."
        lines = ["🌡 *Температура*\n"]
        for name, entries in temps.items():
            for e in entries:
                lines.append(f"`{name}` {e.label or ''}: `{e.current:.0f}°C`")
        return "\n".join(lines)
    except Exception:
        return "🌡 Температура недоступна."


def _get_network() -> str:
    try:
        import socket
        import psutil
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        lines = [f"📶 *Сеть*\n\n🖥 Хост: `{hostname}`\n🌐 IP: `{local_ip}`\n"]
        stats = psutil.net_if_stats()
        addrs = psutil.net_if_addrs()
        for iface, stat in stats.items():
            if stat.isup and iface in addrs:
                for addr in addrs[iface]:
                    if addr.family == 2:  # IPv4
                        lines.append(f"📡 `{iface}`: `{addr.address}`")
        return "\n".join(lines)
    except Exception as e:
        return f"Ошибка сети: {e}"


def _get_battery_detail() -> str:
    try:
        import psutil
        b = psutil.sensors_battery()
        if not b:
            return "🔋 Батарея не обнаружена."
        status = "🔌 Зарядка" if b.power_plugged else "🔋 Батарея"
        secs = int(b.secsleft) if b.secsleft > 0 else 0
        time_str = f"{secs//3600}ч {(secs%3600)//60}м" if secs else "—"
        return (
            f"🔋 *Батарея*\n\n"
            f"Заряд: `{b.percent:.0f}%`\n"
            f"Статус: {status}\n"
            f"Осталось: `{time_str}`"
        )
    except Exception as e:
        return f"Ошибка: {e}"


def _get_top_processes() -> str:
    try:
        import psutil
        procs = sorted(psutil.process_iter(['name', 'cpu_percent', 'memory_percent']),
                       key=lambda p: p.info['cpu_percent'] or 0, reverse=True)[:10]
        lines = ["📋 *Топ процессов по CPU*\n"]
        for p in procs:
            cpu = p.info['cpu_percent'] or 0
            mem = p.info['memory_percent'] or 0
            lines.append(f"`{p.info['name'][:20]:<20}` CPU:`{cpu:.1f}%` RAM:`{mem:.1f}%`")
        return "\n".join(lines)
    except Exception as e:
        return f"Ошибка: {e}"


def _get_disk_detail() -> str:
    try:
        import psutil
        lines = ["💾 *Диски*\n"]
        for part in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(part.mountpoint)
                total_gb = usage.total / 1024**3
                used_gb = usage.used / 1024**3
                lines.append(
                    f"`{part.device}` {used_gb:.1f} / {total_gb:.1f} ГБ "
                    f"(`{usage.percent}%`)"
                )
            except Exception:
                pass
        return "\n".join(lines)
    except Exception as e:
        return f"Ошибка: {e}"


# ------------------------------------------------------------------ #
#  Bot runner
# ------------------------------------------------------------------ #

def start_bot() -> None:
    def _run():
        token = settings.TELEGRAM_BOT_TOKEN
        if not token or "your_telegram" in token.lower() or len(token) < 20:
            log.info("Telegram bot disabled.")
            return

        async def _err(update, context) -> None:
            exc = context.error
            if isinstance(exc, (Conflict, NetworkError)):
                log.debug("Telegram net error: %s", exc)
            else:
                log.warning("Telegram error: %s", exc)

        try:
            app = Application.builder().token(token).build()
            app.add_handler(CommandHandler("start",      cmd_start))
            app.add_handler(CommandHandler("menu",       cmd_menu))
            app.add_handler(CommandHandler("clear",      cmd_clear))
            app.add_handler(CommandHandler("status",     cmd_status))
            app.add_handler(CommandHandler("shutdown",   cmd_shutdown))
            app.add_handler(CommandHandler("restart",    cmd_restart))
            app.add_handler(CommandHandler("screenshot", cmd_screenshot))
            app.add_handler(CallbackQueryHandler(handle_button))
            app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
            app.add_error_handler(_err)
            log.info("Telegram bot polling started.")
            app.run_polling(drop_pending_updates=True)
        except Exception as exc:
            log.warning("Telegram bot failed: %s", exc)

    threading.Thread(target=_run, daemon=True).start()
