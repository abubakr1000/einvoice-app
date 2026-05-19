import os
import subprocess
from tkinter import messagebox
import customtkinter as ctk

from automation.taxpayers import TAXPAYERS
from database.db import get_submissions_for_taxpayer, clear_submissions_for_taxpayer
from ui import theme as T

COLS = ["Date", "Internal ID", "Receiver TRN", "Amount (EGP)", "Status", "ETA UUID", "Action"]
COL_WIDTHS = [148, 112, 124, 114, 78, 224, 102]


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
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # ── KPI cards row ─────────────────────────────────────────────────
        self._kpi_row = ctk.CTkFrame(self, fg_color="transparent")
        self._kpi_row.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 10))

        # ── Table card ────────────────────────────────────────────────────
        table_card = ctk.CTkFrame(
            self, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        table_card.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 10))
        table_card.grid_rowconfigure(2, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

        # Panel label
        panel_hdr = ctk.CTkFrame(table_card, fg_color="transparent")
        panel_hdr.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 6))

        ctk.CTkLabel(
            panel_hdr, text="Submission History",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            text_color=T.TEXT,
        ).pack(side="left")

        # Column header
        hdr_frame = ctk.CTkFrame(table_card, fg_color=T.BG_HEADER, corner_radius=0)
        hdr_frame.grid(row=1, column=0, sticky="ew")
        for i, (col, w) in enumerate(zip(COLS, COL_WIDTHS)):
            ctk.CTkLabel(
                hdr_frame, text=col, width=w,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11, weight="bold"),
                text_color=T.BLUE, anchor="w",
            ).grid(row=0, column=i, padx=(8, 0), pady=8, sticky="w")

        self._body = ctk.CTkScrollableFrame(
            table_card, fg_color="transparent",
            scrollbar_button_color=T.BORDER,
            scrollbar_button_hover_color=T.BLUE,
        )
        self._body.grid(row=2, column=0, sticky="nsew")

        # ── Bottom bar ────────────────────────────────────────────────────
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 20))

        ctk.CTkButton(
            bottom, text="Refresh",
            width=110, height=34, corner_radius=T.RADIUS_SM,
            fg_color=T.BG_SURFACE, hover_color=T.BLUE_PALE,
            border_width=1, border_color=T.BORDER,
            text_color=T.TEXT2,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            command=self.refresh,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            bottom, text="Clear This Profile's History",
            width=230, height=34, corner_radius=T.RADIUS_SM,
            fg_color=T.RED_BG, hover_color=T.RED_H,
            border_width=1, border_color="#FECACA",
            text_color=T.RED,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            command=self._clear_history,
        ).pack(side="left")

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

        cards = [
            ("Total Submissions", str(total),       T.BLUE,       T.BLUE_PALE),
            ("Successful",        str(success),      T.GREEN,      T.GREEN_BG),
            ("Failed",            str(failed),       T.RED,        T.RED_BG),
            ("Total (EGP)",       f"{amount:,.2f}", T.AMBER,      T.AMBER_BG),
        ]
        for i, (label, value, color, bg) in enumerate(cards):
            card = ctk.CTkFrame(
                self._kpi_row,
                fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
                border_width=1, border_color=T.BORDER,
            )
            card.grid(row=0, column=i, sticky="ew",
                      padx=(0, 10) if i < 3 else 0)
            self._kpi_row.grid_columnconfigure(i, weight=1)

            # Colored top accent bar
            accent = ctk.CTkFrame(card, fg_color=color, height=3,
                                  corner_radius=0)
            accent.pack(fill="x")

            ctk.CTkLabel(
                card, text=label,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                text_color=T.TEXT3,
            ).pack(anchor="w", padx=16, pady=(12, 2))

            ctk.CTkLabel(
                card, text=value,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=24, weight="bold"),
                text_color=color,
            ).pack(anchor="w", padx=16, pady=(0, 14))

    def _rebuild_table(self, rows: list[dict]):
        for w in self._body.winfo_children():
            w.destroy()

        if not rows:
            ctk.CTkLabel(
                self._body,
                text="No submissions yet for this profile.",
                text_color=T.TEXT3,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            ).pack(pady=30)
            return

        for r_idx, row in enumerate(rows):
            bg = T.BG_CARD if r_idx % 2 == 0 else T.BG_CARD_ALT
            row_f = ctk.CTkFrame(self._body, fg_color=bg, corner_radius=0)
            row_f.pack(fill="x", pady=0)

            amount = ""
            try:
                amount = f"{float(row['total_amount']):,.2f}"
            except Exception:
                pass

            is_success   = row.get("status") == "success"
            status_text  = "Success" if is_success else "Failed"
            status_color = T.TEXT_GREEN if is_success else T.TEXT_RED

            cells = [
                (str(row.get("date_submitted", ""))[:19], T.TEXT2),
                (str(row.get("internal_id", "")),          T.TEXT),
                (str(row.get("receiver_trn", "")),         T.TEXT),
                (amount,                                    T.TEXT),
                (status_text,                               status_color),
                (str(row.get("eta_uuid", "") or ""),       T.TEXT3),
            ]
            for i, ((text, color), w) in enumerate(zip(cells, COL_WIDTHS[:-1])):
                ctk.CTkLabel(
                    row_f, text=text, width=w, anchor="w",
                    font=ctk.CTkFont(
                        family=T.FONT_MONO if i in (1, 2, 5) else T.FONT_MAIN,
                        size=11,
                    ),
                    text_color=color,
                ).grid(row=0, column=i, padx=(8, 0), pady=7, sticky="w")

            if (is_success and row.get("pdf_path")
                    and os.path.exists(str(row["pdf_path"]))):
                pdf_path = row["pdf_path"]
                ctk.CTkButton(
                    row_f, text="Open PDF",
                    width=COL_WIDTHS[-1] - 12, height=26,
                    corner_radius=T.RADIUS_SM,
                    fg_color=T.GREEN_BG, hover_color=T.GREEN_H,
                    text_color=T.GREEN,
                    font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                    command=lambda p=pdf_path: _open_file(p),
                ).grid(row=0, column=len(COLS) - 1, padx=(8, 6), pady=4, sticky="w")
            else:
                ctk.CTkLabel(
                    row_f, text="—", width=COL_WIDTHS[-1], anchor="w",
                    text_color=T.TEXT3,
                ).grid(row=0, column=len(COLS) - 1, padx=(8, 0), pady=7)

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
