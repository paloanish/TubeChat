# TubeChat

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey.svg)

A desktop app for archiving, browsing, and searching YouTube Live Stream Chats and Video Comments locally without downloading the video.

## ✨ Features

* **Chat & Comments Only:** Extracts live chat replays (including Super Chats and Super Stickers) and comments directly to `.txt` files.

* **Newest & Top Comments:** Fetches both sort orders (`_comments_new.txt` and `_comments_top.txt`) and caches them in memory for instant switching via the dropdown.

* **Structured Display:** Full-width Super Chat/Sticker banners, `PINNED` / `CREATOR` / `HEARTED` badges, and collapsible reply threads (`▸ Show N replies`).

* **Color Emojis (Windows ONLY):** Rasterizes `Segoe UI Emoji` glyphs with Pillow to bypass Tkinter's monochrome emoji rendering on Windows.

* **Pagination & Search:** Paginates at 500 lines per page with match-case search, match highlighting, and Previous/Next navigation.

* **Offline File Loader:** **Open File Button** auto-detects saved Live Chat or Comments `.txt` files and loads matching sibling files from the same video.

* **Retry Handling:** Configured with 10 retries and a 5-second delay between attempts to handle temporary network drops.

---

## 📂 Project Structure

```yaml
TubeChat/
├── core.py                  # Live Chats / Comment parsers (Standalone possible)
├── gui.py                   # CustomTkinter GUI (Uses core.py)
├── LICENSE
├── README.md
└── requirements.txt

# --- Generated at runtime (Not in Repo) ---
├── <Title>_live_chat.txt    # Live Chats / Super Chats / Super Stickers
├── <Title>_comments_new.txt # Comments sorted by Newest
├── <Title>_comments_top.txt # Comments sorted by Top
```

---

## 🚀 Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/paloanish/TubeChat.git
cd TubeChat
```

### 2. Create a Virtual Environment

```bash
python -m venv venv

# Windows
.\venv\Scripts\activate

# Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run

```bash
# Desktop GUI
python gui.py

# CLI only (saves .txt files to the current directory)
python core.py
```

---

## 🛠️ Building a Standalone Executable

```bash
pip install pyinstaller
python -m PyInstaller --noconsole --onefile --name "TubeChat" --collect-data "customtkinter" gui.py
```

Output executable is generated in `dist/`.

---

## 📦 Download the Standalone App (No Python Required)

You can download the ready-to-use application directly from the [Releases](https://github.com/paloanish/TubeChat/releases) page. 

**How to use:**
1. Download your preferred `.zip` file from the latest release.
2. Extract the folder to your computer.
3. Double-click `TubeChat.exe` to launch the app!

---

## App Interface
![App interface](./Screenshot.png)

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---