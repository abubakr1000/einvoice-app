import customtkinter as ctk

from automation.taxpayers import TAXPAYERS
from ui import theme as T

_ORDER = ["hanaa", "hesham", "khaled", "faten", "tarek", "fouad"]


class TaxpayerDialog(ctk.CTkToplevel):
    """Light-themed modal for switching taxpayer profiles."""

    def __init__(self, parent):
        super().__init__(parent)
        self.result: str | None = None
        self.configure(fg_color=T.BG_WINDOW)
        self.title("Switch Taxpayer Profile")
        self.resizable(False, False)
        self.grab_set()
        self.focus_force()
        self._build()
        self._center(parent)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Layout ────────────────────────────────────────────────────────────

    def _build(self):
        outer = ctk.CTkFrame(
            self, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        outer.pack(padx=20, pady=20, fill="both", expand=True)

        # Header band
        hdr = ctk.CTkFrame(outer, fg_color=T.BLUE, corner_radius=T.RADIUS,
                           height=72)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        ctk.CTkLabel(
            hdr, text="Switch Taxpayer Profile",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=16, weight="bold"),
            text_color="white",
        ).pack(expand=True)

        # Section label
        ctk.CTkLabel(
            outer, text="SELECT PROFILE",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color=T.TEXT3,
        ).pack(anchor="w", padx=12, pady=(14, 6))

        # Profile buttons
        for key in _ORDER:
            english = TAXPAYERS[key]["english"]
            arabic  = TAXPAYERS[key]["arabic"]
            self._profile_row(outer, key, english, arabic)

        ctk.CTkFrame(outer, fg_color=T.BORDER, height=1, corner_radius=0
                     ).pack(fill="x", padx=0, pady=(12, 10))

        ctk.CTkButton(
            outer, text="Cancel",
            height=36, corner_radius=T.RADIUS_SM,
            fg_color="transparent",
            border_width=1, border_color=T.BORDER,
            hover_color=T.BLUE_PALE,
            text_color=T.TEXT3,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            command=self._on_close,
        ).pack(fill="x", padx=12, pady=(0, 12))

    def _profile_row(self, parent, key, english, arabic):
        row = ctk.CTkFrame(
            parent, fg_color=T.BG_CARD_ALT,
            corner_radius=T.RADIUS_SM,
            border_width=1, border_color=T.BORDER,
        )
        row.pack(fill="x", padx=12, pady=3)

        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=10)

        ctk.CTkLabel(
            inner, text=english,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            text_color=T.TEXT, anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            inner, text=arabic,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
            text_color=T.TEXT3, anchor="w",
        ).pack(anchor="w")

        for widget in (row, inner) + tuple(inner.winfo_children()):
            widget.bind("<Button-1>", lambda e, k=key: self._select(k))
            widget.bind("<Enter>",    lambda e, r=row: r.configure(
                fg_color=T.BLUE_PALE, border_color=T.BLUE))
            widget.bind("<Leave>",    lambda e, r=row: r.configure(
                fg_color=T.BG_CARD_ALT, border_color=T.BORDER))

    # ── Actions ───────────────────────────────────────────────────────────

    def _select(self, key: str):
        self.result = key
        self.grab_release()
        self.destroy()

    def _on_close(self):
        self.result = None
        self.grab_release()
        self.destroy()

    def _center(self, parent):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        px = parent.winfo_x() + (parent.winfo_width()  - w) // 2
        py = parent.winfo_y() + (parent.winfo_height() - h) // 2
        self.geometry(f"{w}x{h}+{px}+{py}")
