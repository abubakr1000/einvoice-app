import customtkinter as ctk

from automation.taxpayers import TAXPAYERS
from ui.submission_tab import SubmissionTab
from ui.history_tab import HistoryTab
from ui.taxpayer_dialog import TaxpayerDialog
from ui.splash import SplashOverlay
from ui import theme as T

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")

_ORDER = ["hanaa", "hesham", "khaled", "faten", "tarek", "fouad"]


def _initials(name: str) -> str:
    return "".join(p[0].upper() for p in name.split()[:2])


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.configure(fg_color=T.BG_WINDOW)
        self.title("e-Invoice Submitter — Khaled Mohamed & Partners")
        self.geometry(f"{T.WIN_W}x{T.WIN_H}")
        self.minsize(1000, 680)
        self.resizable(True, True)

        self._active_key: str = ""
        self._sub_tab: SubmissionTab | None = None
        self._hist_tab: HistoryTab | None = None

        self._build_placeholder()
        self.after(80, self._show_splash)

    # ── Splash ────────────────────────────────────────────────────────────

    def _show_splash(self):
        SplashOverlay(self, on_complete=self._on_splash_done)

    def _on_splash_done(self, taxpayer_key: str):
        self._active_key = taxpayer_key
        self._build_main_ui()

    # ── Placeholder ───────────────────────────────────────────────────────

    def _build_placeholder(self):
        self._placeholder = ctk.CTkFrame(self, fg_color=T.BG_WINDOW, corner_radius=0)
        self._placeholder.place(x=0, y=0, relwidth=1, relheight=1)

    # ── Main UI ───────────────────────────────────────────────────────────

    def _build_main_ui(self):
        self._placeholder.destroy()

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)

        self._sidebar = _Sidebar(
            self,
            on_page_switch=self._switch_page,
            on_run_all=self._open_run_all_dialog,
            on_switch_taxpayer=self._show_taxpayer_dialog,
        )
        self._sidebar.grid(row=0, column=0, sticky="nsew")

        right = ctk.CTkFrame(self, fg_color=T.BG_WINDOW, corner_radius=0)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(0, weight=0)
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self._hbar = _HeaderBar(right)
        self._hbar.grid(row=0, column=0, sticky="ew")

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
                self._hbar.set_title("New Submission", "Queue invoices and submit them in one batch via the ETA portal.")
        else:
            self._hist_tab.refresh()
            self._hist_tab.tkraise()
            if hasattr(self, "_hbar"):
                self._hbar.set_title("Submission History", "All submitted invoices with their ETA UUIDs and signed PDFs.")
        if hasattr(self, "_sidebar"):
            self._sidebar.set_active(page)

    def _refresh_taxpayer(self):
        if not self._active_key:
            return
        tp = TAXPAYERS[self._active_key]
        english = tp["english"]
        trn     = tp["trn"]
        color   = T.AVATAR_COLORS.get(self._active_key, T.BLUE)

        if hasattr(self, "_sidebar"):
            self._sidebar.update_taxpayer(english, trn, self._active_key, color)
        if hasattr(self, "_hbar"):
            self._hbar.update_taxpayer(english)
        if self._sub_tab:
            self._sub_tab.set_taxpayer(self._active_key)
        if self._hist_tab:
            self._hist_tab.set_taxpayer(self._active_key)

    def _show_taxpayer_dialog(self):
        dlg = TaxpayerDialog(self, active_key=self._active_key)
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
            parent, width=T.SIDEBAR_W, corner_radius=0,
            fg_color=T.BG_DEEP, border_width=0,
        )
        self.grid_propagate(False)
        self._on_page_switch   = on_page_switch
        self._nav_btns: dict[str, ctk.CTkButton] = {}
        self._avatar_frame: ctk.CTkFrame | None = None
        self._taxpayer_lbl: ctk.CTkLabel | None = None
        self._trn_lbl: ctk.CTkLabel | None = None
        self._build(on_run_all, on_switch_taxpayer)

        # Right border
        border = ctk.CTkFrame(self, fg_color=T.BORDER, width=1, corner_radius=0)
        border.place(relx=1.0, rely=0, relheight=1, x=-1)

    def _build(self, on_run_all, on_switch_taxpayer):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)  # spacer

        # ── Brand ─────────────────────────────────────────────────────────
        brand = ctk.CTkFrame(self, fg_color="transparent", height=70)
        brand.grid(row=0, column=0, sticky="ew")
        brand.pack_propagate(False)

        brand_inner = ctk.CTkFrame(brand, fg_color="transparent")
        brand_inner.place(relx=0, rely=0.5, anchor="w", x=18)

        logo_box = ctk.CTkFrame(
            brand_inner, width=36, height=36, corner_radius=10,
            fg_color=T.BG_SURFACE, border_width=1, border_color=T.BORDER,
        )
        logo_box.pack(side="left")
        logo_box.pack_propagate(False)
        ctk.CTkLabel(
            logo_box, text="e₿", text_color=T.BLUE,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=14, weight="bold"),
        ).place(relx=0.5, rely=0.5, anchor="center")

        txt = ctk.CTkFrame(brand_inner, fg_color="transparent")
        txt.pack(side="left", padx=(10, 0))
        ctk.CTkLabel(
            txt, text="e-Invoice",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=15, weight="bold"),
            text_color=T.TEXT,
        ).pack(anchor="w")
        ctk.CTkLabel(
            txt, text="Submitter · ETA",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
            text_color=T.TEXT3,
        ).pack(anchor="w")

        # ── Workspace section ──────────────────────────────────────────────
        ws = ctk.CTkFrame(self, fg_color="transparent")
        ws.grid(row=1, column=0, sticky="ew", padx=18, pady=(4, 0))

        ctk.CTkLabel(
            ws, text="WORKSPACE",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color=T.TEXT3,
        ).pack(anchor="w", pady=(0, 6))

        nav = ctk.CTkFrame(ws, fg_color="transparent")
        nav.pack(fill="x")
        for page_id, label in self._NAV:
            btn = ctk.CTkButton(
                nav, text=label, anchor="w",
                height=38, corner_radius=T.RADIUS_SM,
                fg_color="transparent", hover_color=T.BLUE_PALE,
                text_color=T.TEXT2,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
                command=lambda p=page_id: self._on_page_switch(p),
            )
            btn.pack(fill="x", pady=2)
            self._nav_btns[page_id] = btn

        # ── Actions section ────────────────────────────────────────────────
        act = ctk.CTkFrame(self, fg_color="transparent")
        act.grid(row=2, column=0, sticky="ew", padx=18, pady=(14, 0))

        ctk.CTkLabel(
            act, text="ACTIONS",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color=T.TEXT3,
        ).pack(anchor="w", pady=(0, 6))

        ctk.CTkButton(
            act, text="Run All Profiles", anchor="w",
            height=38, corner_radius=T.RADIUS_SM,
            fg_color="transparent", hover_color=T.BLUE_PALE,
            text_color=T.TEXT2,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            command=on_run_all,
        ).pack(fill="x", pady=2)

        # Spacer
        ctk.CTkFrame(self, fg_color="transparent").grid(row=4, column=0, sticky="nsew")

        # ── Active profile panel ───────────────────────────────────────────
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=5, column=0, sticky="ew", padx=18, pady=(0, 18))

        # Section label + switch link
        lbl_row = ctk.CTkFrame(bottom, fg_color="transparent")
        lbl_row.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            lbl_row, text="ACTIVE PROFILE",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color=T.TEXT3,
        ).pack(side="left")
        ctk.CTkButton(
            lbl_row, text="Switch",
            width=48, height=18,
            fg_color="transparent", hover_color="transparent",
            text_color=T.BLUE, hover=False,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            command=on_switch_taxpayer,
        ).pack(side="right")

        # Profile card
        profile_card = ctk.CTkFrame(
            bottom, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS_SM,
            border_width=1, border_color=T.BORDER,
        )
        profile_card.pack(fill="x")
        profile_card.bind("<Button-1>", lambda e: on_switch_taxpayer())

        card_inner = ctk.CTkFrame(profile_card, fg_color="transparent")
        card_inner.pack(fill="x", padx=10, pady=10)

        # Avatar placeholder (updated later)
        self._avatar_frame = ctk.CTkFrame(
            card_inner, width=36, height=36, corner_radius=18,
            fg_color=T.BLUE,
        )
        self._avatar_frame.pack(side="left")
        self._avatar_frame.pack_propagate(False)
        self._avatar_lbl = ctk.CTkLabel(
            self._avatar_frame, text="—", text_color="white",
            fg_color=T.BLUE,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=14, weight="bold"),
        )
        self._avatar_lbl.place(relx=0.5, rely=0.5, anchor="center")

        txt2 = ctk.CTkFrame(card_inner, fg_color="transparent")
        txt2.pack(side="left", padx=(10, 0), fill="x", expand=True)

        self._taxpayer_lbl = ctk.CTkLabel(
            txt2, text="—",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            text_color=T.TEXT, anchor="w",
        )
        self._taxpayer_lbl.pack(anchor="w")

        self._trn_lbl = ctk.CTkLabel(
            txt2, text="TRN · —",
            font=ctk.CTkFont(family=T.FONT_MONO, size=11),
            text_color=T.TEXT3, anchor="w",
        )
        self._trn_lbl.pack(anchor="w")

        ctk.CTkLabel(
            card_inner, text="›", text_color=T.TEXT3,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=16),
        ).pack(side="right")

    def set_active(self, page_id: str):
        for pid, btn in self._nav_btns.items():
            if pid == page_id:
                btn.configure(fg_color=T.BG_SURFACE, text_color=T.BLUE_700,
                              border_width=1, border_color=T.BORDER)
            else:
                btn.configure(fg_color="transparent", text_color=T.TEXT2,
                              border_width=0)

    def update_taxpayer(self, name: str, trn: str, key: str, color: str):
        if self._taxpayer_lbl:
            self._taxpayer_lbl.configure(text=name)
        if self._trn_lbl:
            self._trn_lbl.configure(text=f"TRN · {trn}")
        if self._avatar_frame and self._avatar_lbl:
            ini = "".join(p[0].upper() for p in name.split()[:2])
            self._avatar_frame.configure(fg_color=color)
            self._avatar_lbl.configure(text=ini, fg_color=color)


