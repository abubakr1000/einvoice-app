"""
Animated splash/onboarding overlay.

Flow:
  1. Blue screen — "e-Invoice Submitter" centred in white.
  2. After a brief pause the logo animates upward (ease-out cubic).
  3. A white taxpayer dropdown appears below the logo.
  4. Choosing a taxpayer reveals a white circular arrow button.
  5. Clicking the arrow calls on_complete(taxpayer_key) and slides the
     overlay off the top so the main UI is revealed.
"""

import customtkinter as ctk
from automation.taxpayers import TAXPAYERS
from ui import theme as T

_ORDER = ["hanaa", "hesham", "khaled", "faten", "tarek", "fouad"]


class SplashOverlay(ctk.CTkFrame):
    """Full-window blue overlay placed on top of the already-built main UI."""

    def __init__(self, parent, *, on_complete):
        super().__init__(parent, fg_color=T.SPLASH_BG, corner_radius=0)
        self._parent      = parent
        self._on_complete = on_complete
        self._selected_key: str | None = None

        # Cover the entire window
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()

        self._build()
        parent.after(700, self._start_animation)

    # ── Widget construction ───────────────────────────────────────────────

    def _build(self):
        # ── Logo group (animated as one unit) ────────────────────────────
        self._logo_group = ctk.CTkFrame(self, fg_color="transparent")
        self._logo_group.place(relx=0.5, rely=0.50, anchor="center")

        ctk.CTkLabel(
            self._logo_group,
            text="e-Invoice Submitter",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=38, weight="bold"),
            text_color="white",
        ).pack()

        ctk.CTkLabel(
            self._logo_group,
            text="Khaled Mohamed & Partners",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            text_color="#B8D4FF",          # light blue-white, valid hex
        ).pack(pady=(4, 0))

        # ── Dropdown group (shown after animation) ────────────────────────
        self._dropdown_group = ctk.CTkFrame(self, fg_color="transparent")
        # Placed later by _show_dropdown()

        ctk.CTkLabel(
            self._dropdown_group,
            text="CHOOSE TAXPAYER PROFILE",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color="#B8D4FF",
        ).pack(pady=(0, 8))

        taxpayer_names = [TAXPAYERS[k]["english"] for k in _ORDER]

        self._option_var = ctk.StringVar(value="Select a profile...")
        self._option_menu = ctk.CTkOptionMenu(
            self._dropdown_group,
            variable=self._option_var,
            values=taxpayer_names,
            width=300,
            height=46,
            corner_radius=T.RADIUS,
            fg_color="white",
            button_color="#1D4ED8",
            button_hover_color=T.BLUE,
            text_color=T.TEXT,
            dropdown_fg_color="white",
            dropdown_hover_color=T.BLUE_PALE,
            dropdown_text_color=T.TEXT,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            dropdown_font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            command=self._on_taxpayer_selected,
        )
        self._option_menu.pack()

        # ── Arrow button (shown after taxpayer chosen) ────────────────────
        self._arrow_btn = ctk.CTkButton(
            self,
            text="›",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=32, weight="bold"),
            fg_color="white",
            hover_color=T.BLUE_LIGHT,
            text_color=T.BLUE,
            width=64,
            height=64,
            corner_radius=32,
            border_width=0,
            command=self._on_arrow_clicked,
        )
        # Not placed until taxpayer is chosen

    # ── Animation ────────────────────────────────────────────────────────

    def _start_animation(self):
        self._animate_up(step=0, total=30, start=0.50, end=0.30)

    def _animate_up(self, step, total, start, end):
        if step > total:
            self._show_dropdown()
            return
        t     = step / total
        eased = 1 - (1 - t) ** 3          # ease-out cubic
        rely  = start + (end - start) * eased
        self._logo_group.place_configure(rely=rely)
        self._parent.after(16, lambda: self._animate_up(step + 1, total, start, end))

    def _show_dropdown(self):
        self._dropdown_group.place(relx=0.5, rely=0.52, anchor="center")
        self._dropdown_group.lift()

    # ── Interactions ─────────────────────────────────────────────────────

    def _on_taxpayer_selected(self, choice: str):
        for key in _ORDER:
            if TAXPAYERS[key]["english"] == choice:
                self._selected_key = key
                break
        if self._selected_key:
            self._arrow_btn.place(relx=0.5, rely=0.70, anchor="center")
            self._arrow_btn.lift()

    def _on_arrow_clicked(self):
        if not self._selected_key:
            return
        self._arrow_btn.configure(state="disabled")
        self._slide_out(step=0, total=22)

    # ── Exit animation ────────────────────────────────────────────────────

    def _slide_out(self, step, total):
        if step > total:
            self._on_complete(self._selected_key)
            self.destroy()
            return
        t     = step / total
        eased = t ** 2                     # ease-in quadratic
        h     = self._parent.winfo_height()
        y     = -int(h * eased)
        self.place_configure(y=y)
        self._parent.after(14, lambda: self._slide_out(step + 1, total))
