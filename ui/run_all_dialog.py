import queue
import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox

from automation.taxpayers import TAXPAYERS
from ui import theme as T


def _initials(name: str) -> str:
    return "".join(p[0].upper() for p in name.split()[:2])


class RunAllDialog(ctk.CTkToplevel):
    def __init__(self, parent, sub_tab):
        super().__init__(parent)
        self.configure(fg_color=T.BG_SURFACE)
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

        outer = ctk.CTkFrame(self, fg_color=T.BG_SURFACE, corner_radius=0)
        outer.pack(fill="both", expand=True)

        # ── Header ────────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(outer, fg_color=T.BG_SURFACE, corner_radius=0)
        hdr.pack(fill="x", padx=22, pady=(20, 14))

        hdr_ico = ctk.CTkFrame(
            hdr, width=40, height=40, corner_radius=12,
            fg_color=T.BLUE_50, border_width=1, border_color=T.BLUE_100,
        )
        hdr_ico.pack(side="left")
        hdr_ico.pack_propagate(False)
        ctk.CTkLabel(hdr_ico, text="▶", font=ctk.CTkFont(size=16),
                     text_color=T.BLUE, fg_color=T.BLUE_50
                     ).place(relx=0.5, rely=0.5, anchor="center")

        hdr_txt = ctk.CTkFrame(hdr, fg_color="transparent")
        hdr_txt.pack(side="left", padx=(14, 0))
        ctk.CTkLabel(
            hdr_txt, text="Run all profiles",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=16, weight="bold"),
            text_color=T.TEXT,
        ).pack(anchor="w")
        ctk.CTkLabel(
            hdr_txt,
            text=f"{total_profiles} {prof_word}  ·  {total_invoices} {inv_word} queued for submission.",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12),
            text_color=T.TEXT3,
        ).pack(anchor="w")

        ctk.CTkButton(
            hdr, text="✕", width=30, height=30, corner_radius=T.RADIUS_SM,
            fg_color="transparent", hover_color=T.BG_DEEP,
            text_color=T.TEXT3, font=ctk.CTkFont(size=14),
            command=self._on_close,
        ).pack(side="right", anchor="n")

        ctk.CTkFrame(outer, fg_color=T.BORDER_SOFT, height=1, corner_radius=0
                     ).pack(fill="x")

        # ── Body ──────────────────────────────────────────────────────────
        body = ctk.CTkFrame(outer, fg_color="transparent")
        body.pack(fill="x", padx=22, pady=18)

        # Profiles section label
        ctk.CTkLabel(
            body, text="PROFILES READY",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=10, weight="bold"),
            text_color=T.TEXT3,
        ).pack(anchor="w", pady=(0, 8))

        # Per-profile rows
        for key, invoices in self._pending.items():
            p       = TAXPAYERS[key]
            english = p["english"]
            count   = len(invoices)
            color   = T.AVATAR_COLORS.get(key, T.BLUE)

            row_card = ctk.CTkFrame(
                body, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS_SM,
                border_width=1, border_color=T.BORDER,
            )
            row_card.pack(fill="x", pady=(0, 6))

            row_inner = ctk.CTkFrame(row_card, fg_color="transparent")
            row_inner.pack(fill="x", padx=14, pady=10)

            # Avatar
            ava = ctk.CTkFrame(row_inner, width=34, height=34, corner_radius=17, fg_color=color)
            ava.pack(side="left")
            ava.pack_propagate(False)
            ctk.CTkLabel(
                ava, text=_initials(english), text_color="white", fg_color=color,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=12, weight="bold"),
            ).place(relx=0.5, rely=0.5, anchor="center")

            # Name + meta
            txt = ctk.CTkFrame(row_inner, fg_color="transparent")
            txt.pack(side="left", padx=(12, 0), fill="x", expand=True)
            name_lbl = ctk.CTkLabel(
                txt, text=english,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
                text_color=T.TEXT, anchor="w",
            )
            name_lbl.pack(anchor="w")

            count_var = tk.StringVar(value=f"{count} {'invoice' if count == 1 else 'invoices'} pending")
            ctk.CTkLabel(
                txt, textvariable=count_var,
                font=ctk.CTkFont(family=T.FONT_MONO, size=11),
                text_color=T.TEXT3, anchor="w",
            ).pack(anchor="w")

            # Progress bar + state
            right_col = ctk.CTkFrame(row_inner, fg_color="transparent")
            right_col.pack(side="right", padx=(14, 0))

            state_var = tk.StringVar(value="Waiting")
            state_lbl = ctk.CTkLabel(
                right_col, textvariable=state_var,
                font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
                text_color=T.TEXT3,
            )
            state_lbl.pack(anchor="e")

            pbar = ctk.CTkProgressBar(
                right_col, width=140, height=5,
                fg_color=T.BORDER_SOFT,
                progress_color=T.BLUE,
                corner_radius=99,
            )
            pbar.set(0)
            pbar.pack(anchor="e", pady=(4, 0))

            self._progress_rows[key] = {
                "card":      row_card,
                "count_var": count_var,
                "state_var": state_var,
                "state_lbl": state_lbl,
                "progressbar": pbar,
                "name_lbl":  name_lbl,
            }

        # ── PIN card ──────────────────────────────────────────────────────
        pin_card = ctk.CTkFrame(
            body, fg_color=T.BG_DEEP, corner_radius=T.RADIUS_SM,
            border_width=1, border_color=T.BORDER,
        )
        pin_card.pack(fill="x", pady=(10, 0))

        pin_inner = ctk.CTkFrame(pin_card, fg_color="transparent")
        pin_inner.pack(fill="x", padx=16, pady=14)

        pin_ico = ctk.CTkFrame(
            pin_inner, width=34, height=34, corner_radius=10,
            fg_color=T.BG_SURFACE, border_width=1, border_color=T.BLUE_100,
        )
        pin_ico.pack(side="left")
        pin_ico.pack_propagate(False)
        ctk.CTkLabel(pin_ico, text="🔒", font=ctk.CTkFont(size=15),
                     fg_color=T.BG_SURFACE).place(relx=0.5, rely=0.5, anchor="center")

        pin_txt = ctk.CTkFrame(pin_inner, fg_color="transparent")
        pin_txt.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(
            pin_txt, text="USB Token PIN",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            text_color=T.TEXT,
        ).pack(anchor="w")
        ctk.CTkLabel(
            pin_txt, text="Used across every profile in this run.",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=11),
            text_color=T.TEXT3,
        ).pack(anchor="w")

        pin_entry_row = ctk.CTkFrame(pin_inner, fg_color="transparent")
        pin_entry_row.pack(side="right")

        self._pin_var = tk.StringVar()
        ctk.CTkEntry(
            pin_entry_row, textvariable=self._pin_var,
            show="●", width=200, height=34,
            placeholder_text="Enter PIN…",
            fg_color=T.BG_SURFACE, border_color=T.BORDER,
            text_color=T.TEXT,
            font=ctk.CTkFont(family=T.FONT_MONO, size=12),
        ).pack(side="left")

        ctk.CTkButton(
            pin_entry_row, text="👁", width=34, height=34,
            corner_radius=T.RADIUS_SM,
            fg_color=T.BG_SURFACE, hover_color=T.BLUE_PALE,
            border_width=1, border_color=T.BORDER,
            font=ctk.CTkFont(size=13),
            command=self._toggle_pin,
        ).pack(side="left", padx=(6, 0))

        self._show_pin = False

        # ── Log section ───────────────────────────────────────────────────
        log_wrap = ctk.CTkFrame(
            body, fg_color=T.BG_SURFACE, corner_radius=T.RADIUS_SM,
            border_width=1, border_color=T.BORDER,
        )
        log_wrap.pack(fill="x", pady=(12, 0))

        log_head = ctk.CTkFrame(log_wrap, fg_color="transparent")
        log_head.pack(fill="x", padx=14, pady=(8, 0))

        self._log_led = ctk.CTkFrame(log_head, width=7, height=7, corner_radius=4,
                                     fg_color=T.GREEN)
        self._log_led.pack(side="left")
        self._log_led.pack_propagate(False)

        ctk.CTkLabel(
            log_head, text="  Live activity",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=12, weight="bold"),
            text_color=T.TEXT2,
        ).pack(side="left")

        self._log_box = ctk.CTkTextbox(
            log_wrap, height=150,
            font=ctk.CTkFont(family=T.FONT_MONO, size=11),
            fg_color=T.BG_MUTED, text_color=T.TEXT2,
            border_width=0, state="disabled",
        )
        self._log_box.pack(fill="x", padx=12, pady=(6, 12))

        # ── Footer ────────────────────────────────────────────────────────
        ctk.CTkFrame(outer, fg_color=T.BORDER_SOFT, height=1, corner_radius=0
                     ).pack(fill="x")

        foot = ctk.CTkFrame(outer, fg_color="#FAFBFD", corner_radius=0)
        foot.pack(fill="x", padx=18, pady=12)

        self._close_btn = ctk.CTkButton(
            foot, text="Cancel",
            height=36, width=100, corner_radius=T.RADIUS_SM,
            fg_color="transparent",
            border_width=1, border_color=T.BORDER,
            hover_color=T.BG_DEEP,
            text_color=T.TEXT3,
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13),
            command=self._on_close,
        )
        self._close_btn.pack(side="left")

        btn_label = f"Run All  —  {total_invoices} {inv_word} across {total_profiles} {prof_word}"
        self._run_btn = ctk.CTkButton(
            foot, text=btn_label,
            height=36, corner_radius=T.RADIUS_SM,
            fg_color=T.BLUE, hover_color=T.BLUE_H,
            text_color="white",
            font=ctk.CTkFont(family=T.FONT_MAIN, size=13, weight="bold"),
            command=self._on_run,
        )
        self._run_btn.pack(side="right")

    # ── Actions ───────────────────────────────────────────────────────────

    def _toggle_pin(self):
        self._show_pin = not self._show_pin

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
        self._run_btn.configure(state="disabled", text="Running…",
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
                        row["state_var"].set("Running…")
                        row["state_lbl"].configure(text_color=T.BLUE)
                        row["card"].configure(fg_color=T.BLUE_50, border_color=T.BLUE_200)
                        row["progressbar"].configure(progress_color=T.BLUE)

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
                            try:
                                row["progressbar"].set(done / total)
                            except Exception:
                                pass

                elif kind == "profile_done":
                    key = item[1]
                    row = self._progress_rows.get(key)
                    if row:
                        done  = self._done_counts.get(key, 0)
                        total = self._total_counts.get(key, 1)
                        all_ok = done == total
                        row["state_var"].set("Done ✓" if all_ok else "Partial")
                        row["state_lbl"].configure(
                            text_color=T.GREEN_INK if all_ok else T.AMBER_H)
                        row["card"].configure(
                            fg_color=T.GREEN_BG if all_ok else T.AMBER_BG,
                            border_color="#C6E6D5" if all_ok else T.AMBER_BRD)
                        row["progressbar"].configure(
                            progress_color=T.GREEN if all_ok else T.AMBER)
                        try:
                            row["progressbar"].set(1.0)
                        except Exception:
                            pass

                elif kind == "all_done":
                    self._running = False
                    self._run_btn.configure(
                        state="disabled", text="✓  All submissions complete",
                        fg_color=T.GREEN, text_color="white")
                    self._close_btn.configure(state="normal", text="Close")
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
        self.geometry(f"{max(w, 620)}x{h}+{px}+{py}")


# ── Module-level validation helper ───────────────────────────────────────────

def _validate_pending(pending: dict) -> list[str]:
    errors: list[str] = []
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
            for key, label in _ALL_FIELDS.items():
                if not str(inv.get(key, "")).strip():
                    errors.append(f"{profile_name} — Row {row_num}: {label} is required.")

            trn = str(inv.get("receiver_trn", "")).strip()
            if trn and not trn.isdigit():
                errors.append(f"{profile_name} — Row {row_num}: Receiver TRN must contain numbers only.")

            months = str(inv.get("months", "")).strip()
            if months:
                if not months.isdigit() or int(months) < 1:
                    errors.append(f"{profile_name} — Row {row_num}: Months must be a positive whole number.")

            price = str(inv.get("unit_price", "")).strip()
            if price:
                try:
                    if float(price) <= 0:
                        raise ValueError
                except ValueError:
                    errors.append(f"{profile_name} — Row {row_num}: Unit Price must be a positive number.")

    return errors
