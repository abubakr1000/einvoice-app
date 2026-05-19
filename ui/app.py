import customtkinter as ctk

from automation.taxpayers import TAXPAYERS
from ui.submission_tab import SubmissionTab
from ui.history_tab import HistoryTab
from ui.taxpayer_dialog import TaxpayerDialog
from ui.splash import SplashOverlay
from ui import theme as T

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.configure(fg_color=T.BG_WINDOW)
        self.title("e-Invoice Submitter")
        self.geometry(f"{T.WIN_W}x{T.WIN_H}")
        self.minsize(960, 640)
        self.resizable(True, True)

        self._active_key: str = ""
        self._sub_tab: SubmissionTab | None = None
        self._hist_tab: HistoryTab | None = None

        # Build the main UI first (hidden under splash)
        self._build_placeholder()
        # Show splash on top
        self.after(80, self._show_splash)

    # ── Splash ────────────────────────────────────────────────────────────

    def _show_splash(self):
        SplashOverlay(self, on_complete=self._on_splash_done)

    def _on_splash_done(self, taxpayer_key: str):
        self._active_key = taxpayer_key
        self._build_main_ui()

    # ── Placeholder while splash is visible ───────────────────────────────

    def _build_placeholder(self):
        """Empty frame shown behind the splash — avoids flicker."""
        self._placeholder = ctk.CTkFrame(self, fg_color=T.BG_WINDOW, corner_radius=0)
        self._placeholder.place(x=0, y=0, relwidth=1, relheight=1)

    # ── Main UI ───────────────────────────────────────────────────────────

    def _build_main_ui(self):
        self._placeholder.destroy()

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)

        # Sidebar
        self._sidebar = _Sidebar(
            self,
            on_page_switch=self._switch_page,
            on_run_all=self._open_run_all_dialog,
            on_switch_taxpayer=self._show_taxpayer_dialog,
        )
        self._sidebar.grid(row=0, column=0, sticky="nsew")

        # Right column
        right = ctk.CTkFrame(self, fg_color=T.BG_WINDOW, corner_radius=0)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(0, weight=0)
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self._hbar = _HeaderBar(right)
        self._hbar.grid(row=0, column=0, sticky="ew")

        # Page container — both tabs share cell (0,0); tkraise() switches
        pgc = ctk.CTkFrame(right, fg_color=T.BG_WINDOW, corner_radius=0)
        pgc.grid(row=1, column=0, sticky="nsew")
        pgc.grid_rowconfigure(0, weight=1)
        pgc.grid_columnconfigure(0, weight=1)

        self._sub_tab = SubmissionTab(pgc, taxpayer_key=self._active_key)
        self._sub_tab.grid(row=0, column=0, sticky="nsew")

        self._hist_tab = HistoryTab(pgc, taxpayer_key=self._active_key)
        self._hist_tab.grid(row=0, column=0, sticky="nsew")

        self._switch_page("submission")
        self._refresh_taxpayer()

    def _switch_page(self, page: str):
        if self._sub_tab is None:
            return
        if page == "submission":
            self._sub_tab.tkraise()
            if hasattr(self, "_hbar"):
                self._hbar.set_title("New Submission")
        else:
            self._hist_tab.refresh()
            self._hist_tab.tkraise()
            if hasattr(self, "_hbar"):
                self._hbar.set_title("Submission History")
        if hasattr(self, "_sidebar"):
            self._sidebar.set_active(page)

    def _refresh_taxpayer(self):
        if not self._active_key:
            return
        english = TAXPAYERS[self._active_key]["english"]
        if hasattr(self, "_sidebar"):
            self._sidebar.update_taxpayer(english)
        if hasattr(self, "_hbar"):
            self._hbar.update_taxpayer(english)
        if self._sub_tab:
            self._sub_tab.set_taxpayer(self._active_key)
        if self._hist_tab:
            self._hist_tab.set_taxpayer(self._active_key)

    def _show_taxpayer_dialog(self):
        dlg = TaxpayerDialog(self)
        self.wait_window(dlg)
        if dlg.result:
            self._active_key = dlg.result
            self._refresh_taxpayer()

    def _open_run_all_dialog(self):
        if self._sub_tab is None:
            return
        from ui.run_all_dialog import RunAllDialog
        RunAllDialog(self, self._sub_tab)

    def refresh_history(self):
        if self._hist_tab:
            self._hist_tab.refresh()


# ── Sidebar ───────────────────────────────────────────────────────────────────

