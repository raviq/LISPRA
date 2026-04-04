<p align="center">
  <img src="lispra_logo.svg" alt="LISPRA logo" width="600"/>
</p>

# LISPRA

A lightweight LISP editor with an integrated SBCL REPL, built with PyQt6.

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-GPL--3.0-green)
![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Linux-lightgrey)

## Features

- **Syntax highlighting** for Common Lisp — keywords, builtins, strings, comments, numbers, reader macros, and more
- **Integrated SBCL REPL** — send the entire buffer or just a selection directly to the REPL
- **Parenthesis matching** with mismatch detection
- **Line numbers** with current-line highlighting
- **Dark theme** inspired by Material Design
- **macOS integration** — custom Dock icon and native menu bar naming
- **Standard editor operations** — New, Open, Save, Save As, Undo, Redo, Cut, Copy, Paste

## Screenshot

![LISPRA](screenshot.png)

## Requirements

- Python 3.9+
- [PyQt6](https://pypi.org/project/PyQt6/) >= 6.5.0
- [SBCL](http://www.sbcl.org/) (Steel Bank Common Lisp) installed and accessible

### Installing SBCL

**macOS (Homebrew):**

```bash
brew install sbcl
```

**Ubuntu / Debian:**

```bash
sudo apt install sbcl
```

**Arch Linux:**

```bash
sudo pacman -S sbcl
```

> By default, LISPRA looks for SBCL at `/opt/homebrew/bin/sbcl`. If your SBCL is installed elsewhere, update the path in `lisp_editor.py` (`ReplWidget._start_sbcl`).

## Installation

```bash
git clone https://github.com/raviq/LISPRA.git
cd LISPRA
pip install -r requirements.txt
```

## Usage

```bash
python lisp_editor.py
```

### Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+N` | New file |
| `Ctrl+O` | Open file |
| `Ctrl+S` | Save file |
| `Ctrl+Shift+S` | Save As |
| `Ctrl+Z` | Undo |
| `Ctrl+Shift+Z` | Redo |
| `Ctrl+Return` | Send buffer to REPL |
| `Ctrl+Shift+Return` | Send selection to REPL |

## Building a Standalone App (macOS)

You can package LISPRA as a standalone macOS application using PyInstaller:

```bash
pip install pyinstaller
pyinstaller --onedir --windowed --name "LISPRA" --icon LispEditor.icns lisp_editor.py
```

The built app will be in the `dist/` directory.

## Project Structure

```
LISPRA/
├── lisp_editor.py      # Main application (single-file)
├── example.lisp        # Sample LISP file
├── LispEditor.icns     # macOS app icon
├── requirements.txt    # Python dependencies
├── LICENSE             # GPLv3 license
└── README.md           # This file
```

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -m 'Add my feature'`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Open a Pull Request

## License

This project is licensed under the GNU General Public License v3.0 — see the [LICENSE](LICENSE) file for details.

## Author

**Rafik Hadfi** ([rafik dot hadfi at gmail dot com](mailto:rafik.hadfi@gmail.com))
