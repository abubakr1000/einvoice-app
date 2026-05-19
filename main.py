import os
import json

# ── Bootstrap config before any other import ──────────────────────────────
_BASE = os.path.dirname(os.path.abspath(__file__))
_CONFIG_PATH = os.path.join(_BASE, "config.json")

if not os.path.exists(_CONFIG_PATH):
    _chrome_profile = os.path.join(
        os.path.expanduser("~"),
        "AppData", "Local", "Google", "Chrome", "User Data"
    )
    _defaults = {
        "pdf_save_path": "D:\\eInvoices",
        "headless": False,
        "chrome_profile_path": _chrome_profile,
    }
    with open(_CONFIG_PATH, "w", encoding="utf-8") as _f:
        json.dump(_defaults, _f, indent=2)

# ── DB init ────────────────────────────────────────────────────────────────
from database.db import init_db
init_db()

# ── Launch UI ──────────────────────────────────────────────────────────────
from ui.app import App

if __name__ == "__main__":
    app = App()
    app.mainloop()
