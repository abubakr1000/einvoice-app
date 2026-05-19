import os
import subprocess
from tkinter import messagebox
import customtkinter as ctk

from automation.taxpayers import TAXPAYERS
from database.db import get_submissions_for_taxpayer, clear_submissions_for_taxpayer
from ui import theme as T

COLS      = ["Submitted", "Internal ID", "Receiver TRN", "Amount · EGP", "Status", "ETA UUID", "Action"]
COL_WIDTHS = [132, 140, 120, 130, 110, 200, 100]


class HistoryTab(ctk.CTkFrame):
    def __init__(self, parent, taxpayer_key: str):
        super().__init__(parent, fg_color=T.BG_WINDOW, corner_radius=0)
        self._taxpayer_key = taxpayer_key
        self._build_ui()
        self.refresh()

    def set_taxpayer(self, key: str):
        self._taxpayer_key = key
        self.refresh()

    # ── Build ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_rowconfigure(0, weight=0)  # KPI row
        self.grid_rowconfigure(1, weight=1)  # table
        self.grid_rowconfigure(2, weight=0)  # bottom bar
        self.grid_columnconfigure(0, weight=1)

        # ── KPI cards ─────────────────────────────────────────────────────
        self._kpi_row = ctk.CTkFrame(self, fg_color="transparent")
        self._kpi_row.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 12))

        # ── Table card ────────────────────────────────────────────────────
        table_card = ctk.CTkFrame(
            self, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        table_card.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 0))
        table_card.grid_rowconfigure(2, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

        # Table header row
        panel_hdr = ctk.CTkFrame(table_card, fg_color="transparent")
        panel_hdr.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 0))

        ctk.CTkLabel(
            panel_hdr, text="Submission history",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=14, weight="bold"),
            text_color=T.TEXT,
        ).pack(side="left")

        # Search + refresh on right
        right_tools = ctk.CTkFrame(panel_hdr, fg_color="transparent")
        right_tools.pack(side="right")

        self._search_var = ctk.StringVar()
        ctk.CTkEntry(
            right_tools, textvariable=self._search_var,
            placeholder_text="Search by ID, TRN, UUID…",
            width=240, height=32, corner_radius=T.RADIUS_SM,
            fg_color=T.BG_SURFACE, border_color=T.BORDER,
            text_color=T.TEXT,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            right_tools, text="Refresh",
            width=80, height=32, corner_radius=T.RADIUS_SM,
            fg_color=T.BG_SURFACE, hover_color=T.BLUE_PALE,
            border_width=1, border_color=T.BORDER,
            text_color=T.TEXT2,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            command=self.refresh,
        ).pack(side="left")

        # Column header
        hdr_frame = ctk.CTkFrame(table_card, fg_color=T.BG_HEADER, corner_radius=0)
        hdr_frame.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        for i, (col, w) in enumerate(zip(COLS, COL_WIDTHS)):
            ctk.CTkLabel(
                hdr_frame, text=col.upper(), width=w,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
                text_color=T.TEXT2, anchor="w",
            ).grid(row=0, column=i, padx=(10, 0), pady=9, sticky="w")

        self._body = ctk.CTkScrollableFrame(
            table_card, fg_color="transparent",
            scrollbar_button_color=T.BORDER,
            scrollbar_button_hover_color=T.BLUE_400,
        )
        self._body.grid(row=2, column=0, sticky="nsew")

        # ── Bottom bar ────────────────────────────────────────────────────
        bottom = ctk.CTkFrame(
            self, fg_color=T.BG_SURFACE, corner_radius=0,
            border_width=1, border_color=T.BORDER,
        )
        bottom.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 16))

        self._count_lbl = ctk.CTkLabel(
            bottom, text="",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            text_color=T.TEXT3,
        )
        self._count_lbl.pack(side="left", padx=18, pady=10)

        ctk.CTkButton(
            bottom, text="Clear profile history",
            width=200, height=30, corner_radius=T.RADIUS_SM,
            fg_color=T.BG_SURFACE, hover_color=T.RED_BG,
            border_width=1, border_color=T.BORDER,
            text_color=T.RED,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            command=self._clear_history,
        ).pack(side="right", padx=14, pady=8)

    # ── Refresh ───────────────────────────────────────────────────────────

    def refresh(self):
        rows = get_submissions_for_taxpayer(self._taxpayer_key)
        self._rebuild_kpi(rows)
        self._rebuild_table(rows)

    def _rebuild_kpi(self, rows: list[dict]):
        for w in self._kpi_row.winfo_children():
            w.destroy()

        total   = len(rows)
        success = sum(1 for r in rows if r.get("status") == "success")
        failed  = total - success
        amount  = sum(
            float(r.get("total_amount", 0) or 0)
            for r in rows if r.get("status") == "success"
        )
        rate = round((success / total * 100)) if total else 0

        cards = [
            ("📄", "Total Submissions", str(total),       f"{rate}% success rate",  T.BLUE,  T.BLUE_50,  T.BLUE_100),
            ("✓",  "Successful",        str(success),      "Last 30 days",           T.GREEN, T.GREEN_BG, "#C6E6D5"),
            ("!",  "Failed",            str(failed),       "Review needed" if failed else "All clear", T.RED, T.RED_BG, T.RED_BRD),
            ("₿",  "Total Value · EGP", f"{amount:,.2f}",  "Submitted",              T.AMBER, T.AMBER_BG, T.AMBER_BRD),
        ]
        for i, (icon, label, value, trend, color, bg, border) in enumerate(cards):
            card = ctk.CTkFrame(
                self._kpi_row, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
                border_width=1, border_color=T.BORDER,
            )
            card.grid(row=0, column=i, sticky="ew", padx=(0, 12) if i < 3 else 0)
            self._kpi_row.grid_columnconfigure(i, weight=1)

            # Accent bar at top
            ctk.CTkFrame(card, fg_color=color, height=3, corner_radius=0
                         ).pack(fill="x")

            body = ctk.CTkFrame(card, fg_color="transparent")
            body.pack(fill="x", padx=16, pady=(12, 14))

            # Icon box
            ico_box = ctk.CTkFrame(
                body, width=38, height=38, corner_radius=10,
                fg_color=bg, border_width=1, border_color=border,
            )
            ico_box.pack(side="left", anchor="n")
            ico_box.pack_propagate(False)
            ctk.CTkLabel(
                ico_box, text=icon, text_color=color,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=16, weight="bold"),
                fg_color=bg,
            ).place(relx=0.5, rely=0.5, anchor="center")

            text_col = ctk.CTkFrame(body, fg_color="transparent")
            text_col.pack(side="left", padx=(14, 0), fill="x", expand=True)

            ctk.CTkLabel(
                text_col, text=label,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11, weight="bold"),
                text_color=T.TEXT3, anchor="w",
            ).pack(anchor="w")

            ctk.CTkLabel(
                text_col, text=value,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=22, weight="bold"),
                text_color=T.TEXT, anchor="w",
            ).pack(anchor="w", pady=(1, 0))

            ctk.CTkLabel(
                text_col, text=trend,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                text_color=T.TEXT3, anchor="w",
            ).pack(anchor="w")

    def _rebuild_table(self, rows: list[dict]):
        for w in self._body.winfo_children():
            w.destroy()

        try:
            self._count_lbl.configure(
                text=f"Showing  {len(rows)}  submission{'s' if len(rows) != 1 else ''}"
            )
        except Exception:
            pass

        if not rows:
            empty = ctk.CTkFrame(self._body, fg_color="transparent")
            empty.pack(pady=60, fill="x")

            ico_box = ctk.CTkFrame(
                empty, width=56, height=56, corner_radius=14,
                fg_color=T.BLUE_50, border_width=1, border_color=T.BLUE_100,
            )
            ico_box.pack()
            ico_box.pack_propagate(False)
            ctk.CTkLabel(ico_box, text="📄", font=ctk.CTkFont(size=24),
                         fg_color=T.BLUE_50).place(relx=0.5, rely=0.5, anchor="center")

            ctk.CTkLabel(
                empty, text="No submissions yet",
                font=ctk.CTkFont(family=T.FONT_MAIN, size=14, weight="bold"),
                text_color=T.TEXT,
            ).pack(pady=(12, 4))
            ctk.CTkLabel(
                empty,
                text="When this profile submits invoices through the ETA portal, they'll appear here.",
                font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
                text_color=T.TEXT3, wraplength=360,
            ).pack()
            return

        for r_idx, row in enumerate(rows):
            bg = T.BG_SURFACE if r_idx % 2 == 0 else T.BG_MUTED
            row_f = ctk.CTkFrame(self._body, fg_color=bg, corner_radius=0)
            row_f.pack(fill="x", pady=0)

            amount = ""
            try:
                amount = f"{float(row['total_amount']):,.2f}"
            except Exception:
                pass

            is_success   = row.get("status") == "success"
            status_text  = "Success" if is_success else "Failed"
            status_bg    = T.GREEN_BG  if is_success else T.RED_BG
            status_fg    = T.GREEN_INK if is_success else T.RED_H
            status_brd   = "#C6E6D5"   if is_success else T.RED_BRD

            date_str = str(row.get("date_submitted", ""))[:19]
            date_d   = date_str[:10]   if len(date_str) >= 10 else date_str
            date_t   = date_str[11:]   if len(date_str) > 10 else ""

            eta_uuid = str(row.get("eta_uuid", "") or "")
            uuid_short = (eta_uuid[:6] + "…" + eta_uuid[-6:]) if len(eta_uuid) > 14 else eta_uuid

            # Date cell — stacked date + time
            date_cell = ctk.CTkFrame(row_f, fg_color="transparent", width=COL_WIDTHS[0])
            date_cell.grid(row=0, column=0, padx=(10, 0), pady=(10, 10), sticky="w")
            date_cell.grid_propagate(False)
            ctk.CTkLabel(
                date_cell, text=date_d,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
                text_color=T.TEXT, anchor="w",
            ).pack(anchor="w")
            ctk.CTkLabel(
                date_cell, text=date_t,
                font=ctk.CTkFont(family=T.FONT_MONO, size=10),
                text_color=T.TEXT3, anchor="w",
            ).pack(anchor="w")

            # Text cells
            text_cells = [
                (str(row.get("internal_id", "")),  1, T.FONT_MONO,  12, T.TEXT),
                (str(row.get("receiver_trn", "")), 2, T.FONT_MONO,  12, T.TEXT),
                (amount,                            3, T.FONT_MONO,  12, T.TEXT),
            ]
            for text, col, font, size, color in text_cells:
                ctk.CTkLabel(
                    row_f, text=text, width=COL_WIDTHS[col], anchor="w",
                    font=ctk.CTkFont(family=font, size=size),
                    text_color=color,
                ).grid(row=0, column=col, padx=(10, 0), pady=10, sticky="w")

            # Status pill
            pill = ctk.CTkFrame(row_f, fg_color=status_bg, corner_radius=99,
                                border_width=1, border_color=status_brd)
            pill.grid(row=0, column=4, padx=(10, 0), pady=10, sticky="w")
            ctk.CTkLabel(
                pill, text=status_text, text_color=status_fg,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11, weight="bold"),
                fg_color=status_bg,
            ).pack(padx=9, pady=3)

            # UUID chip
            if eta_uuid:
                chip = ctk.CTkFrame(row_f, fg_color=T.BG_MUTED, corner_radius=T.RADIUS_XS,
                                    border_width=1, border_color=T.BORDER_SOFT)
                chip.grid(row=0, column=5, padx=(10, 0), pady=10, sticky="w")
                ctk.CTkLabel(
                    chip, text=uuid_short,
                    font=ctk.CTkFont(family=T.FONT_MONO, size=11),
                    text_color=T.TEXT2, fg_color=T.BG_MUTED,
                ).pack(padx=8, pady=3)
            else:
                ctk.CTkLabel(
                    row_f, text="—", width=COL_WIDTHS[5], anchor="w",
                    text_color=T.TEXT4,
                    font=ctk.CTkFont(family=T.FONT_MONO, size=12),
                ).grid(row=0, column=5, padx=(10, 0), pady=10)

            # Action button
            if is_success and row.get("pdf_path") and os.path.exists(str(row["pdf_path"])):
                pdf_path = row["pdf_path"]
                ctk.CTkButton(
                    row_f, text="↓ PDF",
                    width=COL_WIDTHS[6] - 16, height=28, corner_radius=T.RADIUS_XS,
                    fg_color=T.BLUE_50, hover_color=T.BLUE_100,
                    border_width=1, border_color=T.BLUE_100,
                    text_color=T.BLUE_700,
                    font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
                    command=lambda p=pdf_path: _open_file(p),
                ).grid(row=0, column=6, padx=(8, 10), pady=8, sticky="w")
            else:
                ctk.CTkLabel(
                    row_f, text="—", width=COL_WIDTHS[6], anchor="center",
                    text_color=T.TEXT4,
                ).grid(row=0, column=6, padx=(8, 0), pady=8)

            # Bottom separator
            ctk.CTkFrame(row_f, fg_color=T.BORDER_SOFT, height=1, corner_radius=0
                         ).grid(row=1, column=0, columnspan=7, sticky="ew")

    # ── Actions ───────────────────────────────────────────────────────────

    def _clear_history(self):
        english = TAXPAYERS.get(self._taxpayer_key, {}).get("english", self._taxpayer_key)
        if messagebox.askyesno(
            "Confirm Clear",
            f"Clear all history for:\n{english}\n\nThis cannot be undone.",
        ):
            clear_submissions_for_taxpayer(self._taxpayer_key)
            self.refresh()


def _open_file(path: str):
    try:
        os.startfile(path)
    except Exception:
        subprocess.Popen(["explorer", path])