# ── Header Bar ────────────────────────────────────────────────────────────────

class _HeaderBar(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(
            parent, height=T.HEADER_H, corner_radius=0,
            fg_color=T.BG_WINDOW,
        )
        self.grid_propagate(False)
        self._title_lbl: ctk.CTkLabel | None = None
        self._sub_lbl: ctk.CTkLabel | None = None
        self._build()

    def _build(self):
        # Left: title + subtitle
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.pack(side="left", padx=28, fill="y")

        self._title_lbl = ctk.CTkLabel(
            left, text="",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=18, weight="bold"),
            text_color=T.TEXT,
        )
        self._title_lbl.pack(anchor="w", pady=(14, 0))

        self._sub_lbl = ctk.CTkLabel(
            left, text="",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            text_color=T.TEXT3,
        )
        self._sub_lbl.pack(anchor="w")

        # Right: status pill
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.pack(side="right", padx=20)

        status_pill = ctk.CTkFrame(
            right, fg_color=T.GREEN_BG, corner_radius=99,
            border_width=1, border_color="#C6E6D5",
        )
        status_pill.pack(side="left", padx=(0, 8))

        dot = ctk.CTkFrame(status_pill, width=6, height=6, corner_radius=3, fg_color=T.GREEN)
        dot.pack(side="left", padx=(10, 0), pady=8)
        dot.pack_propagate(False)

        ctk.CTkLabel(
            status_pill, text="Connected · ETA portal",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            text_color=T.GREEN_INK,
        ).pack(side="left", padx=(6, 12), pady=6)

        # Bottom border
        ctk.CTkFrame(self, fg_color=T.BORDER_SOFT, height=1, corner_radius=0
                     ).pack(side="bottom", fill="x")

    def set_title(self, title: str, subtitle: str = ""):
        if self._title_lbl:
            self._title_lbl.configure(text=title)
        if self._sub_lbl:
            self._sub_lbl.configure(text=subtitle)

    def update_taxpayer(self, name: str):
        pass  # kept for compatibility
