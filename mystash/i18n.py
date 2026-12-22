"""Tiny i18n for the installer and doctor: English by default, Czech when the system language is Czech/Slovak.

Override with MYSTASH_LANG=en|cs.
"""
from __future__ import annotations

import locale
import os

MESSAGES: dict[str, dict[str, str]] = {
    "welcome": {
        "en": "Welcome to myStash – a shared memory for your AI assistants.\n"
              "This takes about a minute. Press Enter to accept the suggested answer [in brackets].",
        "cs": "Vítej v myStash – sdílené paměti pro tvé AI asistenty.\n"
              "Zabere to asi minutu. Enter potvrdí navrženou odpověď [v závorce].",
    },
    "step": {"en": "Step {n}/{total}", "cs": "Krok {n}/{total}"},
    "q_mode": {"en": "How will you use myStash?", "cs": "Jak budeš myStash používat?"},
    "mode_local": {"en": "Just me, on this computer (recommended)", "cs": "Jen já, na tomto počítači (doporučeno)"},
    "mode_server": {"en": "Host a stash for my team on this computer",
                    "cs": "Na tomto počítači bude stash pro celý tým"},
    "mode_join": {"en": "Join a team stash someone else runs", "cs": "Připojit se k týmovému stashi, který běží jinde"},
    "q_home": {"en": "Where should your knowledge live?", "cs": "Kam ukládat znalosti?"},
    "home_hint": {"en": "Plain Markdown files – you can also open the folder in Obsidian.",
                  "cs": "Obyčejné Markdown soubory – složku můžeš otevřít i v Obsidianu."},
    "q_url": {"en": "Address of the team stash (e.g. http://stash.example.com:8800)",
              "cs": "Adresa týmového stashe (např. http://stash.firma.cz:8800)"},
    "q_token": {"en": "Your access token (ask the stash admin)", "cs": "Tvůj přístupový token (dá ti ho správce stashe)"},
    "q_clients": {"en": "Which AI assistants should get access?", "cs": "Které AI asistenty připojit?"},
    "clients_hint": {"en": "Found on this computer are pre-selected. Type numbers to toggle (e.g. 2 5), "
                           "'a' = all, Enter = continue.",
                     "cs": "Nalezené na tomto počítači jsou předvybrané. Čísla přepínají výběr (např. 2 5), "
                           "'a' = vše, Enter = pokračovat."},
    "found": {"en": "found", "cs": "nalezeno"},
    "q_autostart": {"en": "Start myStash automatically when the computer starts?",
                    "cs": "Spouštět myStash automaticky po startu počítače?"},
    "autostart_hint": {"en": "Recommended – it runs quietly in the background (~60 MB RAM). Your AI assistants "
                             "start it anyway when they need it.",
                       "cs": "Doporučeno – běží tiše na pozadí (~60 MB RAM). AI asistenti si ho stejně spustí, "
                             "když ho potřebují."},
    "q_extras": {"en": "Install extras: smarter search + website with graph (needs Node.js, ~2 min)?",
                 "cs": "Nainstalovat doplňky: chytřejší hledání + web s grafem (potřebuje Node.js, ~2 min)?"},
    "no_node": {"en": "Node.js 20+ not found – skipping extras (later: install Node.js, then `mystash setup`).",
                "cs": "Node.js 20+ nenalezen – doplňky přeskočím (později: nainstaluj Node.js a spusť `mystash setup`)."},
    "summary": {"en": "Summary", "cs": "Shrnutí"},
    "s_home": {"en": "Knowledge folder", "cs": "Složka se znalostmi"},
    "s_mode": {"en": "Mode", "cs": "Režim"},
    "s_clients": {"en": "AI assistants", "cs": "AI asistenti"},
    "s_autostart": {"en": "Autostart", "cs": "Automatický start"},
    "s_extras": {"en": "Extras", "cs": "Doplňky"},
    "none": {"en": "none", "cs": "žádné"},
    "yes": {"en": "yes", "cs": "ano"},
    "no": {"en": "no", "cs": "ne"},
    "q_go": {"en": "Install now?", "cs": "Nainstalovat?"},
    "cancelled": {"en": "Cancelled – nothing was changed.", "cs": "Zrušeno – nic se nezměnilo."},
    "do_folder": {"en": "Creating the knowledge folder", "cs": "Zakládám složku se znalostmi"},
    "do_port": {"en": "Port {old} is taken by another app – using {new}", "cs": "Port {old} používá jiná aplikace – použiji {new}"},
    "do_service": {"en": "Setting up autostart", "cs": "Nastavuji automatický start"},
    "do_start": {"en": "Starting myStash", "cs": "Spouštím myStash"},
    "do_token": {"en": "Your admin token (keep it private; create more with `mystash add-token \"Name\"`)",
                 "cs": "Tvůj správcovský token (nikomu ho neposílej; další: `mystash add-token \"Jméno\"`)"},
    "do_client": {"en": "Connecting {name}", "cs": "Připojuji {name}"},
    "do_skills": {"en": "Installing skills (save / look up / tidy the stash)",
                  "cs": "Instaluji skilly (ukládání / hledání / úklid stashe)"},
    "do_extras": {"en": "Installing extras (search + website)", "cs": "Instaluji doplňky (hledání + web)"},
    "do_check": {"en": "Checking the connection", "cs": "Ověřuji spojení"},
    "backup": {"en": "backup", "cs": "záloha"},
    "failed": {"en": "failed", "cs": "selhalo"},
    "done_title": {"en": "All set! 🎉", "cs": "Hotovo! 🎉"},
    "done_next": {"en": "Next steps:", "cs": "Co dál:"},
    "done_try": {"en": "Then just tell your assistant, for example:", "cs": "Pak stačí asistentovi napsat třeba:"},
    "done_ex1": {"en": "\"Remember that our staging DB is reset every Monday – save it to my stash.\"",
                 "cs": "„Zapamatuj si, že stagingová DB se maže každé pondělí – ulož to do stashe.“"},
    "done_ex2": {"en": "\"What do we know about the checkout flow? Look in my stash.\"",
                 "cs": "„Co víme o procesu objednávky? Podívej se do stashe.“"},
    "done_web": {"en": "Browse your stash", "cs": "Prohlížení stashe"},
    "done_help": {"en": "Trouble? Run `mystash doctor`. Remove everything: `mystash uninstall`.",
                  "cs": "Problém? Spusť `mystash doctor`. Odinstalace: `mystash uninstall`."},
    "team_share": {"en": "Teammates install myStash and run:", "cs": "Kolegové nainstalují myStash a spustí:"},
    "team_firewall": {"en": "Allow port {port} in the firewall. Prefer HTTPS via a reverse proxy outside your LAN.",
                      "cs": "Povol port {port} ve firewallu. Mimo vnitřní síť použij HTTPS přes reverse proxy."},
    "doctor_title": {"en": "myStash doctor", "cs": "myStash – kontrola"},
    "unin_q": {"en": "Remove myStash from your AI assistants and stop autostart? Your notes stay in {home}.",
               "cs": "Odpojit myStash od AI asistentů a vypnout automatický start? Poznámky zůstanou v {home}."},
    "unin_done": {"en": "Removed. Your knowledge is still in {home}. To remove the program: uv tool uninstall mystash",
                  "cs": "Odebráno. Znalosti zůstaly v {home}. Program odebereš: uv tool uninstall mystash"},
    "note_claude-code": {"en": "restart Claude Code, then type /mcp", "cs": "restartuj Claude Code a napiš /mcp"},
    "note_claude-desktop": {"en": "quit and reopen Claude Desktop", "cs": "ukonči a znovu otevři Claude Desktop"},
    "note_copilot-cli": {"en": "restart copilot, then type /mcp", "cs": "restartuj copilot a napiš /mcp"},
    "note_vscode": {"en": "VS Code: Copilot Chat → Agent mode → Tools → mystash", "cs": "VS Code: Copilot Chat → režim Agent → Nástroje → mystash"},
    "note_jetbrains": {"en": "restart the IDE", "cs": "restartuj IDE"},
    "note_gemini-cli": {"en": "restart gemini, then type /mcp", "cs": "restartuj gemini a napiš /mcp"},
    "note_antigravity": {"en": "Antigravity → Manage MCP servers → Refresh", "cs": "Antigravity → Manage MCP servers → Refresh"},
    "note_cursor": {"en": "Cursor → Settings → MCP", "cs": "Cursor → Nastavení → MCP"},
    "upd_pkg": {"en": "Downloading the latest myStash", "cs": "Stahuji nejnovější myStash"},
    "upd_no_uv": {"en": "uv not found – run the install command from the README again (it updates too)",
                  "cs": "uv nenalezeno – spusť znovu instalační příkaz z README (zároveň aktualizuje)"},
    "upd_failed": {"en": "Download failed", "cs": "Stažení selhalo"},
    "upd_skills": {"en": "Skills updated", "cs": "Skilly aktualizovány"},
    "upd_rules": {"en": "Stash rules migrated to the new tool names", "cs": "Pravidla stashe převedena na nové názvy nástrojů"},
    "upd_web": {"en": "Search and web view rebuilt", "cs": "Hledání a web přestavěny"},
    "upd_docs": {"en": "Docs and starter pages", "cs": "Dokumentace a úvodní stránky"},
    "upd_service": {"en": "Background service restarted", "cs": "Služba na pozadí restartována"},
    "upd_done": {"en": "myStash updated: {old} → {new}", "cs": "myStash aktualizován: {old} → {new}"},
    "upd_reload": {"en": "Reload the tools in your AI assistants:", "cs": "Načti nástroje v AI asistentech znovu:"},
    "upd_windows": {"en": "The update continues in a new window (Windows cannot replace a running program). "
                           "Close your AI apps first.",
                    "cs": "Aktualizace pokračuje v novém okně (Windows nedovolí přepsat běžící program). "
                          "Nejdřív zavři AI aplikace."},
    "note_windsurf": {"en": "Windsurf → MCP → Refresh", "cs": "Windsurf → MCP → Refresh"},
    "note_opencode": {"en": "restart opencode", "cs": "restartuj opencode"},
    "note_codex": {"en": "restart codex", "cs": "restartuj codex"},
}


def lang() -> str:
    forced = os.environ.get("MYSTASH_LANG", "").lower()[:2]
    if forced in ("en", "cs"):
        return forced
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        v = os.environ.get(var, "")
        if v:
            return "cs" if v.lower()[:2] in ("cs", "sk") else "en"
    try:
        loc = locale.getlocale()[0] or ""
        if not loc and os.name == "nt":
            import ctypes
            import locale as _l
            loc = _l.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
    except Exception:  # noqa: BLE001
        loc = ""
    return "cs" if loc.lower()[:2] in ("cs", "sk") or loc.lower().startswith(("czech", "slovak")) else "en"


def t(key: str, **kw) -> str:
    msg = MESSAGES.get(key, {})
    text = msg.get(lang()) or msg.get("en") or key
    return text.format(**kw) if kw else text
