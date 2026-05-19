import queue
import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox

from automation.taxpayers import TAXPAYERS
from ui import theme as T


class RunAllDialog(ctk.CTkToplevel):
    def __init__(self, parent, sub_tab):
        super().__init__(parent)
        self.configure(fg_color=T.BG_WINDOW)
        self._sub_tab = sub_tab
        self._queue: queue.Queue = queue.Queue()
        self._running = False

        self._pending, self._index_maps = sub_tab.collect_all_pending_by_profile()

        if not self._pending:
            self.withdraw()
            messagebox.showinfo(
                "Nothing to Run",
                "No profiles have pending invoices.\n\n"
                "Add invoices to one or more profiles, then try again.",
                parent=parent,
            )
            self.destroy()
            return

        total_invoices = sum(len(v) for v in self._pending.values())
        total_profiles = len(self._pending)

        self._done_counts: dict[str, int] = {k: 0 for k in self._pending}
        self._total_counts: dict[str, int] = {k: len(v) for k, v in self._pending.items()}

        self.title("Run All Profiles")
        self.resizable(False, False)
        self.grab_set()
        self.focus_force()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._progress_rows: dict[str, dict] = {}
        self._build_ui(total_profiles, total_invoices)
        self._center(parent)
        self._poll()

    # ── Build ─────────────────────────────────────────────────────────────

    def _build_ui(self, total_profiles, total_invoices):
        inv_word  = "invoice"  if total_invoices == 1 else "invoices"
        prof_word = "profile"  if total_profiles == 1 else "profiles"

        card = ctk.CTkFrame(
            self, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        card.pack(padx=20, pady=20, fill="both", expand=True)

        # Header band
        hdr = ctk.CTkFrame(card, fg_color=T.BLUE, corner_radius=T.RADIUS, height=60)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        ctk.CTkLabel(
            hdr, text="Run All Profiles",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=16, weight="bold"),
            text_color="white",
        ).pack(side="left", padx=20)

        ctk.CTkLabel(
            hdr,
            text=f"{total_profiles} {prof_word}  ·  {total_invoices} {inv_word}",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            text_color="#BFDBFE",
        ).pack(side="left")

        # Profiles section
        ctk.CTkLabel(
            card, text="PROFILES READY TO RUN",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color=T.TEXT3, anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 6))

        list_frame = ctk.CTkFrame(
            card, fg_color=T.BG_CARD_ALT, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        list_frame.pack(fill="x", padx=16, pady=(0, 14))

        n = len(self._pending)
        for i, (key, invoices) in enumerate(self._pending.items()):
            english = TAXPAYERS[key]["english"]
            count   = len(invoices)
            top_pad = 12 if i == 0 else 4
            bot_pad = 12 if i == n - 1 else 4

            row_f = ctk.CTkFrame(list_frame, fg_color="transparent")
            row_f.pack(fill="x", padx=14, pady=(top_pad, bot_pad))

            dot_var = tk.StringVar(value="•")
            ctk.CTkLabel(row_f, textvariable=dot_var, width=18,
                         font=ctk.CTkFont(size=14), text_color=T.TEXT3,
                         ).pack(side="left")

            ctk.CTkLabel(row_f, text=english, width=210,
                         font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
                         text_color=T.TEXT, anchor="w",
                         ).pack(side="left", padx=(6, 0))

            state_var = tk.StringVar(value="Waiting")
            ctk.CTkLabel(row_f, textvariable=state_var, width=90,
                         font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                         text_color=T.TEXT3, anchor="e",
                         ).pack(side="right")

            inv_label = f"{count} {'invoice' if count == 1 else 'invoices'}"
            count_var = tk.StringVar(value=inv_label)
            ctk.CTkLabel(row_f, textvariable=count_var, width=90,
                         font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
                         text_color=T.TEXT2, anchor="e",
                         ).pack(side="right", padx=(0, 6))

            self._progress_rows[key] = {
                "dot_var": dot_var, "count_var": count_var, "state_var": state_var
            }

        # PIN card
        pin_card = ctk.CTkFrame(
            card, fg_color=T.BG_CARD_ALT, corner_radius=T.RADIUS,
            border_width=1, border_color=T.BORDER,
        )
        pin_card.pack(fill="x", padx=16, pady=(0, 14))

        pin_inner = ctk.CTkFrame(pin_card, fg_color="transparent")
        pin_inner.pack(side="left", padx=16, pady=14)

        ctk.CTkLabel(
            pin_inner, text="USB Token PIN",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            text_color=T.TEXT,
        ).pack(side="left", padx=(0, 12))

        self._pin_var = tk.StringVar()
        ctk.CTkEntry(
            pin_inner, textvariable=self._pin_var,
            show="●", width=230,
            placeholder_text="Enter PIN...",
            fg_color=T.BG_SURFACE,
            border_color=T.BORDER,
            text_color=T.TEXT,
            font=ctk.CTkFont(family=T.FONT_MONO, size=12),
        ).pack(side="left")

        # Run button
        btn_label = f"Run All  —  {total_invoices} {inv_word} across {total_profiles} {prof_word}"
        self._run_btn = ctk.CTkButton(
            card, text=btn_label,
            height=42, corner_radius=T.RADIUS_SM,
            fg_color=T.BLUE, hover_color=T.BLUE_H,
            text_color="white",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            command=self._on_run,
        )
        self._run_btn.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkFrame(card, fg_color=T.BORDER, height=1, corner_radius=0
                     ).pack(fill="x", padx=16, pady=(0, 10))

        # Log
        ctk.CTkLabel(
            card, text="Activity Log",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11, weight="bold"),
            text_color=T.TEXT2, anchor="w",
        ).pack(fill="x", padx=16, pady=(0, 6))

        self._log_box = ctk.CTkTextbox(
            card, height=160,
            font=ctk.CTkFont(family=T.FONT_MONO, size=11),
            fg_color=T.BG_CARD_ALT,
            text_color=T.TEXT,
            border_width=0,
            state="disabled",
        )
        self._log_box.pack(fill="x", padx=16, pady=(0, 14))

        self._close_btn = ctk.CTkButton(
            card, text="Close",
            height=36, corner_radius=T.RADIUS_SM,
            fg_color="transparent",
            border_width=1, border_color=T.BORDER,
            hover_color=T.BLUE_PALE,
            text_color=T.TEXT3,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            command=self._on_close,
        )
        self._close_btn.pack(fill="x", padx=16, pady=(0, 16))

    # ── Actions ───────────────────────────────────────────────────────────

    def _on_run(self):
        pin = self._pin_var.get().strip()
        if not pin:
            messagebox.showwarning("PIN Required",
                                   "Please enter your USB Token PIN.", parent=self)
            return

        errors = _validate_pending(self._pending)
        if errors:
            messagebox.showerror(
                "Validation Error",
                "Please fix the following issues before running:\n\n"
                + "\n".join(f"  • {e}" for e in errors),
                parent=self,
            )
            return

        self._running = True
        self._run_btn.configure(state="disabled", text="Running...",
                                fg_color=T.BORDER, text_color=T.TEXT2)
        self._close_btn.configure(state="disabled")

        profiles = [{"taxpayer_key": k, "invoices": v}
                    for k, v in self._pending.items()]

        from automation.multi_submitter import MultiProfileSubmitter
        MultiProfileSubmitter(
            profiles=profiles,
            pin=pin,
            log_cb=lambda msg: self._queue.put(("log", msg)),
            profile_start_cb=lambda key: self._queue.put(("profile_start", key)),
            profile_status_cb=lambda key, idx, status, extra: self._queue.put(
                ("inv_status", key, idx, status, extra)),
            profile_done_cb=lambda key: self._queue.put(("profile_done", key)),
            all_done_cb=lambda: self._queue.put(("all_done",)),
        ).start()

    def _on_close(self):
        if self._running:
            if not messagebox.askyesno("Still Running",
                                       "Invoices are still being submitted.\n\nClose anyway?",
                                       parent=self):
                return
        self.grab_release()
        self.destroy()

    # ── Queue polling ─────────────────────────────────────────────────────

    def _poll(self):
        try:
            while True:
                item = self._queue.get_nowait()
                kind = item[0]

                if kind == "log":
                    self._log_append(item[1])

                elif kind == "profile_start":
                    row = self._progress_rows.get(item[1])
                    if row:
                        row["dot_var"].set("~")
                        row["state_var"].set("Running...")

                elif kind == "inv_status":
                    _, key, inv_idx, status, extra = item
                    self._sub_tab.apply_external_run_result(
                        key, inv_idx, status, extra, self._index_maps.get(key, []))
                    if status != "⏳ Running...":
                        self._done_counts[key] = self._done_counts.get(key, 0) + 1
                        done  = self._done_counts[key]
                        total = self._total_counts.get(key, 1)
                        row   = self._progress_rows.get(key)
                        if row:
                            row["count_var"].set(f"{done} / {total} done")

                elif kind == "profile_done":
                    key = item[1]
                    row = self._progress_rows.get(key)
                    if row:
                        done  = self._done_counts.get(key, 0)
                        total = self._total_counts.get(key, 1)
                        row["dot_var"].set("ok" if done == total else "!")
                        row["state_var"].set("Done")

                elif kind == "all_done":
                    self._running = False
                    self._run_btn.configure(
                        state="disabled", text="All Done",
                        fg_color=T.GREEN, text_color="white")
                    self._close_btn.configure(state="normal")
                    try:
                        self.master.refresh_history()
                    except Exception:
                        pass

        except queue.Empty:
            pass

        if self.winfo_exists():
            self.after(100, self._poll)

    def _log_append(self, msg: str):
        self._log_box.configure(state="normal")
        self._log_box.insert("end", msg + "\n")
        self._log_box.see("end")
        self._log_box.configure(state="disabled")

    def _center(self, parent):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        px = parent.winfo_x() + (parent.winfo_width()  - w) // 2
        py = parent.winfo_y() + (parent.winfo_height() - h) // 2
        self.geometry(f"{w}x{h}+{px}+{py}")


