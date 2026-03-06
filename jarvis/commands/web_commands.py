"""
jarvis/commands/web_commands.py
Web-related commands: open sites, search Google, etc.
"""

from __future__ import annotations

import re
import webbrowser
from urllib.parse import quote_plus

from jarvis.core.command_router import CommandResult, CommandRouter
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

SITE_MAP: dict[str, str] = {
    # English
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "github": "https://www.github.com",
    "reddit": "https://www.reddit.com",
    "twitter": "https://www.twitter.com",
    "facebook": "https://www.facebook.com",
    "amazon": "https://www.amazon.com",
    "netflix": "https://www.netflix.com",
    "wikipedia": "https://www.wikipedia.org",
    "stackoverflow": "https://stackoverflow.com",
    # Russian aliases
    "ютуб": "https://www.youtube.com",
    "ютьюб": "https://www.youtube.com",
    "гугл": "https://www.google.com",
    "гитхаб": "https://www.github.com",
    "нетфликс": "https://www.netflix.com",
    "фейсбук": "https://www.facebook.com",
    "вконтакте": "https://www.vk.com",
    "вк": "https://www.vk.com",
    "вики": "https://www.wikipedia.org",
    "википедия": "https://ru.wikipedia.org",
}


def register(router: CommandRouter) -> None:
    _all_sites = "|".join(re.escape(k) for k in SITE_MAP)

    # --- Open website by name: EN + RU ---
    @router.register(rf"(?:open|открой)\s+({_all_sites})")
    def _h_open_site(m: re.Match) -> CommandResult:
        site = m.group(1).lower()
        url = SITE_MAP.get(site, f"https://www.{site}.com")
        webbrowser.open(url)
        return CommandResult(reply=f"Открываю {site}.", action="open_website")

    # --- Open arbitrary URL ---
    @router.register(r"(?:open|открой) (?:website|url|site|сайт)\s+(https?://\S+)")
    def _h_open_url(m: re.Match) -> CommandResult:
        url = m.group(1)
        webbrowser.open(url)
        return CommandResult(reply=f"Открываю {url}.", action="open_url")

    # --- Search Google: EN ---
    @router.register(r"search(?: google| on google)?(?: for)?\s+(.+)")
    def _h_search(m: re.Match) -> CommandResult:
        query = m.group(1).strip()
        webbrowser.open(f"https://www.google.com/search?q={quote_plus(query)}")
        return CommandResult(reply=f"Ищу в Google: {query}", action="google_search")

    # --- Search Google: RU ---
    @router.register(r"(?:найди|поищи|поиск)(?: в гугле| в google)?\s+(.+)")
    def _h_search_ru(m: re.Match) -> CommandResult:
        query = m.group(1).strip()
        webbrowser.open(f"https://www.google.com/search?q={quote_plus(query)}")
        return CommandResult(reply=f"Ищу в Google: {query}", action="google_search")

    # --- Search YouTube: EN ---
    @router.register(r"(?:search|play)(?: on youtube)?\s+(.+)\s+on youtube")
    def _h_yt_search(m: re.Match) -> CommandResult:
        query = m.group(1).strip()
        webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(query)}")
        return CommandResult(reply=f"Ищу на YouTube: {query}", action="youtube_search")

    # --- Search YouTube: RU ---
    @router.register(r"(?:найди|поищи|включи|поставь)(?: на ютубе| на youtube)?\s+(.+)\s+(?:на ютубе|на youtube)")
    def _h_yt_search_ru(m: re.Match) -> CommandResult:
        query = m.group(1).strip()
        webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(query)}")
        return CommandResult(reply=f"Ищу на YouTube: {query}", action="youtube_search")

    log.info("Web commands registered.")
