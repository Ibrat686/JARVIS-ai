"""
jarvis/telegram/user_client.py
Telethon-based personal Telegram account client.

Handles:
- Loading all dialogs (contacts) on startup
- Listening for incoming messages and calling voice callback
- Saving session so auth code is only needed once
"""

from __future__ import annotations

import asyncio
import threading
from typing import Callable

from jarvis.utils.logger import get_logger

log = get_logger(__name__)


def _dative_variants(name: str) -> list[str]:
    """
    Generate nominative + common dative forms for a Russian first name.
    Returns a list of lowercase string keys to use in the contacts dict.
    """
    n = name.lower().strip()
    variants = [n]

    # Simple Russian dative suffix heuristics
    suffixes_map = [
        ("ка", "ке"),   # Мишка → Мишке
        ("жа", "же"),   # Саша → Саше
        ("ша", "ше"),   # Паша → Паше
        ("ья", "ье"),   # Наталья → Наталье
        ("ия", "ии"),   # Мария → Марии
        ("а",  "е"),    # Мама → Маме, Лена → Лене
        ("я",  "е"),    # Катя → Кате, Аня → Ане
    ]

    for ending, dative in suffixes_map:
        if n.endswith(ending) and len(n) > len(ending):
            variants.append(n[: -len(ending)] + dative)
            break
    else:
        # Consonant-ending male names: add -у (Азиз → Азизу, Папа exception above)
        if n and n[-1] not in "аеёиоуыэюяь":
            variants.append(n + "у")

    return variants


class TelegramUserClient:
    """
    Wraps Telethon AsyncioClient in a daemon thread so the Qt main loop
    is never blocked.
    """

    def __init__(
        self,
        api_id: int,
        api_hash: str,
        phone: str,
        session_path: str,
    ) -> None:
        self._api_id = api_id
        self._api_hash = api_hash
        self._phone = phone
        self._session_path = session_path

        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None

        self._on_message: Callable[[str, str], None] | None = None
        self._on_contacts_ready: Callable[[dict], None] | None = None
        self._ask_code: Callable[[], str] | None = None
        self._ask_password: Callable[[], str] | None = None

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #

    def start(
        self,
        on_message_cb: Callable[[str, str], None],
        on_contacts_ready_cb: Callable[[dict], None],
        ask_code_cb: Callable[[], str],
        ask_password_cb: Callable[[], str] | None = None,
    ) -> None:
        """Start the Telethon client in a background daemon thread."""
        if not self._api_id or not self._api_hash or not self._phone:
            log.warning(
                "Telegram User API not configured "
                "(TELEGRAM_API_ID / TELEGRAM_API_HASH / TELEGRAM_PHONE missing). "
                "Skipping user client."
            )
            return

        self._on_message = on_message_cb
        self._on_contacts_ready = on_contacts_ready_cb
        self._ask_code = ask_code_cb
        self._ask_password = ask_password_cb

        self._thread = threading.Thread(
            target=self._run_loop,
            name="TelethonThread",
            daemon=True,
        )
        self._thread.start()
        log.info("Telethon user client thread started.")

    # ------------------------------------------------------------------ #
    #  Internal
    # ------------------------------------------------------------------ #

    def _run_loop(self) -> None:
        """Entry point for the daemon thread — runs asyncio event loop."""
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._async_main())
        except Exception as exc:
            log.error("Telethon loop crashed: %s", exc, exc_info=True)

    async def _async_main(self) -> None:
        from telethon import TelegramClient, events

        client = TelegramClient(
            self._session_path,
            self._api_id,
            self._api_hash,
        )

        # --- Auth ---
        await client.connect()
        if not await client.is_user_authorized():
            log.info("Telegram: first-time auth — requesting code for %s", self._phone)
            await client.send_code_request(self._phone)
            code = self._ask_code() if self._ask_code else ""
            if not code:
                log.error("Telegram: no code provided — aborting auth.")
                await client.disconnect()
                return
            try:
                await client.sign_in(self._phone, code)
            except Exception as exc:
                # Check if 2FA (cloud password) is required
                from telethon.errors import SessionPasswordNeededError
                if isinstance(exc, SessionPasswordNeededError):
                    log.info("Telegram: 2FA enabled — asking for cloud password.")
                    password = self._ask_password() if self._ask_password else ""
                    if not password:
                        log.error("Telegram: no 2FA password provided — aborting auth.")
                        await client.disconnect()
                        return
                    try:
                        await client.sign_in(password=password)
                    except Exception as exc2:
                        log.error("Telegram 2FA sign-in failed: %s", exc2)
                        await client.disconnect()
                        return
                else:
                    log.error("Telegram sign-in failed: %s", exc)
                    await client.disconnect()
                    return
        log.info("Telegram: signed in successfully.")

        # --- Load contacts ---
        contacts = await self._load_contacts(client)
        if self._on_contacts_ready:
            self._on_contacts_ready(contacts)

        # --- Listen for incoming messages ---
        @client.on(events.NewMessage(incoming=True))
        async def _handle_new_message(event: events.NewMessage.Event) -> None:
            try:
                sender = await event.get_sender()
                name = (
                    getattr(sender, "first_name", None)
                    or getattr(sender, "title", None)
                    or str(getattr(sender, "id", "?"))
                )
                last = getattr(sender, "last_name", None)
                if last:
                    name = f"{name} {last}"
                text = event.message.message or ""
                if text and self._on_message:
                    log.debug("New TG message from %s: %s", name, text[:60])
                    self._on_message(name, text)
            except Exception as exc:
                log.error("Error handling new TG message: %s", exc)

        log.info("Telegram: listening for incoming messages…")
        await client.run_until_disconnected()

    async def _load_contacts(self, client) -> dict[str, str]:
        """
        Iterate all dialogs and build a contacts dict.
        Returns: {name_lower_variant: display_name}
        """
        contacts: dict[str, str] = {}
        try:
            async for dialog in client.iter_dialogs():
                display = dialog.name or ""
                if not display:
                    continue
                # Use only first word for single-word names / first name
                first_word = display.split()[0]
                for variant in _dative_variants(first_word):
                    contacts[variant] = display
                # Also index full name lowercased
                contacts[display.lower()] = display
        except Exception as exc:
            log.error("Failed to load Telegram dialogs: %s", exc)
        return contacts
