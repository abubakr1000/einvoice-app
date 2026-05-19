import os
import queue
import subprocess
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

from automation.submitter import InvoiceSubmitter
from automation.taxpayers import TAXPAYERS
from ui import theme as T

# Compact row columns (Description is on its own second row)
COLUMNS = [
    ("#",            36,  False),   # col 0
    ("Internal ID", 130,  True),   # col 1
    ("Receiver TRN",120,  True),   # col 2
    ("Months",       60,  True),   # col 3
    ("Unit Price",  110,  True),   # col 4
    ("Status",      100,  False),  # col 5
    ("",             40,  False),  # col 6 – action (no header)
]
STATUS_COL = 5
ACTION_COL = 6

# field key → grid column index
_FIELD_COLS = [
    ("internal_id",  1),
    ("receiver_trn", 2),
    ("months",       3),
    ("unit_price",   4),
]


def _pill_colors(status: str):
    """Return (bg, fg) for a status pill."""
    if status == "✅ Success":    return T.GREEN_BG,  T.GREEN_INK
    if status == "❌ Failed":     return T.RED_BG,    T.RED_H
    if status == "⏳ Running...": return T.BLUE_100,  T.BLUE_700
    return "#EEF1F7", T.TEXT2   # pending / neutral


def _status_text(status: str) -> str:
    return {
        "pending":       "Pending",
        "✅ Success":    "Success",
        "❌ Failed":     "Failed",
        "⏳ Running...": "Running…",
    }.get(status, status)


def _status_color(status: str) -> str:
    if status == "✅ Success":    return T.TEXT_GREEN
    if status == "❌ Failed":     return T.TEXT_RED
    if status == "⏳ Running...": return T.TEXT_BLUE
    return T.TEXT_AMBER


def _open_file(path: str):
    try:
        os.startfile(path)
    except Exception:
        subprocess.Popen(["explorer", os.path.dirname(path)])