class _Sidebar(ctk.CTkFrame):
    _NAV = [
        ("submission", "New Submission"),
        ("history",    "History"),
    ]

    def __init__(self, parent, *, on_page_switch, on_run_all, on_switch_taxpayer):
        super().__init__(
            parent,
            width=T.SIDEBAR_W,
            corner_radius=0,
            fg_color=T.BG_SURFACE,
            border_width=0,
        )
        self.grid_propagate(False)
        self._on_page_switch = on_page_switch
        self._nav_btns: dict[str, ctk.CTkButton] = {}
        self._taxpayer_lbl: ctk.CTkLabel | None = None
        self._build(on_run_all, on_switch_taxpayer)

        # Right border line
        border = ctk.CTkFrame(self, fg_color=T.BORDER, width=1, corner_radius=0)
        border.place(relx=1.0, rely=0, relheight=1, x=-1)

    def _build(self, on_run_all, on_switch_taxpayer):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        # ── Brand ─────────────────────────────────────────────────────────
        brand = ctk.CTkFrame(self, fg_color="transparent", height=72)
        brand.grid(row=0, column=0, sticky="ew")
        brand.grid_propagate(False)

        inner = ctk.CTkFrame(brand, fg_color="transparent")
        inner.place(relx=0.0, rely=0.5, anchor="w", x=20)

        ctk.CTkLabel(
            inner, text="e-Invoice",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=16, weight="bold"),
            text_color=T.BLUE,
        ).pack(anchor="w")

        ctk.CTkLabel(
            inner, text="Submitter",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            text_color=T.TEXT2,
        ).pack(anchor="w")

        # ── Divider ───────────────────────────────────────────────────────
        ctk.CTkFrame(self, fg_color=T.BORDER, height=1, corner_radius=0
                     ).grid(row=1, column=0, sticky="ew")

        # ── Navigation ────────────────────────────────────────────────────
        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.grid(row=2, column=0, sticky="ew", padx=10, pady=(14, 0))

        ctk.CTkLabel(
            nav, text="MENU",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color=T.TEXT3,
        ).pack(anchor="w", padx=8, pady=(0, 6))

        for page_id, label in self._NAV:
            btn = ctk.CTkButton(
                nav,
                text=label,
                anchor="w",
                height=40,
                corner_radius=T.RADIUS_SM,
                fg_color="transparent",
                hover_color=T.BLUE_PALE,
                text_color=T.TEXT2,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
                command=lambda p=page_id: self._on_page_switch(p),
            )
            btn.pack(fill="x", pady=2)
            self._nav_btns[page_id] = btn

        # ── Spacer ────────────────────────────────────────────────────────
        ctk.CTkFrame(self, fg_color="transparent").grid(row=3, column=0, sticky="nsew")

        # ── Bottom panel ─────────────────────────────────────────────────
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=4, column=0, sticky="ew", padx=14, pady=(0, 18))

        ctk.CTkFrame(bottom, fg_color=T.BORDER, height=1, corner_radius=0
                     ).pack(fill="x", pady=(0, 14))

        ctk.CTkLabel(
            bottom, text="ACTIVE PROFILE",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color=T.TEXT3,
        ).pack(anchor="w")

        self._taxpayer_lbl = ctk.CTkLabel(
            bottom, text="—",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12, weight="bold"),
            text_color=T.BLUE,
            wraplength=186, justify="left",
        )
        self._taxpayer_lbl.pack(anchor="w", pady=(3, 12))

        ctk.CTkButton(
            bottom, text="Switch Profile",
            height=34, corner_radius=T.RADIUS_SM,
            fg_color=T.BG_CARD_ALT,
            hover_color=T.BLUE_PALE,
            border_width=1, border_color=T.BORDER,
            text_color=T.TEXT2,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            command=on_switch_taxpayer,
        ).pack(fill="x", pady=(0, 6))

        ctk.CTkButton(
            bottom, text="Run All Profiles",
            height=34, corner_radius=T.RADIUS_SM,
            fg_color=T.GREEN, hover_color=T.GREEN_H,
            text_color="white",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12, weight="bold"),
            command=on_run_all,
        ).pack(fill="x")

    def set_active(self, page_id: str):
        for pid, btn in self._nav_btns.items():
            if pid == page_id:
                btn.configure(fg_color=T.BLUE_PALE, text_color=T.BLUE)
            else:
                btn.configure(fg_color="transparent", text_color=T.TEXT2)

    def update_taxpayer(self, name: str):
        if self._taxpayer_lbl:
            self._taxpayer_lbl.configure(text=name)


# ── Header Bar ────────────────────────────────────────────────────────────────

class _HeaderBar(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(
            parent, height=T.HEADER_H, corner_radius=0,
            fg_color=T.BG_SURFACE,
        )
        self.grid_propagate(False)
        self._title_lbl: ctk.CTkLabel | None = None
        self._taxpayer_lbl: ctk.CTkLabel | None = None
        self._build()

    def _build(self):
        self._title_lbl = ctk.CTkLabel(
            self, text="",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=16, weight="bold"),
            text_color=T.TEXT,
        )
        self._title_lbl.pack(side="left", padx=24)

        right = ctk.CTkFrame(self, fg_color="transparent")
        right.pack(side="right", padx=20)

        ctk.CTkLabel(
            right, text="Active:",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
            text_color=T.TEXT3,
        ).pack(side="left", padx=(0, 5))

        self._taxpayer_lbl = ctk.CTkLabel(
            right, text="—",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12, weight="bold"),
            text_color=T.BLUE,
        )
        self._taxpayer_lbl.pack(side="left")

        ctk.CTkFrame(self, fg_color=T.BORDER, height=1, corner_radius=0
                     ).pack(side="bottom", fill="x")

    def set_title(self, title: str):
        if self._title_lbl:
            self._title_lbl.configure(text=title)

    def update_taxpayer(self, name: str):
        if self._taxpayer_lbl:
            self._taxpayer_lbl.configure(text=name)
