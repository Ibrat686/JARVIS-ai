# Jarvis — Desktop AI Assistant (Offline / Local LLM)

A production-grade Windows desktop AI assistant powered by **Ollama** (local LLM).
Runs **100% offline** — no API keys, no internet required after setup.

---

## AI Engine

| | |
|---|---|
| Engine | **Ollama** (local) |
| Supported models | deepseek-r1, mistral, llama3 |
| Auto-install | Yes — Jarvis pulls a model automatically on first run |
| Internet needed | Only for the initial model download (~4 GB) |

---

## Features

| Feature | Technology |
|---|---|
| AI Brain | Ollama local LLM (deepseek-r1 / mistral / llama3) |
| Desktop GUI | PySide6 (dark modern UI) |
| System Tray | pystray |
| Voice Input | SpeechRecognition (Google STT) |
| Voice Output | pyttsx3 |
| Remote API | FastAPI + uvicorn |
| Telegram Bot | python-telegram-bot |
| Phone Control | ADB |
| Smart TV | Samsung REST API |
| System Control | subprocess + psutil |

---

## Installation

### 1. Install Ollama

Download from **https://ollama.com** and install.

Then start the server:

```bash
ollama serve
```

Keep this running in the background (or install as a service).

### 2. Clone / download the project

```bash
git clone <repo> jarvis
cd jarvis
```

### 3. Create virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

> **PyAudio on Windows:** If `pip install pyaudio` fails:
> ```bash
> pip install pipwin && pipwin install pyaudio
> ```

### 5. Configure

```bash
copy .env.example .env
```

Edit `.env` — the only required setting is:

```env
OLLAMA_HOST=http://localhost:11434   # default — no change needed
OLLAMA_MODEL=auto                    # auto-selects best installed model
```

### 6. Run

```bash
python main.py
```

**On first run**, Jarvis will:
1. Check Ollama is running (show error dialog if not)
2. Scan for installed models
3. If none found — automatically pull `deepseek-r1` (~4 GB)
4. Show download progress in the GUI status bar
5. Start normally once the model is ready

---

## Project Structure

```
JARVIS/
├── main.py                      # Root entry point
├── .env.example                 # Environment template
├── requirements.txt
├── README.md
└── jarvis/
    ├── config/settings.py       # Centralised config (loads .env)
    ├── core/
    │   ├── ai_brain.py          # Ollama LLM wrapper + history
    │   ├── assistant.py         # Main orchestrator
    │   ├── command_router.py    # Regex decorator-style router
    │   ├── speech_engine.py     # Speech-to-text (background thread)
    │   └── voice_engine.py      # Text-to-speech (background thread)
    ├── commands/
    │   ├── system_commands.py   # open / shutdown / restart / lock / volume
    │   ├── file_commands.py     # create / delete / search / rename
    │   ├── web_commands.py      # open sites, Google / YouTube search
    │   ├── phone_commands.py    # ADB phone control
    │   └── tv_commands.py       # Samsung Smart TV control
    ├── services/
    │   ├── ollama_service.py    # Ollama API: check / list / pull / generate
    │   ├── adb_service.py       # ADB wrapper
    │   ├── tv_service.py        # TV REST API
    │   ├── system_service.py    # psutil stats
    │   └── ai_service.py        # Singleton brain for API / bot
    ├── gui/
    │   ├── main_window.py       # Dark Qt window with AI progress display
    │   ├── chat_widget.py       # Bubble-style chat
    │   ├── status_panel.py      # CPU / mic / model info bar
    │   └── settings_window.py   # Settings dialog
    ├── tray/tray_app.py         # pystray tray icon
    ├── api/
    │   ├── server.py            # uvicorn launcher
    │   └── routes.py            # REST endpoints
    ├── telegram/bot.py          # Telegram remote control
    └── utils/
        ├── logger.py            # Rotating file + console log
        └── helpers.py           # run_process, retry, sanitize, etc.
```

---

## Choosing a Model

Edit `.env`:

```env
# Auto mode (recommended) — tries deepseek-r1, then mistral, then llama3
OLLAMA_MODEL=auto

# Or pin a specific model:
OLLAMA_MODEL=mistral
OLLAMA_MODEL=deepseek-r1
OLLAMA_MODEL=llama3
```

To manually install a model before starting:

```bash
ollama pull mistral
ollama pull deepseek-r1
ollama pull llama3
```

---

## Voice Commands

Wake word: **"Jarvis"** (configurable in `.env`)

| Command | Action |
|---|---|
| Jarvis open chrome | Opens Chrome |
| Jarvis shutdown computer | Shuts down in 5 s |
| Jarvis restart computer | Restarts in 5 s |
| Jarvis lock computer | Locks screen |
| Jarvis volume up / down | Adjusts volume |
| Jarvis search google for python | Google search |
| Jarvis open youtube | Opens YouTube |
| Jarvis system status | CPU / RAM / disk info |
| Jarvis create file notes.txt | Creates file on Desktop |
| Jarvis what is recursion? | Asks local LLM |

---

## Remote API

Base URL: `http://localhost:8000/api/v1`
All endpoints require: `Authorization: Bearer <API_SECRET_TOKEN>`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/command` | Any text command → LLM |
| POST | `/shutdown` | Shutdown computer |
| POST | `/open_app` | Open application |
| GET | `/system_status` | Resource stats |

---

## Telegram Bot

1. Create a bot via @BotFather → get token
2. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_ALLOWED_USERS` in `.env`

Commands:
- `/start` — show help
- `/status` — system stats
- `/shutdown` — shutdown
- `/open <app>` — open app
- Any text → forwarded to local LLM

---

## Security

- API token in `.env` (never commit `.env`)
- Rate limiting via `slowapi`
- Telegram bot restricted to whitelisted chat IDs

---

## License

MIT