class SubmissionTab(ctk.CTkFrame):
    def __init__(self, parent, taxpayer_key: str):
        super().__init__(parent, fg_color=T.BG_WINDOW, corner_radius=0)
        self._taxpayer_key = taxpayer_key
        self._rows: list[dict] = []
        self._running = False
        self._log_queue: queue.Queue = queue.Queue()
        self._saved_queues: dict[str, list[dict]] = {}
        self._build_ui()
        self._poll_log()

    # ── Taxpayer switch ───────────────────────────────────────────────────

    def set_taxpayer(self, key: str):
        self._save_current_queue()
        self._taxpayer_key = key
        self._restore_queue()
        self._log_append("─" * 60)
        self._log_append(f"Switched to: {TAXPAYERS[key]['english']}")

    def _save_current_queue(self):
        snapshot = []
        for rd in self._rows:
            snapshot.append({
                "internal_id":      rd["internal_id"].get(),
                "receiver_trn":     rd["receiver_trn"].get(),
                "description":      rd["description"].get(),
                "months":           rd["months"].get(),
                "unit_price":       rd["unit_price"].get(),
                "_status":          rd["_status"],
                "_pdf_path":        rd.get("_pdf_path", ""),
                "_screenshot_path": rd.get("_screenshot_path", ""),
            })
        self._saved_queues[self._taxpayer_key] = snapshot

    def _restore_queue(self):
        for rd in self._rows:
            try:
                rd.get("_frame") and rd["_frame"].destroy()
            except Exception:
                pass
        for w in self._table_body.winfo_children():
            try:
                w.destroy()
            except Exception:
                pass
        self._rows = []

        snapshot = self._saved_queues.get(self._taxpayer_key, [])
        if snapshot:
            for data in snapshot:
                rd = {
                    "internal_id":      tk.StringVar(value=data["internal_id"]),
                    "receiver_trn":     tk.StringVar(value=data["receiver_trn"]),
                    "description":      tk.StringVar(value=data["description"]),
                    "months":           tk.StringVar(value=data["months"]),
                    "unit_price":       tk.StringVar(value=data["unit_price"]),
                    "_status":          data["_status"],
                    "_pdf_path":        data.get("_pdf_path", ""),
                    "_screenshot_path": data.get("_screenshot_path", ""),
                    "_widgets":         {},
                }
                self._rows.append(rd)
                self._render_row(len(self._rows) - 1)
                if data["_status"] != "pending":
                    self._refresh_status_pill(len(self._rows) - 1, data["_status"])
        else:
            self._add_row()

        self._update_run_btn()

    # ── Build ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_rowconfigure(0, weight=0)  # action bar
        self.grid_rowconfigure(1, weight=1)  # main content
        self.grid_rowconfigure(2, weight=0)  # log
        self.grid_columnconfigure(0, weight=1)

        # ── Action bar (stats + buttons) ──────────────────────────────────
        actbar = ctk.CTkFrame(self, fg_color="transparent")
        actbar.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 0))

        # Stats strip
        stats_wrap = ctk.CTkFrame(
            actbar, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS_SM,
            border_width=1, border_color=T.BORDER,
        )
        stats_wrap.pack(side="left")

        self._stat_rows_var = tk.StringVar(value="0")
        self._stat_pend_var = tk.StringVar(value="0")
        self._stat_val_var  = tk.StringVar(value="0.00")

        def _stat_cell(parent, val_var, label_text, border_right=True):
            cell = ctk.CTkFrame(parent, fg_color="transparent")
            cell.pack(side="left")
            ctk.CTkLabel(
                cell, textvariable=val_var,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=16, weight="bold"),
                text_color=T.TEXT,
            ).pack(anchor="w", padx=(18, 18), pady=(6, 0))
            ctk.CTkLabel(
                cell, text=label_text,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
                text_color=T.TEXT3,
            ).pack(anchor="w", padx=(18, 18), pady=(0, 6))
            if border_right:
                ctk.CTkFrame(parent, fg_color=T.BORDER, width=1,
                             corner_radius=0).pack(side="left", fill="y", pady=6)

        _stat_cell(stats_wrap, self._stat_rows_var, "ROWS READY")
        _stat_cell(stats_wrap, self._stat_pend_var, "PENDING")

        # Value stat — needs "EGP" prefix
        val_cell = ctk.CTkFrame(stats_wrap, fg_color="transparent")
        val_cell.pack(side="left")
        val_inner = ctk.CTkFrame(val_cell, fg_color="transparent")
        val_inner.pack(padx=(18, 18), pady=(6, 0))
        ctk.CTkLabel(
            val_inner, text="EGP",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            text_color=T.TEXT3,
        ).pack(side="left", padx=(0, 4))
        ctk.CTkLabel(
            val_inner, textvariable=self._stat_val_var,
            font=ctk.CTkFont(family=T.FONT_MONO, size=16, weight="bold"),
            text_color=T.TEXT,
        ).pack(side="left")
        ctk.CTkLabel(
            val_cell, text="TOTAL VALUE",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color=T.TEXT3,
        ).pack(anchor="w", padx=(18, 18), pady=(0, 6))

        # Buttons
        btns = ctk.CTkFrame(actbar, fg_color="transparent")
        btns.pack(side="right")

        self._add_btn = ctk.CTkButton(
            btns, text="+ Add Row",
            width=110, height=36, corner_radius=T.RADIUS_SM,
            fg_color=T.BG_SURFACE, hover_color=T.BLUE_PALE,
            border_width=1, border_color=T.BORDER,
            text_color=T.TEXT2,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            command=self._add_row,
        )
        self._add_btn.pack(side="left", padx=(0, 8))

        self._run_btn = ctk.CTkButton(
            btns, text="Run All",
            height=36, width=220, corner_radius=T.RADIUS_SM,
            fg_color=T.BLUE, hover_color=T.BLUE_H,
            text_color="white",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            command=self._run_all,
        )
        self._run_btn.pack(side="left")

        # ── Main content — 2 columns (left: pin+tips | right: queue) ──────
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.grid(row=1, column=0, sticky="nsew", padx=20, pady=(12, 0))
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, minsize=282, weight=0)
        content.grid_columnconfigure(1, weight=1)

        # ── Left column ───────────────────────────────────────────────────
        left = ctk.CTkFrame(content, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        # PIN card
        pin_card = ctk.CTkFrame(
            left, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        pin_card.pack(fill="x", pady=(0, 12))

        pin_head = ctk.CTkFrame(pin_card, fg_color="transparent")
        pin_head.pack(fill="x", padx=16, pady=(16, 12))

        pin_ico = ctk.CTkFrame(
            pin_head, width=38, height=38, corner_radius=10,
            fg_color=T.BLUE_50, border_width=1, border_color=T.BLUE_100,
        )
        pin_ico.pack(side="left")
        pin_ico.pack_propagate(False)
        ctk.CTkLabel(
            pin_ico, text="🔒", font=ctk.CTkFont(size=17),
            fg_color=T.BLUE_50,
        ).place(relx=0.5, rely=0.5, anchor="center")

        pin_txt = ctk.CTkFrame(pin_head, fg_color="transparent")
        pin_txt.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(
            pin_txt, text="USB Token PIN",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=14, weight="bold"),
            text_color=T.TEXT,
        ).pack(anchor="w")
        ctk.CTkLabel(
            pin_txt, text="Required for digital signing",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
            text_color=T.TEXT3,
        ).pack(anchor="w")

        pin_input_row = ctk.CTkFrame(pin_card, fg_color="transparent")
        pin_input_row.pack(fill="x", padx=16, pady=(0, 10))

        self._pin_var = tk.StringVar()
        self._pin_entry = ctk.CTkEntry(
            pin_input_row, textvariable=self._pin_var,
            show="●",
            placeholder_text="Enter PIN…",
            fg_color=T.BG_SURFACE, border_color=T.BORDER,
            text_color=T.TEXT,
            font=ctk.CTkFont(family=T.FONT_MONO, size=13),
            height=36,
        )
        self._pin_entry.pack(side="left", fill="x", expand=True)

        self._show_pin = False
        pin_eye = ctk.CTkButton(
            pin_input_row, text="👁",
            width=36, height=36, corner_radius=T.RADIUS_SM,
            fg_color=T.BG_SURFACE, hover_color=T.BLUE_PALE,
            border_width=1, border_color=T.BORDER,
            font=ctk.CTkFont(size=14),
            command=self._toggle_pin_visibility,
        )
        pin_eye.pack(side="left", padx=(8, 0))

        # Status dot row
        pin_status = ctk.CTkFrame(pin_card, fg_color="transparent")
        pin_status.pack(fill="x", padx=16, pady=(0, 14))

        self._pin_dot = ctk.CTkFrame(
            pin_status, width=7, height=7, corner_radius=4,
            fg_color=T.TEXT4,
        )
        self._pin_dot.pack(side="left")
        self._pin_dot.pack_propagate(False)

        self._pin_status_lbl = ctk.CTkLabel(
            pin_status, text="Waiting for PIN…",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
            text_color=T.TEXT3,
        )
        self._pin_status_lbl.pack(side="left", padx=(8, 0))

        self._pin_var.trace_add("write", self._on_pin_change)

        # Tips card
        tips_card = ctk.CTkFrame(
            left, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        tips_card.pack(fill="x")

        tips_head = ctk.CTkFrame(tips_card, fg_color="transparent")
        tips_head.pack(fill="x", padx=14, pady=(14, 8))
        ctk.CTkLabel(
            tips_head, text="✦",
            font=ctk.CTkFont(size=13), text_color=T.BLUE_700,
        ).pack(side="left")
        ctk.CTkLabel(
            tips_head, text="  Tips",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12, weight="bold"),
            text_color=T.BLUE_700,
        ).pack(side="left")

        tips = [
            "Empty rows are ignored — leave the last row blank or remove it.",
            "You can switch profile mid-session; this queue is kept.",
            "Status pills update live as each invoice is submitted.",
        ]
        for tip in tips:
            tip_row = ctk.CTkFrame(tips_card, fg_color="transparent")
            tip_row.pack(fill="x", padx=14, pady=2)
            ctk.CTkLabel(
                tip_row, text="•", text_color=T.TEXT3,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            ).pack(side="left", anchor="n", pady=1)
            ctk.CTkLabel(
                tip_row, text=f"  {tip}",
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                text_color=T.TEXT2, wraplength=230, justify="left", anchor="w",
            ).pack(side="left", fill="x", expand=True)

        ctk.CTkFrame(tips_card, fg_color="transparent", height=10).pack()

        # ── Right column: Queue card ────────────────────────────────────────
        queue_card = ctk.CTkFrame(
            content, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        queue_card.grid(row=0, column=1, sticky="nsew")
        queue_card.grid_rowconfigure(2, weight=1)
        queue_card.grid_columnconfigure(0, weight=1)

        # Queue card header
        q_head = ctk.CTkFrame(queue_card, fg_color="transparent")
        q_head.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 0))

        q_head_l = ctk.CTkFrame(q_head, fg_color="transparent")
        q_head_l.pack(side="left")
        ctk.CTkLabel(
            q_head_l, text="Invoice queue",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=14, weight="bold"),
            text_color=T.TEXT,
        ).pack(side="left")
        self._queue_count_lbl = ctk.CTkLabel(
            q_head_l, text="",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
            text_color=T.TEXT3,
        )
        self._queue_count_lbl.pack(side="left", padx=(10, 0))

        # Column header
        hdr = ctk.CTkFrame(queue_card, fg_color=T.BG_HEADER, corner_radius=0)
        hdr.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        for i, (label, w, _) in enumerate(COLUMNS):
            ctk.CTkLabel(
                hdr, text=label, width=w,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
                text_color=T.TEXT2, anchor="w",
            ).grid(row=0, column=i, padx=(10, 0), pady=9)

        # Scrollable body
        self._table_body = ctk.CTkScrollableFrame(
            queue_card, fg_color="transparent",
            scrollbar_button_color=T.BORDER,
            scrollbar_button_hover_color=T.BLUE_400,
        )
        self._table_body.grid(row=2, column=0, sticky="nsew")

        # Separator
        ctk.CTkFrame(queue_card, fg_color=T.BORDER_SOFT, height=1, corner_radius=0
                     ).grid(row=1, column=0, sticky="ew")

        # ── Log card ──────────────────────────────────────────────────────
        log_card = ctk.CTkFrame(
            self, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        log_card.grid(row=2, column=0, sticky="ew", padx=20, pady=(12, 16))
        log_card.grid_columnconfigure(0, weight=1)

        log_hdr = ctk.CTkFrame(log_card, fg_color="transparent")
        log_hdr.grid(row=0, column=0, sticky="ew", padx=16, pady=(10, 0))

        # Pulsing LED
        self._log_led = ctk.CTkFrame(
            log_hdr, width=7, height=7, corner_radius=4, fg_color=T.GREEN,
        )
        self._log_led.pack(side="left")
        self._log_led.pack_propagate(False)

        ctk.CTkLabel(
            log_hdr, text="  Activity log",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            text_color=T.TEXT,
        ).pack(side="left")

        log_right = ctk.CTkFrame(log_hdr, fg_color="transparent")
        log_right.pack(side="right")

        self._log_box = ctk.CTkTextbox(
            log_card, height=120,
            font=ctk.CTkFont(family=T.FONT_MONO, size=11),
            fg_color=T.BG_MUTED, text_color=T.TEXT2,
            border_width=0, state="disabled",
        )
        self._log_box.grid(row=1, column=0, sticky="ew", padx=12, pady=(8, 12))

        self._pulse_led()
        self._add_row()
        self._update_run_btn()

    # ── LED pulse ─────────────────────────────────────────────────────────

    def _pulse_led(self):
        if not hasattr(self, "_led_bright"):
            self._led_bright = True
        self._led_bright = not self._led_bright
        color = T.GREEN if self._led_bright else T.GREEN_BG
        try:
            self._log_led.configure(fg_color=color)
        except Exception:
            return
        self.after(900, self._pulse_led)

    # ── PIN helpers ───────────────────────────────────────────────────────

    def _toggle_pin_visibility(self):
        self._show_pin = not self._show_pin
        self._pin_entry.configure(show="" if self._show_pin else "●")

    def _on_pin_change(self, *_):
        has_pin = bool(self._pin_var.get())
        if has_pin:
            self._pin_dot.configure(fg_color=T.GREEN)
            self._pin_status_lbl.configure(
                text="PIN set — reused for this session", text_color=T.GREEN_INK)
        else:
            self._pin_dot.configure(fg_color=T.TEXT4)
            self._pin_status_lbl.configure(text="Waiting for PIN…", text_color=T.TEXT3)
        self._update_run_btn()

    # ── Row management ────────────────────────────────────────────────────

    def _add_row(self):
        idx = len(self._rows)
        row_data = {
            "internal_id":  tk.StringVar(),
            "receiver_trn": tk.StringVar(),
            "description":  tk.StringVar(),
            "months":       tk.StringVar(),
            "unit_price":   tk.StringVar(),
            "_status":      "pending",
            "_widgets":     {},
        }
        self._rows.append(row_data)
        self._render_row(idx)
        self._update_run_btn()

    def _render_row(self, idx: int):
        row_data = self._rows[idx]
        for w in row_data.get("_widgets", {}).values():
            try:
                w.destroy()
            except Exception:
                pass
        row_data["_widgets"] = {}

        bg = T.BG_SURFACE if idx % 2 == 0 else T.BG_MUTED
        frame = ctk.CTkFrame(self._table_body, fg_color=bg, corner_radius=0)
        frame.pack(fill="x", pady=0)
        row_data["_frame"] = frame

        # ── Row 0: compact fields ─────────────────────────────────────────
        frame.grid_rowconfigure(0, weight=0)
        frame.grid_rowconfigure(1, weight=0)
        for ci, (_, w, _e) in enumerate(COLUMNS):
            frame.grid_columnconfigure(ci, minsize=w)

        # # label
        ctk.CTkLabel(
            frame, text=str(idx + 1).zfill(2), width=COLUMNS[0][1],
            anchor="center",
            font=ctk.CTkFont(family=T.FONT_MONO, size=11),
            text_color=T.TEXT4,
        ).grid(row=0, column=0, padx=(10, 0), pady=(10, 2), sticky="n")

        # Editable fields
        for key, col in _FIELD_COLS:
            is_mono = key in ("internal_id", "receiver_trn", "months", "unit_price")
            anchor  = "e" if key == "unit_price" else "w"
            entry = ctk.CTkEntry(
                frame, textvariable=row_data[key],
                width=COLUMNS[col][1] - 8,
                font=ctk.CTkFont(family=T.FONT_MONO if is_mono else T.FONT_MAIN, size=12),
                fg_color=T.BG_SURFACE, border_color=T.BORDER_SOFT,
                text_color=T.TEXT, height=32, corner_radius=T.RADIUS_XS,
                justify="right" if key == "unit_price" else "left",
            )
            entry.grid(row=0, column=col, padx=(8, 0), pady=(8, 2))
            row_data["_widgets"][key] = entry

            def _on_field_change(*_, _rd=row_data, _k=key):
                w2 = _rd["_widgets"].get(_k)
                if isinstance(w2, ctk.CTkEntry):
                    w2.configure(border_color=T.BORDER_SOFT)
                self._update_run_btn()

            row_data[key].trace_add("write", _on_field_change)

        # Status pill
        status = row_data["_status"]
        bg_p, fg_p = _pill_colors(status)
        pill_frame = ctk.CTkFrame(frame, fg_color=bg_p, corner_radius=99)
        pill_frame.grid(row=0, column=STATUS_COL, padx=(8, 0), pady=(10, 2), sticky="w")
        pill_lbl = ctk.CTkLabel(
            pill_frame, text=_status_text(status),
            text_color=fg_p, fg_color=bg_p,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11, weight="bold"),
        )
        pill_lbl.pack(padx=9, pady=3)
        row_data["_widgets"]["_status_frame"] = pill_frame
        row_data["_widgets"]["_status_lbl"]   = pill_lbl

        # Action button
        self._render_action(idx)

        # ── Row 1: description (full width) ───────────────────────────────
        desc_outer = ctk.CTkFrame(frame, fg_color="transparent")
        desc_outer.grid(row=1, column=0, columnspan=7, sticky="ew",
                        padx=(44, 14), pady=(0, 8))

        ctk.CTkLabel(
            desc_outer, text="DESCRIPTION",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=9, weight="bold"),
            text_color=T.TEXT4,
        ).pack(anchor="w", padx=4)

        desc_entry = ctk.CTkEntry(
            desc_outer, textvariable=row_data["description"],
            placeholder_text="Description — يدعم العربية تلقائياً",
            fg_color=T.BG_SURFACE, border_color=T.BORDER_SOFT,
            text_color=T.TEXT, height=32, corner_radius=T.RADIUS_XS,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
        )
        desc_entry.pack(fill="x")
        row_data["_widgets"]["description"] = desc_entry

        def _on_desc_change(*_, _rd=row_data):
            w2 = _rd["_widgets"].get("description")
            if isinstance(w2, ctk.CTkEntry):
                w2.configure(border_color=T.BORDER_SOFT)
            self._update_run_btn()

        row_data["description"].trace_add("write", _on_desc_change)

        # Bottom separator
        ctk.CTkFrame(frame, fg_color=T.BORDER_SOFT, height=1, corner_radius=0
                     ).grid(row=2, column=0, columnspan=7, sticky="ew")

    def _render_action(self, idx: int):
        row_data = self._rows[idx]
        status   = row_data["_status"]
        frame    = row_data.get("_frame")
        if not frame:
            return

        old = row_data["_widgets"].get("_action_btn")
        if old:
            try:
                old.destroy()
            except Exception:
                pass

        w = COLUMNS[ACTION_COL][1]
        if status == "pending":
            btn = ctk.CTkButton(
                frame, text="✕", width=w - 4,
                height=28, corner_radius=T.RADIUS_XS,
                fg_color="transparent", hover_color=T.RED_BG,
                border_width=0,
                text_color=T.TEXT3,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=14),
                command=lambda i=idx: self._delete_row(i),
            )
        elif status == "✅ Success":
            pdf_path = row_data.get("_pdf_path", "")
            btn = ctk.CTkButton(
                frame, text="↓", width=w - 4,
                height=28, corner_radius=T.RADIUS_XS,
                fg_color=T.GREEN_BG, hover_color=T.GREEN_H,
                text_color=T.GREEN_INK,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=16, weight="bold"),
                command=lambda p=pdf_path: _open_file(p) if p else None,
            )
        elif status == "❌ Failed":
            sc_path = row_data.get("_screenshot_path", "")
            btn = ctk.CTkButton(
                frame, text="!", width=w - 4,
                height=28, corner_radius=T.RADIUS_XS,
                fg_color=T.AMBER_BG, hover_color=T.AMBER_H,
                text_color=T.AMBER_H,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=15, weight="bold"),
                command=lambda p=sc_path: (
                    _open_file(p) if p
                    else messagebox.showinfo("Error", "No screenshot available.")
                ),
            )
        else:
            btn = ctk.CTkLabel(frame, text="", width=w)

        btn.grid(row=0, column=ACTION_COL, padx=(4, 10), pady=(10, 2), sticky="e")
        row_data["_widgets"]["_action_btn"] = btn

    def _refresh_status_pill(self, idx: int, status: str):
        if idx >= len(self._rows):
            return
        rd    = self._rows[idx]
        pill  = rd["_widgets"].get("_status_frame")
        label = rd["_widgets"].get("_status_lbl")
        if pill and label:
            bg_p, fg_p = _pill_colors(status)
            pill.configure(fg_color=bg_p)
            label.configure(text=_status_text(status), text_color=fg_p, fg_color=bg_p)

    def _delete_row(self, idx: int):
        row_data = self._rows[idx]
        frame = row_data.get("_frame")
        if frame:
            frame.destroy()
        self._rows.pop(idx)
        for w in self._table_body.winfo_children():
            w.destroy()
        remaining = list(self._rows)
        self._rows = []
        for rd in remaining:
            rd["_widgets"] = {}
            rd.pop("_frame", None)
            self._rows.append(rd)
            self._render_row(len(self._rows) - 1)
        self._update_run_btn()

    # ── Stats + Run button ────────────────────────────────────────────────

    def _collect_invoices(self) -> list[dict]:
        result = []
        for rd in self._rows:
            iid = rd["internal_id"].get().strip()
            trn = rd["receiver_trn"].get().strip()
            if iid or trn:
                result.append({
                    "internal_id": iid,
                    "receiver_trn": trn,
                    "description": rd["description"].get().strip(),
                    "months": rd["months"].get().strip() or "1",
                    "unit_price": rd["unit_price"].get().strip() or "0",
                })
        return result

    def _update_run_btn(self):
        self._update_stats()
        n = len(self._collect_invoices())
        if self._running:
            self._run_btn.configure(text="Running…", state="disabled",
                                    fg_color=T.BORDER, text_color=T.TEXT3)
        elif n == 0:
            self._run_btn.configure(text="Run All", state="normal", fg_color=T.BLUE,
                                    text_color="white")
        else:
            self._run_btn.configure(
                text=f"Submit {n} invoice{'s' if n != 1 else ''}",
                state="normal", fg_color=T.BLUE, text_color="white",
            )
        try:
            total = len(self._rows)
            self._queue_count_lbl.configure(
                text=f"  {total} row{'s' if total != 1 else ''}"
            )
        except Exception:
            pass

    def _update_stats(self):
        rows_ready = 0
        pending    = 0
        total_val  = 0.0
        for rd in self._rows:
            has = bool(rd["internal_id"].get().strip() or rd["receiver_trn"].get().strip())
            if has:
                rows_ready += 1
                if rd["_status"] == "pending":
                    pending += 1
                try:
                    price  = float(rd["unit_price"].get() or 0)
                    months = int(rd["months"].get() or 1)
                    total_val += price * months
                except (ValueError, TypeError):
                    pass
        try:
            self._stat_rows_var.set(str(rows_ready))
            self._stat_pend_var.set(str(pending))
            self._stat_val_var.set(f"{total_val:,.2f}")
        except Exception:
            pass

    # ── Validation ────────────────────────────────────────────────────────

    def _validate_rows(self) -> list[str]:
        _LABELS = {
            "internal_id":  "Internal ID",
            "receiver_trn": "Receiver TRN",
            "description":  "Description",
            "months":       "Months",
            "unit_price":   "Unit Price",
        }
        for rd in self._rows:
            for k, w in rd["_widgets"].items():
                if isinstance(w, ctk.CTkEntry):
                    w.configure(border_color=T.BORDER_SOFT)

        errors: list[str] = []
        for i, rd in enumerate(self._rows):
            vals = {k: rd[k].get().strip() for k in _LABELS}
            if not any(vals.values()):
                continue

            row_num = i + 1
            for key, label in _LABELS.items():
                if not vals[key]:
                    errors.append(f"Row {row_num}: {label} is required.")
                    w2 = rd["_widgets"].get(key)
                    if isinstance(w2, ctk.CTkEntry):
                        w2.configure(border_color=T.RED)

            if vals["receiver_trn"] and not vals["receiver_trn"].isdigit():
                errors.append(f"Row {row_num}: Receiver TRN must contain numbers only.")
                w2 = rd["_widgets"].get("receiver_trn")
                if isinstance(w2, ctk.CTkEntry):
                    w2.configure(border_color=T.RED)

            if vals["months"]:
                if not vals["months"].isdigit() or int(vals["months"]) < 1:
                    errors.append(f"Row {row_num}: Months must be a positive whole number.")
                    w2 = rd["_widgets"].get("months")
                    if isinstance(w2, ctk.CTkEntry):
                        w2.configure(border_color=T.RED)

            if vals["unit_price"]:
                try:
                    if float(vals["unit_price"]) <= 0:
                        raise ValueError
                except ValueError:
                    errors.append(f"Row {row_num}: Unit Price must be a positive number.")
                    w2 = rd["_widgets"].get("unit_price")
                    if isinstance(w2, ctk.CTkEntry):
                        w2.configure(border_color=T.RED)

        return errors

    # ── Run All ───────────────────────────────────────────────────────────

    def _run_all(self):
        invoices = self._collect_invoices()
        if not invoices:
            messagebox.showwarning("No Invoices",
                                   "Please add at least one invoice before running.")
            return

        errors = self._validate_rows()
        if errors:
            messagebox.showerror(
                "Validation Error",
                "Please fix the following issues before running:\n\n"
                + "\n".join(f"  • {e}" for e in errors),
            )
            return

        pin = self._pin_var.get()
        if not pin:
            messagebox.showwarning("PIN Required",
                                   "Please enter your USB Token PIN before running.")
            return

        self._running = True
        self._update_run_btn()
        self._log_append("─" * 60)

        filled_row_indices = [
            i for i, rd in enumerate(self._rows)
            if rd["internal_id"].get().strip() or rd["receiver_trn"].get().strip()
        ]

        def log_cb(msg):
            self._log_queue.put(("log", msg))

        def status_cb(inv_idx, status, extra):
            row_idx = (
                filled_row_indices[inv_idx]
                if inv_idx < len(filled_row_indices)
                else inv_idx
            )
            self._log_queue.put(("status", row_idx, status, extra))

        def done_cb():
            self._log_queue.put(("done",))

        InvoiceSubmitter(
            invoices=invoices,
            pin=pin,
            taxpayer_key=self._taxpayer_key,
            log_cb=log_cb,
            status_cb=status_cb,
            done_cb=done_cb,
        ).start()

    # ── Log polling ───────────────────────────────────────────────────────

    def _poll_log(self):
        try:
            while True:
                item = self._log_queue.get_nowait()
                kind = item[0]
                if kind == "log":
                    self._log_append(item[1])
                elif kind == "status":
                    _, row_idx, status, extra = item
                    self._update_row_status(row_idx, status, extra)
                elif kind == "done":
                    self._running = False
                    self._update_run_btn()
                    try:
                        self.master.master.refresh_history()
                    except Exception:
                        pass
        except queue.Empty:
            pass
        self.after(100, self._poll_log)

    def _log_append(self, msg: str):
        self._log_box.configure(state="normal")
        self._log_box.insert("end", msg + "\n")
        self._log_box.see("end")
        self._log_box.configure(state="disabled")

    # ── Cross-profile multi-run ───────────────────────────────────────────

    def collect_all_pending_by_profile(self):
        pending: dict[str, list[dict]] = {}
        index_maps: dict[str, list[int]] = {}

        cur_inv, cur_idx = [], []
        for i, rd in enumerate(self._rows):
            if rd["_status"] != "pending":
                continue
            iid = rd["internal_id"].get().strip()
            trn = rd["receiver_trn"].get().strip()
            if iid or trn:
                cur_inv.append({
                    "internal_id": iid, "receiver_trn": trn,
                    "description": rd["description"].get().strip(),
                    "months": rd["months"].get().strip() or "1",
                    "unit_price": rd["unit_price"].get().strip() or "0",
                })
                cur_idx.append(i)
        if cur_inv:
            pending[self._taxpayer_key] = cur_inv
            index_maps[self._taxpayer_key] = cur_idx

        for key, snapshot in self._saved_queues.items():
            if key == self._taxpayer_key:
                continue
            inv_list, idx_list = [], []
            for i, row in enumerate(snapshot):
                if row["_status"] != "pending":
                    continue
                iid = row["internal_id"].strip()
                trn = row["receiver_trn"].strip()
                if iid or trn:
                    inv_list.append({
                        "internal_id": iid, "receiver_trn": trn,
                        "description": row["description"].strip(),
                        "months": row["months"].strip() or "1",
                        "unit_price": row["unit_price"].strip() or "0",
                    })
                    idx_list.append(i)
            if inv_list:
                pending[key] = inv_list
                index_maps[key] = idx_list

        return pending, index_maps

    def apply_external_run_result(self, taxpayer_key, inv_idx, status, extra, index_map):
        if taxpayer_key == self._taxpayer_key:
            row_idx = index_map[inv_idx] if inv_idx < len(index_map) else inv_idx
            self._log_queue.put(("status", row_idx, status, extra))
        else:
            snap = self._saved_queues.get(taxpayer_key)
            if snap and inv_idx < len(index_map):
                snap_idx = index_map[inv_idx]
                if snap_idx < len(snap):
                    row = snap[snap_idx]
                    row["_status"] = status
                    if status == "✅ Success":
                        row["_pdf_path"] = extra
                    elif status == "❌ Failed":
                        row["_screenshot_path"] = extra

    def _update_row_status(self, row_idx: int, status: str, extra: str):
        if row_idx >= len(self._rows):
            return
        rd = self._rows[row_idx]
        rd["_status"] = status
        if status == "✅ Success":
            rd["_pdf_path"] = extra
        elif status == "❌ Failed":
            rd["_screenshot_path"] = extra
        self._refresh_status_pill(row_idx, status)
        self._render_action(row_idx)
