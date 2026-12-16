# ✋ Hand Scroll Controller

**Control your Mac's scroll with hand gestures — no touching required.**

A lightweight macOS menu-bar app that uses your webcam and MediaPipe hand tracking to scroll any window based on your hand position.

## Features

- **Menu-bar app** — runs quietly in the background with a ✋ icon
- **Auto-starts at login** — always ready when you are
- **Low battery drain** — adaptive frame rate that idles when no hand is visible
- **Gesture controls:**

| Gesture | Action |
|---------|--------|
| Hand above center | Scroll up |
| Hand below center | Scroll down |
| Fist | Pause scrolling |
| Pinch (thumb + index) | Press Like (L key) |
| No hand | Stops scrolling |

## Installation

### Requirements

- macOS 10.15+
- Python 3.9+
- A webcam

### Quick Start

```bash
git clone https://github.com/Umayrhabib343/hand-gesture-control.git
cd hand-gesture-control
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

### Build as Mac App (Recommended)

Double-click `build_app.command` to create **Hand Scroll Controller.app** — a standalone app you can drag to Applications.

Or build manually:

```bash
source venv/bin/activate
pip install pyinstaller
pyinstaller --noconfirm handscroll.spec
```

The built app appears in `dist/Hand Scroll Controller.app`.

### Permissions

On first launch, macOS will ask for:

1. **Camera** — to see your hand gestures
2. **Accessibility** — to send scroll events (grant in System Settings → Privacy & Security → Accessibility)

## Tips

- Use in a well-lit room for best tracking
- Keep your hand clearly visible to the camera
- The dead zone in the middle means "no scroll" — rest your hand there
- Move your hand higher/lower for faster scroll speed

## Tech Stack

- [MediaPipe](https://mediapipe.dev/) — hand landmark detection
- [OpenCV](https://opencv.org/) — camera capture
- [PyAutoGUI](https://pyautogui.readthedocs.io/) — scroll event injection
- [rumps](https://github.com/jaredks/rumps) — macOS menu-bar integration

## Author

**Umayr Habib**
- GitHub: [@Umayrhabib343](https://github.com/Umayrhabib343)

## License

MIT License — see [LICENSE](LICENSE) for details.
