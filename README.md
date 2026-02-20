# J.A.R.V.I.S. — Phase 1

**Just A Rather Very Intelligent System**

A macOS push-to-talk voice assistant. Hold a hotkey, speak a command, and watch it happen.

## Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Run
python main.py
```

> **macOS Permissions**: Grant **Microphone** and **Accessibility** access when prompted.

## Supported Commands

| Command | What it does |
|---------|-------------|
| "open YouTube" | Opens YouTube in your browser |
| "open Google" | Opens Google in your browser |
| "volume up" | Increases system volume |
| "volume down" | Decreases system volume |
| "what time is it" | Speaks the current time |

## How It Works

1. Hold **Right ⌘** (configurable in `config/settings.yaml`)
2. Speak your command
3. Release the key
4. JARVIS transcribes → cleans → executes

## Configuration

Edit `config/settings.yaml` to change:
- Hotkey binding
- Whisper model size (`tiny`/`base`/`small`/`medium`/`large`)
- TTS voice and speed
- Filler words list

## Testing

```bash
python -m pytest tests/ -v
```

## Project Structure

```
J_A_R_V_I_S/
├── main.py                 # Entry point
├── core/
│   ├── listener.py         # Hotkey detection (pynput)
│   ├── recorder.py         # Audio capture while key is held
│   ├── transcriber.py      # STT via Whisper
│   └── dispatcher.py       # Routes text to command handlers
├── commands/
│   ├── system.py           # Volume control
│   ├── browser.py          # Open URLs
│   └── timers.py           # Time-related commands
├── utils/
│   ├── text_cleaner.py     # Filler word removal
│   └── speaker.py          # TTS (macOS say)
├── config/
│   └── settings.yaml       # All tunables
├── logs/
│   └── actions.log         # Runtime audit trail
├── tests/
│   └── test_dispatcher.py  # Command routing tests
├── requirements.txt
└── README.md
```