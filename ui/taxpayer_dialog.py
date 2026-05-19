import customtkinter as ctk

from automation.taxpayers import TAXPAYERS
from ui import theme as T

_ORDER = ["hanaa", "hesham", "khaled", "faten", "tarek", "fouad"]


def _initials(name: str) -> str:
    return "".join(p[0].upper() for p in name.split()[:2])


class TaxpayerDialog(ctk.CTkToplevel):
    """Modal for switching taxpayer profiles."""

    def __init__(self, parent, active_key: str = ""):
        super().__init__(parent)
        self.result: str | None = None
        self._active_key = active_key
        self.configure(fg_color=T.BG_SURFACE)
        self.title("Switch Profile")
        self.resizable(False, False)
        self.grab_set()
        self.focus_force()
        self._build()
        self._center(parent)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Layout ────────────────────────────────────────────────────────────

    def _build(self):
        outer = ctk.CTkFrame(self, fg_color=T.BG_SURFACE, corner_radius=0)
        outer.pack(fill="both", expand=True)

        # ── Header ────────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(outer, fg_color=T.BG_SURFACE, corner_radius=0,
                           border_width=0)
        hdr.pack(fill="x", padx=22, pady=(20, 14))

        hdr_ico = ctk.CTkFrame(
            hdr, width=40, height=40, corner_radius=12,
            fg_color=T.BLUE_50, border_width=1, border_color=T.BLUE_100,
        )
        hdr_ico.pack(side="left")
        hdr_ico.pack_propagate(False)
        ctk.CTkLabel(hdr_ico, text="👥", font=ctk.CTkFont(size=18),
                     fg_color=T.BLUE_50).place(relx=0.5, rely=0.5, anchor="center")

        hdr_txt = ctk.CTkFrame(hdr, fg_color="transparent")
        hdr_txt.pack(side="left", padx=(14, 0))
        ctk.CTkLabel(
            hdr_txt, text="Switch taxpayer profile",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=16, weight="bold"),
            text_color=T.TEXT, anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            hdr_txt, text="Pick a profile to load its queue and history.",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            text_color=T.TEXT3, anchor="w",
        ).pack(anchor="w")

        # Close button
        ctk.CTkButton(
            hdr, text="✕", width=30, height=30, corner_radius=T.RADIUS_SM,
            fg_color="transparent", hover_color=T.BG_DEEP,
            text_color=T.TEXT3,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=14),
            command=self._on_close,
        ).pack(side="right", anchor="n")

        # ── Divider ────────────────────────────────────────────────────────
        ctk.CTkFrame(outer, fg_color=T.BORDER_SOFT, height=1, corner_radius=0
                     ).pack(fill="x")

        # ── Profile list ──────────────────────────────────────────────────
        list_frame = ctk.CTkFrame(outer, fg_color="transparent")
        list_frame.pack(fill="x", padx=8, pady=8)

        for key in _ORDER:
            p        = TAXPAYERS[key]
            english  = p["english"]
            arabic   = p["arabic"]
            trn      = p["trn"]
            color    = T.AVATAR_COLORS.get(key, T.BLUE)
            is_active = key == self._active_key

            row = ctk.CTkFrame(
                list_frame,
                fg_color=T.BG_DEEP if is_active else "transparent",
                corner_radius=T.RADIUS_SM,
                border_width=1,
                border_color=T.BORDER if is_active else "transparent",
            )
            row.pack(fill="x", padx=6, pady=2)

            inner = ctk.CTkFrame(row, fg_color="transparent")
            inner.pack(fill="x", padx=14, pady=10)

            # Avatar
            ava = ctk.CTkFrame(
                inner, width=40, height=40, corner_radius=20, fg_color=color,
            )
            ava.pack(side="left")
            ava.pack_propagate(False)
            ctk.CTkLabel(
                ava, text=_initials(english), text_color="white",
                fg_color=color,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=15, weight="bold"),
            ).place(relx=0.5, rely=0.5, anchor="center")

            # Name + Arabic
            name_col = ctk.CTkFrame(inner, fg_color="transparent")
            name_col.pack(side="left", padx=(12, 0), fill="x", expand=True)
            ctk.CTkLabel(
                name_col, text=english,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
                text_color=T.TEXT, anchor="w",
            ).pack(anchor="w")
            ctk.CTkLabel(
                name_col, text=arabic,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                text_color=T.TEXT3, anchor="w",
            ).pack(anchor="w")

            # TRN
            trn_col = ctk.CTkFrame(inner, fg_color="transparent")
            trn_col.pack(side="right", padx=(0, 4))
            if is_active:
                pill = ctk.CTkFrame(
                    trn_col, fg_color=T.BLUE_50, corner_radius=99,
                    border_width=1, border_color=T.BLUE_100,
                )
                pill.pack(side="right", padx=(8, 0))
                ctk.CTkLabel(
                    pill, text="✓  Active",
                    font=ctk.CTkFont(family=T.FONT_MAIN, size=11, weight="bold"),
                    text_color=T.BLUE_700, fg_color=T.BLUE_50,
                ).pack(padx=9, pady=3)
            else:
                ctk.CTkLabel(
                    trn_col, text="›",
                    font=ctk.CTkFont(family=T.FONT_MAIN, size=16),
                    text_color=T.TEXT3,
                ).pack(side="right", padx=(8, 0))

            ctk.CTkLabel(
                trn_col, text=trn,
                font=ctk.CTkFont(family=T.FONT_MONO, size=11),
                text_color=T.TEXT2,
            ).pack(side="right")
            ctk.CTkLabel(
                trn_col, text="TRN  ",
                font=ctk.CTkFont(family=T.FONT_MAIN, size=9),
                text_color=T.TEXT4,
            ).pack(side="right")

            for widget in (row, inner, name_col, ava) + tuple(name_col.winfo_children()):
                widget.bind("<Button-1>", lambda e, k=key: self._select(k))
                widget.bind("<Enter>",    lambda e, r=row, a=is_active: r.configure(
                    fg_color=T.BLUE_50 if not a else T.BG_DEEP,
                    border_color=T.BLUE_100 if not a else T.BORDER))
                widget.bind("<Leave>",    lambda e, r=row, a=is_active: r.configure(
                    fg_color=T.BG_DEEP if a else "transparent",
                    border_color=T.BORDER if a else "transparent"))

        # ── Footer ────────────────────────────────────────────────────────
        ctk.CTkFrame(outer, fg_color=T.BORDER_SOFT, height=1, corner_radius=0
                     ).pack(fill="x")

        foot = ctk.CTkFrame(outer, fg_color="#FAFBFD", corner_radius=0)
        foot.pack(fill="x", padx=18, pady=12)

        ctk.CTkButton(
            foot, text="Cancel",
            height=36, corner_radius=T.RADIUS_SM,
            fg_color="transparent",
            border_width=1, border_color=T.BORDER,
            hover_color=T.BG_DEEP,
            text_color=T.TEXT3,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            command=self._on_close,
        ).pack(side="right")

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
        self.geometry(f"{max(w, 500)}x{h}+{px}+{py}")
