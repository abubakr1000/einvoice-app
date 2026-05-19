import os
import queue
import subprocess
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

from automation.submitter import InvoiceSubmitter
from automation.taxpayers import TAXPAYERS
from ui import theme as T

COLUMNS = [
    ("#",            42,  False),
    ("Internal ID", 114,  True),
    ("Receiver TRN",124,  True),
    ("Description", 224,  True),
    ("Months",       68,  True),
    ("Unit Price",  112,  True),
    ("Status",      104,  False),
    ("Action",       96,  False),
]
STATUS_COL = 6
ACTION_COL = 7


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
                    lbl = rd["_widgets"].get("_status_lbl")
                    if lbl:
                        lbl.configure(text=_status_text(data["_status"]),
                                      text_color=_status_color(data["_status"]))
        else:
            self._add_row()

        self._update_run_btn()

    # ── Build ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # ── PIN card ──────────────────────────────────────────────────────
        pin_card = ctk.CTkFrame(
            self, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        pin_card.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 10))

        pin_inner = ctk.CTkFrame(pin_card, fg_color="transparent")
        pin_inner.pack(side="left", padx=20, pady=14)

        ctk.CTkLabel(
            pin_inner, text="USB Token PIN",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            text_color=T.TEXT,
        ).pack(side="left", padx=(0, 14))

        self._pin_var = tk.StringVar()
        self._pin_entry = ctk.CTkEntry(
            pin_inner, textvariable=self._pin_var,
            show="●", width=210,
            placeholder_text="Enter PIN...",
            fg_color=T.BG_CARD_ALT,
            border_color=T.BORDER,
            text_color=T.TEXT,
            font=ctk.CTkFont(family=T.FONT_MONO, size=12),
        )
        self._pin_entry.pack(side="left")

        ctk.CTkLabel(
            pin_card,
            text="Used for all invoices in this session",
            text_color=T.TEXT3,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
        ).pack(side="left", padx=(8, 20))

        # ── Table card ────────────────────────────────────────────────────
        table_card = ctk.CTkFrame(
            self, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        table_card.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 10))
        table_card.grid_rowconfigure(2, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

        # Table section label row
        lbl_row = ctk.CTkFrame(table_card, fg_color="transparent")
        lbl_row.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 6))

        ctk.CTkLabel(
            lbl_row, text="Invoice Queue",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            text_color=T.TEXT,
        ).pack(side="left")

        self._queue_count_lbl = ctk.CTkLabel(
            lbl_row, text="",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
            text_color=T.TEXT3,
        )
        self._queue_count_lbl.pack(side="left", padx=(8, 0))

        # Table column header
        hdr = ctk.CTkFrame(table_card, fg_color=T.BG_HEADER, corner_radius=0)
        hdr.grid(row=1, column=0, sticky="ew")
        for i, (label, w, _) in enumerate(COLUMNS):
            ctk.CTkLabel(
                hdr, text=label, width=w,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11, weight="bold"),
                text_color=T.BLUE, anchor="w",
            ).grid(row=0, column=i, padx=(8, 0), pady=8)

        # Table body
        self._table_body = ctk.CTkScrollableFrame(
            table_card, fg_color="transparent",
            scrollbar_button_color=T.BORDER,
            scrollbar_button_hover_color=T.BLUE,
        )
        self._table_body.grid(row=2, column=0, sticky="nsew")

        # ── Controls bar ──────────────────────────────────────────────────
        ctrl = ctk.CTkFrame(self, fg_color="transparent")
        ctrl.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 10))

        self._add_btn = ctk.CTkButton(
            ctrl, text="+ Add Row",
            width=110, height=36, corner_radius=T.RADIUS_SM,
            fg_color=T.BG_SURFACE, hover_color=T.BLUE_PALE,
            border_width=1, border_color=T.BORDER,
            text_color=T.TEXT2,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            command=self._add_row,
        )
        self._add_btn.pack(side="left", padx=(0, 10))

        self._run_btn = ctk.CTkButton(
            ctrl, text="Run All",
            height=36, width=220, corner_radius=T.RADIUS_SM,
            fg_color=T.BLUE, hover_color=T.BLUE_H,
            text_color="white",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            command=self._run_all,
        )
        self._run_btn.pack(side="left")

        # ── Log panel ─────────────────────────────────────────────────────
        log_card = ctk.CTkFrame(
            self, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        log_card.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 20))
        log_card.grid_columnconfigure(0, weight=1)

        log_hdr = ctk.CTkFrame(log_card, fg_color="transparent")
        log_hdr.grid(row=0, column=0, sticky="ew", padx=16, pady=(10, 0))

        ctk.CTkLabel(
            log_hdr, text="Activity Log",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12, weight="bold"),
            text_color=T.TEXT2,
        ).pack(side="left")

        self._log_box = ctk.CTkTextbox(
            log_card, height=130,
            font=ctk.CTkFont(family=T.FONT_MONO, size=11),
            fg_color=T.BG_CARD_ALT,
            text_color=T.TEXT,
            border_width=0,
            state="disabled",
        )
        self._log_box.grid(row=1, column=0, sticky="ew", padx=12, pady=(6, 12))

        self._add_row()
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

        bg = T.BG_CARD if idx % 2 == 0 else T.BG_CARD_ALT
        frame = ctk.CTkFrame(self._table_body, fg_color=bg, corner_radius=0)
        frame.pack(fill="x", pady=0)
        row_data["_frame"] = frame

        ctk.CTkLabel(
            frame, text=str(idx + 1), width=COLUMNS[0][1],
            anchor="center",
            font=ctk.CTkFont(family=T.FONT_MONO, size=11),
            text_color=T.TEXT3,
        ).grid(row=0, column=0, padx=(6, 0), pady=6)

        editable_keys = ["internal_id", "receiver_trn", "description", "months", "unit_price"]
        for col_idx, key in enumerate(editable_keys, start=1):
            _, w, _ = COLUMNS[col_idx]
            entry = ctk.CTkEntry(
                frame, textvariable=row_data[key], width=w - 8,
                font=ctk.CTkFont(family=T.FONT_MONO, size=11),
                fg_color=T.BG_SURFACE,
                border_color=T.BORDER,
                text_color=T.TEXT,
                height=30, corner_radius=T.RADIUS_SM,
            )
            entry.grid(row=0, column=col_idx, padx=(6, 0), pady=6)
            row_data["_widgets"][key] = entry

            def _on_field_change(*_, _rd=row_data, _k=key):
                w = _rd["_widgets"].get(_k)
                if isinstance(w, ctk.CTkEntry):
                    w.configure(border_color=T.BORDER)
                self._update_run_btn()

            row_data[key].trace_add("write", _on_field_change)

        status_lbl = ctk.CTkLabel(
            frame, text="", width=COLUMNS[STATUS_COL][1], anchor="w",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
            text_color=T.TEXT_AMBER,
        )
        status_lbl.grid(row=0, column=STATUS_COL, padx=(8, 0), pady=6, sticky="w")
        row_data["_widgets"]["_status_lbl"] = status_lbl

        self._render_action(idx)

    def _render_action(self, idx: int):
        row_data = self._rows[idx]
        status = row_data["_status"]
        frame = row_data.get("_frame")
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
                frame, text="Delete", width=w - 10,
                height=28, corner_radius=T.RADIUS_SM,
                fg_color=T.RED_BG, hover_color=T.RED_H,
                text_color=T.RED,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                command=lambda i=idx: self._delete_row(i),
            )
        elif status == "✅ Success":
            pdf_path = row_data.get("_pdf_path", "")
            btn = ctk.CTkButton(
                frame, text="Open PDF", width=w - 10,
                height=28, corner_radius=T.RADIUS_SM,
                fg_color=T.GREEN_BG, hover_color=T.GREEN_H,
                text_color=T.GREEN,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                command=lambda p=pdf_path: _open_file(p) if p else None,
            )
        elif status == "❌ Failed":
            sc_path = row_data.get("_screenshot_path", "")
            btn = ctk.CTkButton(
                frame, text="View Error", width=w - 10,
                height=28, corner_radius=T.RADIUS_SM,
                fg_color=T.AMBER_BG, hover_color=T.AMBER,
                text_color=T.AMBER,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                command=lambda p=sc_path: (
                    _open_file(p) if p
                    else messagebox.showinfo("Error", "No screenshot available.")
                ),
            )
        else:
            btn = ctk.CTkLabel(frame, text="", width=w)

        btn.grid(row=0, column=ACTION_COL, padx=(6, 8), pady=6)
        row_data["_widgets"]["_action_btn"] = btn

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

    # ── Run All ───────────────────────────────────────────────────────────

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
        n = len(self._collect_invoices())
        if self._running:
            self._run_btn.configure(text="Running...", state="disabled",
                                    fg_color=T.BORDER)
        elif n == 0:
            self._run_btn.configure(text="Run All", state="normal",
                                    fg_color=T.BLUE)
        else:
            self._run_btn.configure(
                text=f"Run All  ({n} invoice{'s' if n != 1 else ''})",
                state="normal", fg_color=T.BLUE,
            )
        try:
            total = len(self._rows)
            self._queue_count_lbl.configure(
                text=f"{total} row{'s' if total != 1 else ''}"
            )
        except Exception:
            pass

    def _validate_rows(self) -> list[str]:
        """Validate all non-empty rows. Highlights invalid fields red. Returns error messages."""
        _LABELS = {
            "internal_id":  "Internal ID",
            "receiver_trn": "Receiver TRN",
            "description":  "Description",
            "months":       "Months",
            "unit_price":   "Unit Price",
        }
        # Reset all entry borders first
        for rd in self._rows:
            for k, w in rd["_widgets"].items():
                if isinstance(w, ctk.CTkEntry):
                    w.configure(border_color=T.BORDER)

        errors: list[str] = []
        for i, rd in enumerate(self._rows):
            vals = {k: rd[k].get().strip() for k in _LABELS}
            if not any(vals.values()):
                continue  # completely empty row — skip

            row_num = i + 1

            # All 5 fields required
            for key, label in _LABELS.items():
                if not vals[key]:
                    errors.append(f"Row {row_num}: {label} is required.")
                    w = rd["_widgets"].get(key)
                    if isinstance(w, ctk.CTkEntry):
                        w.configure(border_color=T.RED)

            # Receiver TRN — digits only
            if vals["receiver_trn"] and not vals["receiver_trn"].isdigit():
                errors.append(f"Row {row_num}: Receiver TRN must contain numbers only.")
                w = rd["_widgets"].get("receiver_trn")
                if isinstance(w, ctk.CTkEntry):
                    w.configure(border_color=T.RED)

            # Months — positive whole number
            if vals["months"]:
                if not vals["months"].isdigit() or int(vals["months"]) < 1:
                    errors.append(f"Row {row_num}: Months must be a positive whole number.")
                    w = rd["_widgets"].get("months")
                    if isinstance(w, ctk.CTkEntry):
                        w.configure(border_color=T.RED)

            # Unit Price — positive number
            if vals["unit_price"]:
                try:
                    if float(vals["unit_price"]) <= 0:
                        raise ValueError
                except ValueError:
                    errors.append(f"Row {row_num}: Unit Price must be a positive number.")
                    w = rd["_widgets"].get("unit_price")
                    if isinstance(w, ctk.CTkEntry):
                        w.configure(border_color=T.RED)

        return errors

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

    # ── Cross-profile multi-run ────────────────────────────────────────────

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
        lbl = rd["_widgets"].get("_status_lbl")
        if lbl:
            lbl.configure(text=_status_text(status),
                          text_color=_status_color(status))
        self._render_action(row_idx)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _status_text(status: str) -> str:
    return {
        "pending":       "Pending",
        "✅ Success":    "Success",
        "❌ Failed":     "Failed",
        "⏳ Running...": "Running...",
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
