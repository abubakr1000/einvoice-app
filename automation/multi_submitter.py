import os
import time
import random
import string
import threading
from datetime import datetime
from typing import Callable

from automation.browser import BrowserManager, is_chrome_running, load_config
from automation.taxpayers import TAXPAYERS, pdf_subdir
from automation.submitter import MOCK_MODE, _InvoiceSession, _LoginError, _random_id
from database.db import save_submission


class MultiProfileSubmitter:
    """
    Runs pending invoices for multiple taxpayer profiles sequentially
    in a single browser session (one login, one USB token).

    profiles: list of {"taxpayer_key": str, "invoices": list[dict]}
    Callbacks:
        log_cb(msg)
        profile_start_cb(taxpayer_key)
        profile_status_cb(taxpayer_key, inv_idx, status, extra)
        profile_done_cb(taxpayer_key)
        all_done_cb()
    """

    def __init__(
        self,
        profiles: list[dict],
        pin: str,
        log_cb: Callable[[str], None],
        profile_start_cb: Callable[[str], None],
        profile_status_cb: Callable[[str, int, str, str], None],
        profile_done_cb: Callable[[str], None],
        all_done_cb: Callable[[], None],
    ):
        self.profiles = profiles
        self.pin = pin
        self._log_cb = log_cb
        self._profile_start = profile_start_cb
        self._profile_status = profile_status_cb
        self._profile_done = profile_done_cb
        self._all_done = all_done_cb

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _ts(self):
        return datetime.now().strftime("%H:%M:%S")

    def _log(self, msg: str):
        self._log_cb(f"[{self._ts()}] {msg}")

    def _run(self):
        try:
            if MOCK_MODE:
                self._run_mock()
            else:
                self._run_real()
        except Exception as e:
            self._log(f"❌ Unexpected error: {e}")
        finally:
            self._all_done()

    # ── MOCK ───────────────────────────────────────────────────────────────

    def _run_mock(self):
        total_inv = sum(len(p["invoices"]) for p in self.profiles)
        self._log(
            f"🧪 MOCK MODE — {len(self.profiles)} profiles, {total_inv} invoices total"
        )

        cfg = load_config()
        base_dir = cfg.get("pdf_save_path", "D:\\eInvoices")

        for profile in self.profiles:
            key = profile["taxpayer_key"]
            invoices = profile["invoices"]
            english = TAXPAYERS[key]["english"]
            arabic = TAXPAYERS[key]["arabic"]
            pdf_dir = pdf_subdir(base_dir, key)

            self._log(f"\n{'─' * 50}")
            self._log(f"Starting profile: {english}")
            self._profile_start(key)

            time.sleep(0.4)
            self._log(f"Selecting taxpayer: {arabic}...")
            time.sleep(0.5)
            self._log(f"✔ Taxpayer active: {arabic}")

            for idx, inv in enumerate(invoices):
                iid = inv.get("internal_id", f"INV-{idx + 1}")
                self._log(f"Starting invoice: {iid}")
                self._profile_status(key, idx, "⏳ Running...", "")

                for step in [
                    "Navigating to portal...",
                    "Filling basic information...",
                    f"Searching for receiver TRN: {inv.get('receiver_trn', '')}...",
                    "Receiver found.",
                    "Adding line item...",
                    "Signing with USB token...",
                ]:
                    time.sleep(0.7)
                    self._log(step)

                uuid = "MOCK_UUID_" + _random_id(10)
                pdf_name = f"MOCK_{iid}.pdf"
                pdf_path = os.path.join(pdf_dir, pdf_name)
                try:
                    with open(pdf_path, "wb") as f:
                        f.write(b"%PDF-1.4 mock\n")
                except Exception:
                    pdf_path = ""

                self._log(f"✅ Success! UUID: {uuid}")
                self._log(f"📄 PDF saved: {pdf_path}")
                self._profile_status(key, idx, "✅ Success", pdf_path)

                try:
                    months = float(inv.get("months", 1))
                    unit_price = float(inv.get("unit_price", 0))
                except ValueError:
                    months, unit_price = 1.0, 0.0

                save_submission({
                    "date_submitted": datetime.now().isoformat(sep=" ", timespec="seconds"),
                    "taxpayer": key,
                    "internal_id": iid,
                    "receiver_trn": inv.get("receiver_trn", ""),
                    "description": inv.get("description", ""),
                    "months": months,
                    "unit_price": unit_price,
                    "total_amount": months * unit_price,
                    "status": "success",
                    "eta_uuid": uuid,
                    "pdf_path": pdf_path,
                    "error_screenshot_path": None,
                    "error_message": None,
                })
                time.sleep(0.3)

            self._profile_done(key)

        self._log(f"\n{'─' * 50}")
        self._log("✔ All profiles processed.")

    # ── REAL ───────────────────────────────────────────────────────────────

    def _run_real(self):
        if is_chrome_running():
            self._log(
                "⚠️ Please close Chrome before running. "
                "Chrome must be closed for the automation to use your session."
            )
            for profile in self.profiles:
                key = profile["taxpayer_key"]
                self._profile_start(key)
                for idx in range(len(profile["invoices"])):
                    self._profile_status(key, idx, "❌ Failed", "")
                self._profile_done(key)
            return

        cfg = load_config()
        user_data_dir = cfg.get("chrome_profile_path", "")
        headless = cfg.get("headless", False)
        base_dir = cfg.get("pdf_save_path", "D:\\eInvoices")

        manager = BrowserManager()
        try:
            ctx = manager.launch(headless=headless, user_data_dir=user_data_dir)
            page = ctx.new_page()

            session = _InvoiceSession(page, ctx, self._log, self.pin)
            session.login_if_needed()

            for profile in self.profiles:
                key = profile["taxpayer_key"]
                invoices = profile["invoices"]
                english = TAXPAYERS[key]["english"]
                arabic = TAXPAYERS[key]["arabic"]
                pdf_dir = pdf_subdir(base_dir, key)

                self._log(f"\n{'─' * 50}")
                self._log(f"Switching to profile: {english}")
                self._profile_start(key)

                session.select_taxpayer(arabic)
                self._log(f"✔ Taxpayer active: {arabic}")

                issuer_name = arabic
                try:
                    issuer_name = page.locator(
                        ".user-name, .issuer-name, [data-testid='user-name']"
                    ).first.inner_text(timeout=3000).strip()
                except Exception:
                    pass

                for idx, inv in enumerate(invoices):
                    iid = inv.get("internal_id", f"INV-{idx + 1}")
                    self._log(f"Starting invoice: {iid}")
                    self._profile_status(key, idx, "⏳ Running...", "")
                    try:
                        uuid, pdf_path = session.submit_invoice(
                            inv, iid, pdf_dir, issuer_name
                        )
                        self._log(f"📄 PDF saved: {pdf_path}")
                        self._profile_status(key, idx, "✅ Success", pdf_path)
                        try:
                            months = float(inv.get("months", 1))
                            unit_price = float(inv.get("unit_price", 0))
                        except ValueError:
                            months, unit_price = 1.0, 0.0
                        save_submission({
                            "date_submitted": datetime.now().isoformat(
                                sep=" ", timespec="seconds"
                            ),
                            "taxpayer": key,
                            "internal_id": iid,
                            "receiver_trn": inv.get("receiver_trn", ""),
                            "description": inv.get("description", ""),
                            "months": months,
                            "unit_price": unit_price,
                            "total_amount": months * unit_price,
                            "status": "success",
                            "eta_uuid": uuid,
                            "pdf_path": pdf_path,
                            "error_screenshot_path": None,
                            "error_message": None,
                        })
                    except _LoginError as e:
                        self._log(str(e))
                        for j in range(idx, len(invoices)):
                            self._profile_status(key, j, "❌ Failed", "")
                        break
                    except Exception as e:
                        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                        sc_path = os.path.join(pdf_dir, f"ERROR_{iid}_{ts}.png")
                        try:
                            page.screenshot(path=sc_path)
                        except Exception:
                            sc_path = ""
                        self._log(f"❌ Error on {iid}: {e}")
                        self._profile_status(key, idx, "❌ Failed", sc_path)
                        try:
                            months = float(inv.get("months", 1))
                            unit_price = float(inv.get("unit_price", 0))
                        except ValueError:
                            months, unit_price = 1.0, 0.0
                        save_submission({
                            "date_submitted": datetime.now().isoformat(
                                sep=" ", timespec="seconds"
                            ),
                            "taxpayer": key,
                            "internal_id": iid,
                            "receiver_trn": inv.get("receiver_trn", ""),
                            "description": inv.get("description", ""),
                            "months": months,
                            "unit_price": unit_price,
                            "total_amount": months * unit_price,
                            "status": "failed",
                            "eta_uuid": None,
                            "pdf_path": None,
                            "error_screenshot_path": sc_path or None,
                            "error_message": str(e),
                        })

                self._profile_done(key)

        finally:
            manager.close()

        self._log(f"\n{'─' * 50}")
        self._log("✔ All profiles processed.")