# ── Module-level validation helper ───────────────────────────────────────────

def _validate_pending(pending: dict) -> list[str]:
    """Validate all invoice dicts across all profiles. Returns a list of error strings."""
    errors: list[str] = []
    _NUMERIC_FIELDS = {"receiver_trn", "months", "unit_price"}
    _ALL_FIELDS = {
        "internal_id":  "Internal ID",
        "receiver_trn": "Receiver TRN",
        "description":  "Description",
        "months":       "Months",
        "unit_price":   "Unit Price",
    }

    for profile_key, invoices in pending.items():
        profile_name = TAXPAYERS.get(profile_key, {}).get("english", profile_key)
        for row_num, inv in enumerate(invoices, start=1):
            # All 5 fields required
            for key, label in _ALL_FIELDS.items():
                if not str(inv.get(key, "")).strip():
                    errors.append(f"{profile_name} — Row {row_num}: {label} is required.")

            # Receiver TRN — digits only
            trn = str(inv.get("receiver_trn", "")).strip()
            if trn and not trn.isdigit():
                errors.append(f"{profile_name} — Row {row_num}: Receiver TRN must contain numbers only.")

            # Months — positive whole number
            months = str(inv.get("months", "")).strip()
            if months:
                if not months.isdigit() or int(months) < 1:
                    errors.append(f"{profile_name} — Row {row_num}: Months must be a positive whole number.")

            # Unit Price — positive number
            price = str(inv.get("unit_price", "")).strip()
            if price:
                try:
                    if float(price) <= 0:
                        raise ValueError
                except ValueError:
                    errors.append(f"{profile_name} — Row {row_num}: Unit Price must be a positive number.")

    return errors
