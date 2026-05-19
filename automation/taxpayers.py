# Central definition of the 6 taxpayer profiles.
# Each key is the short English id used for folder names and DB filtering.

TAXPAYERS: dict[str, dict] = {
    "hanaa":  {"english": "Hanaa Roshdy",    "arabic": "هناء رشدي عبدالوهاب",  "folder": "hanaa"},
    "hesham": {"english": "Hesham Mohamed",  "arabic": "هشام محمد فؤاد علي",    "folder": "hesham"},
    "khaled": {"english": "Khaled Mohamed",  "arabic": "خالد محمد فؤاد علي",    "folder": "khaled"},
    "faten":  {"english": "Faten Mohamed",   "arabic": "فاتن محمد فؤاد علي",    "folder": "faten"},
    "tarek":  {"english": "Tarek Mohamed",   "arabic": "طارق محمد فؤاد علي",    "folder": "tarek"},
    "fouad":  {"english": "Fouad Mohamed",   "arabic": "فؤاد محمد فؤاد علي",    "folder": "fouad"},
}

# The firm header shown on the portal's taxpayer-selection screen.
# It is NOT a selectable profile — it is only the firm's trade name.
FIRM_NAME = "خالد محمد فؤاد علي و شريكه"


def get_by_key(key: str) -> dict:
    return TAXPAYERS[key]


def get_by_arabic(arabic: str) -> str | None:
    """Return the English key matching an Arabic name, or None."""
    for key, info in TAXPAYERS.items():
        if info["arabic"] == arabic:
            return key
    return None


def pdf_subdir(base_path: str, key: str) -> str:
    """Return the full PDF save directory for a taxpayer key."""
    import os
    folder = TAXPAYERS[key]["folder"]
    path = os.path.join(base_path, folder)
    os.makedirs(path, exist_ok=True)
    return path
