"""
Animated splash / onboarding overlay.

Flow:
  1. Deep-blue screen with brand centred.
  2. After a brief pause the brand animates upward (ease-out cubic).
  3. A glassy profile-card grid (2 × 3) appears below.
  4. Clicking a card selects it; Continue button activates.
  5. Clicking Continue slides the overlay off the top.
"""

import customtkinter as ctk
from automation.taxpayers import TAXPAYERS
from ui import theme as T

_ORDER = ["hanaa", "hesham", "khaled", "faten", "tarek", "fouad"]


def _initials(name: str) -> str:
    parts = name.split()
    return "".join(p[0].upper() for p in parts[:2])


def _make_avatar(parent, name: str, color: str, size: int = 42):
    frame = ctk.CTkFrame(parent, width=size, height=size,
                         corner_radius=size // 2, fg_color=color)
    frame.pack_propagate(False)
    ctk.CTkLabel(
        frame, text=_initials(name), text_color="white",
        fg_color=color,
        font=ctk.CTkFont(family=T.FONT_MAIN, size=int(size * 0.38), weight="bold"),
    ).place(relx=0.5, rely=0.5, anchor="center")
    return frame


class SplashOverlay(ctk.CTkFrame):
    """Full-window deep-blue overlay placed on top of the already-built main UI."""

    def __init__(self, parent, *, on_complete):
        super().__init__(parent, fg_color=T.SPLASH_BG, corner_radius=0)
        self._parent      = parent
        self._on_complete = on_complete
        self._selected_key: str | None = None
        self._card_frames: dict[str, ctk.CTkFrame] = {}

        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()

        self._build()
        parent.after(700, self._start_animation)

    # ── Build ─────────────────────────────────────────────────────────────

    def _build(self):
        # Brand group (animated upward as one unit)
        self._brand_group = ctk.CTkFrame(self, fg_color="transparent")
        self._brand_group.place(relx=0.5, rely=0.50, anchor="center")

        # Logo box
        logo_box = ctk.CTkFrame(
            self._brand_group, width=80, height=80, corner_radius=22,
            fg_color="#1A3A7A", border_width=1, border_color="#2A4A8A",
        )
        logo_box.pack()
        logo_box.pack_propagate(False)
        ctk.CTkLabel(
            logo_box, text="e₿", text_color="white",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=32, weight="bold"),
        ).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            self._brand_group, text="e-Invoice Submitter",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=34, weight="bold"),
            text_color="white",
        ).pack(pady=(16, 0))

        ctk.CTkLabel(
            self._brand_group, text="Khaled Mohamed & Partners  ·  ETA portal automation",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            text_color="#8AABDF",
        ).pack(pady=(5, 0))

        # Picker panel (shown after animation)
        self._picker_group = ctk.CTkFrame(self, fg_color="transparent")

        ctk.CTkLabel(
            self._picker_group,
            text="CHOOSE TAXPAYER PROFILE",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color="#7A9ABF",
        ).pack(pady=(0, 10))

        # 2 × 3 card grid
        grid = ctk.CTkFrame(self._picker_group, fg_color="transparent")
        grid.pack()
        for i, key in enumerate(_ORDER):
            row, col = divmod(i, 2)
            p = TAXPAYERS[key]
            color = T.AVATAR_COLORS.get(key, T.BLUE)
            card = ctk.CTkFrame(
                grid,
                fg_color="#1A3560", corner_radius=12,
                border_width=1, border_color="#2A4570",
            )
            card.grid(row=row, column=col, padx=5, pady=5, sticky="ew")
            grid.grid_columnconfigure(col, weight=1)

            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(fill="x", padx=12, pady=10)

            ava = _make_avatar(inner, p["english"], color, size=38)
            ava.pack(side="left")

            txt = ctk.CTkFrame(inner, fg_color="transparent")
            txt.pack(side="left", padx=(10, 0), fill="x", expand=True)

            ctk.CTkLabel(
                txt, text=p["english"],
                font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
                text_color="white", anchor="w",
            ).pack(anchor="w")
            ctk.CTkLabel(
                txt, text=p["arabic"],
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                text_color="#8AABDF", anchor="w",
            ).pack(anchor="w")

            ctk.CTkLabel(
                inner, text=p["trn"],
                font=ctk.CTkFont(family=T.FONT_MONO, size=11),
                text_color="#607A9A",
            ).pack(side="right")

            # Checkmark placeholder (shown when selected)
            check_var = ctk.StringVar(value="")
            check_lbl = ctk.CTkLabel(
                inner, textvariable=check_var, width=22, height=22,
                text_color=T.BLUE_700, fg_color="white",
                corner_radius=11,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=12, weight="bold"),
            )
            check_lbl.pack(side="right", padx=(0, 6))

            self._card_frames[key] = {
                "frame": card, "check_var": check_var,
                "check_lbl": check_lbl,
            }

            for w in (card, inner, txt) + tuple(inner.winfo_children()) + tuple(txt.winfo_children()):
                w.bind("<Button-1>", lambda e, k=key: self._select_card(k))
                w.bind("<Enter>",    lambda e, k=key: self._hover_card(k, True))
                w.bind("<Leave>",    lambda e, k=key: self._hover_card(k, False))

        # Footer
        foot = ctk.CTkFrame(self._picker_group, fg_color="transparent")
        foot.pack(fill="x", pady=(14, 0))

        ctk.CTkLabel(
            foot, text="You can switch profiles at any time from the sidebar.",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            text_color="#607A9A",
        ).pack(side="left")

        self._continue_btn = ctk.CTkButton(
            foot, text="Continue  →",
            width=160, height=44, corner_radius=T.RADIUS_SM,
            fg_color=T.BLUE, hover_color=T.BLUE_H, text_color="white",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=14, weight="bold"),
            state="disabled",
            command=self._on_continue,
        )
        self._continue_btn.pack(side="right")

    # ── Card interaction ─────────────────────────────────────────────────

    def _select_card(self, key: str):
        # Deselect old
        if self._selected_key and self._selected_key in self._card_frames:
            old = self._card_frames[self._selected_key]
            old["frame"].configure(fg_color="#1A3560", border_color="#2A4570")
            old["check_var"].set("")
            old["check_lbl"].configure(fg_color="transparent", text_color="transparent")

        self._selected_key = key
        info = self._card_frames[key]
        info["frame"].configure(fg_color="#1E4080", border_color="white")
        info["check_var"].set("✓")
        info["check_lbl"].configure(fg_color="white", text_color=T.BLUE_700)
        self._continue_btn.configure(state="normal")

    def _hover_card(self, key: str, entering: bool):
        if key == self._selected_key:
            return
        info = self._card_frames[key]
        if entering:
            info["frame"].configure(fg_color="#1E3D6A", border_color="#3A5585")
        else:
            info["frame"].configure(fg_color="#1A3560", border_color="#2A4570")

    # ── Animation ────────────────────────────────────────────────────────

    def _start_animation(self):
        self._animate_up(step=0, total=30, start=0.50, end=0.28)

    def _animate_up(self, step, total, start, end):
        if step > total:
            self._show_picker()
            return
        t     = step / total
        eased = 1 - (1 - t) ** 3
        rely  = start + (end - start) * eased
        self._brand_group.place_configure(rely=rely)
        self._parent.after(16, lambda: self._animate_up(step + 1, total, start, end))

    def _show_picker(self):
        self._picker_group.place(relx=0.5, rely=0.60, anchor="center")
        self._picker_group.lift()

    # ── Continue ─────────────────────────────────────────────────────────

    def _on_continue(self):
        if not self._selected_key:
            return
        self._continue_btn.configure(state="disabled")
        self._slide_out(step=0, total=22)

    def _slide_out(self, step, total):
        if step > total:
            self._on_complete(self._selected_key)
            self.destroy()
            return
        t     = step / total
        eased = t ** 2
        h     = self._parent.winfo_height()
        y     = -int(h * eased)
        self.place_configure(y=y)
        self._parent.after(14, lambda: self._slide_out(step + 1, total))
