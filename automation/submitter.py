import os
import time
import random
import string
import threading
from datetime import datetime
from typing import Callable

import pyperclip

from automation.browser import BrowserManager, is_chrome_running, load_config
from automation.taxpayers import TAXPAYERS, pdf_subdir
from database.db import save_submission

# ── Toggle this to test the UI without a real portal or USB token ──────────
MOCK_MODE = False
# ──────────────────────────────────────────────────────────────────────────


def _random_id(n=10):
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=n))


class _LoginError(Exception):
    pass


class _InvoiceSession:
    """
    Wraps an open Playwright browser session.
    Shared by InvoiceSubmitter (single profile) and MultiProfileSubmitter (multi-profile).
    """

    def __init__(self, page, ctx, log_fn: Callable[[str], None], pin: str):
        self.page = page
        self.ctx = ctx
        self._log_fn = log_fn
        self.pin = pin

    def _log(self, msg: str):
        self._log_fn(msg)

    # ── Login ───────────────────────────────────────────────────────────────

    def login_if_needed(self):
        from playwright.sync_api import TimeoutError as PwTimeout
        from automation.credentials import ETA_EMAIL, ETA_PASSWORD

        if ETA_EMAIL == "YOUR_EMAIL_HERE" or ETA_PASSWORD == "YOUR_PASSWORD_HERE":
            raise _LoginError(
                "❌ Credentials not set. Please edit automation/credentials.py "
                "and replace the placeholder values with the real email and password."
            )

        page = self.page
        page.goto("https://invoicing.eta.gov.eg", wait_until="networkidle", timeout=30000)

        if (
            "login" in page.url.lower()
            or "signin" in page.url.lower()
            or page.locator("input[type='email'], input[name='email']").count() > 0
        ):
            self._log("Logging in...")
            page.wait_for_selector(
                "input[type='email'], input[name='email'], input[id*='email']",
                timeout=10000,
            )
            email_field = page.locator(
                "input[type='email'], input[name='email'], input[id*='email']"
            ).first
            email_field.fill(ETA_EMAIL)

            password_field = page.locator("input[type='password']").first
            password_field.fill(ETA_PASSWORD)

            for selector in [
                "button[type='submit']",
                "button:has-text('Login')",
                "button:has-text('تسجيل الدخول')",
                "input[type='submit']",
            ]:
                try:
                    btn = page.locator(selector).first
                    if btn.count() > 0:
                        btn.click()
                        break
                except Exception:
                    pass

            try:
                page.wait_for_function(
                    "() => !window.location.href.includes('login') && "
                    "       !window.location.href.includes('signin')",
                    timeout=20000,
                )
            except PwTimeout:
                raise _LoginError(
                    "❌ Login failed. Check the credentials in automation/credentials.py."
                )

            self._log("✔ Logged in successfully.")
        else:
            self._log("Session already active — skipping login.")

    # ── Taxpayer selection ──────────────────────────────────────────────────

    def select_taxpayer(self, arabic_name: str):
        from playwright.sync_api import TimeoutError as PwTimeout
        page = self.page

        page.goto("https://invoicing.eta.gov.eg", wait_until="networkidle", timeout=30000)
        try:
            page.wait_for_selector(f"text={arabic_name}", timeout=8000)
            page.locator(f"text={arabic_name}").first.click()
            page.wait_for_load_state("networkidle", timeout=15000)
        except PwTimeout:
            self._log("Taxpayer selection screen not found — continuing with current context.")

    # ── Single invoice ──────────────────────────────────────────────────────

    def submit_invoice(
        self, inv: dict, iid: str, pdf_dir: str, issuer_name: str
    ) -> tuple[str, str]:
        """Submit one invoice. Returns (uuid, pdf_path). May raise Exception."""
        from playwright.sync_api import TimeoutError as PwTimeout
        page = self.page
        ctx = self.ctx

        # STEP 1 — navigate
        self._log("Navigating to portal...")
        page.goto(
            "https://invoicing.eta.gov.eg/newdocument",
            wait_until="networkidle",
            timeout=30000,
        )
        if "login" in page.url.lower() or "signin" in page.url.lower():
            raise _LoginError("❌ Session expired. Please restart the app and log in again.")

        # STEP 2 — document type
        self._log("Selecting document type options...")
        page.wait_for_selector("select[name='documentType'], #documentType", timeout=10000)
        version_sel = page.locator("select").filter(has_text="1.0").first
        version_sel.select_option(label="v 1.0")
        page.wait_for_timeout(1000)
        subtype_sel = page.locator("select").filter(has_text="Simple").first
        subtype_sel.select_option(label="Simple Invoice")
        page.locator("button:has-text('Start')").click()
        page.wait_for_url("**/documentSubmission**", timeout=15000)

        # STEP 3 — basic info
        self._log("Filling basic information...")
        page.wait_for_selector(
            "input[placeholder*='Internal'], input[id*='internal']", timeout=10000
        )
        id_field = page.locator(
            "input[placeholder*='Internal'], input[id*='internal']"
        ).first
        id_field.fill("")
        id_field.fill(iid)
        page.locator("button:has-text('Continue')").first.click()
        page.wait_for_selector("text=Issuer & Receiver", timeout=15000)

        # STEP 4 — issuer & receiver
        self._log("Filling issuer & receiver...")
        issuer_trn = ""
        try:
            issuer_trn_el = page.locator(
                "[data-testid='issuer-registration'], .issuer-reg-number"
            ).first
            issuer_trn = issuer_trn_el.inner_text(timeout=3000).strip().replace(" ", "")
        except Exception:
            pass

        try:
            issuer_name = page.locator(
                ".user-name, .issuer-name, [data-testid='user-name']"
            ).first.inner_text(timeout=3000).strip()
        except Exception:
            pass

        page.locator("select").filter(has_text="Business").first.select_option(label="Business")
        rcv_trn = "".join(filter(str.isdigit, inv.get("receiver_trn", "")))
        rcv_field = page.locator(
            "input[placeholder*='Registration'], input[id*='receiver']"
        ).first
        rcv_field.fill(rcv_trn)

        self._log(f"Searching for receiver TRN: {rcv_trn}...")
        page.locator("button:has-text('Search')").click()

        rcv_name = ""
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                name_el = page.locator(
                    "[data-testid='receiver-name'], .receiver-name, input[id*='receiverName']"
                ).first
                val = (
                    name_el.input_value(timeout=500)
                    if name_el.get_attribute("type") == "text"
                    else name_el.inner_text(timeout=500)
                )
                if val.strip():
                    rcv_name = val.strip()
                    break
            except Exception:
                pass
            time.sleep(0.5)

        if not rcv_name:
            raise Exception("❌ Receiver TRN not found in ETA registry. Check the number.")

        self._log(f"Receiver found: {rcv_name}")
        page.locator("button:has-text('Continue')").first.click()
        page.wait_for_selector("text=Line Items", timeout=15000)

        # STEP 5 — line items
        self._log("Adding line item...")
        page.locator(
            "button:has-text('Add Line'), button:has-text('+ Add Line')"
        ).first.click()
        page.wait_for_selector(".line-details, [data-testid='line-drawer']", timeout=10000)

        page.locator("select").filter(has_text="EGS").first.select_option(label="EGS")
        page.wait_for_timeout(1000)

        egs_input = page.locator("input[placeholder*='EGS'], input[id*='egs']").first
        egs_input.click()
        try:
            page.wait_for_selector(".suggestion, [role='option']", timeout=3000)
            page.locator(".suggestion, [role='option']").first.click()
        except PwTimeout:
            egs_input.fill(f"EG-{issuer_trn}-B1")

        page.wait_for_timeout(2000)

        self._log("Entering item description...")
        desc = inv.get("description", "")
        pyperclip.copy(desc)
        desc_field = page.locator(
            "textarea[placeholder*='Description'], textarea[id*='description']"
        ).first
        desc_field.click()
        desc_field.press("Control+a")
        desc_field.press("Control+v")

        qty_field = page.locator(
            "input[id*='quantity'], input[placeholder*='Quantity']"
        ).first
        qty_field.fill(str(inv.get("months", "1")))

        page.locator("select").filter(has_text="MON").first.select_option(label="MON")

        price_field = page.locator(
            "input[id*='price'], input[placeholder*='Price']"
        ).first
        price_field.fill(str(inv.get("unit_price", "0")))
        page.wait_for_timeout(5000)

        page.locator("button:has-text('Add'), button:has-text('+ Add')").first.click()
        page.wait_for_timeout(1000)
        page.locator("button:has-text('Continue')").first.click()
        page.wait_for_selector("text=Summary", timeout=15000)

        # STEP 6 — summary & submit
        self._log("Reviewing summary...")
        try:
            page.locator(
                "button[aria-label='Close'], button:has-text('×')"
            ).first.click(timeout=2000)
        except Exception:
            pass

        page.locator("button:has-text('Sign and Submit')").scroll_into_view_if_needed()
        page.locator("button:has-text('Sign and Submit')").click()
        self._log("Waiting for USB token signing dialog...")

        # STEP 7 — ITIDA signing
        dialog_found = False
        deadline = time.time() + 20
        sign_frame = None

        while time.time() < deadline:
            for frame in page.frames:
                try:
                    if frame.locator("button:has-text('Sign Now')").count() > 0:
                        sign_frame = frame
                        dialog_found = True
                        break
                except Exception:
                    pass
            if dialog_found:
                break
            for p in ctx.pages:
                if p == page:
                    continue
                try:
                    if p.locator("button:has-text('Sign Now')").count() > 0:
                        sign_frame = p
                        dialog_found = True
                        break
                except Exception:
                    pass
            if dialog_found:
                break
            time.sleep(0.5)

        if not dialog_found:
            raise Exception(
                "❌ USB token signing dialog did not appear. "
                "Make sure the USB token is plugged in."
            )

        try:
            cert_radio = sign_frame.locator(
                "input[type='radio'], input[type='checkbox']"
            ).first
            if not cert_radio.is_checked():
                cert_radio.click()
        except Exception:
            pass

        sign_frame.locator("button:has-text('Sign Now')").click()

        # PIN dialog
        deadline2 = time.time() + 10
        pin_field = None
        while time.time() < deadline2:
            for frame in page.frames:
                try:
                    f = frame.locator("input[type='password']")
                    if f.count() > 0:
                        pin_field = f.first
                        break
                except Exception:
                    pass
            if pin_field:
                break
            for p in ctx.pages:
                try:
                    f = p.locator("input[type='password']")
                    if f.count() > 0:
                        pin_field = f.first
                        break
                except Exception:
                    pass
            if pin_field:
                break
            time.sleep(0.5)

        if pin_field:
            pin_field.fill(self.pin)
            for btn_text in ["Login", "OK", "Confirm", "متابعة", "Submit"]:
                try:
                    btn = page.locator(f"button:has-text('{btn_text}')").first
                    if btn.count() > 0:
                        btn.click()
                        break
                except Exception:
                    pass

        try:
            page.wait_for_selector("text=UUID, text=Successfully", timeout=13000)
        except PwTimeout:
            raise Exception("❌ Signing timed out. Wrong PIN or USB token issue.")

        # STEP 8 — UUID and PDF
        uuid = ""
        try:
            uuid_el = page.locator(
                "[data-testid='uuid'], .uuid-value, .submission-id"
            ).first
            uuid = uuid_el.inner_text(timeout=3000).strip()
        except Exception:
            pass

        self._log(f"✅ Success! UUID: {uuid}")

        try:
            page.locator(
                "button:has-text('Finished'), button:has-text('Done')"
            ).first.click()
        except Exception:
            pass
        page.wait_for_timeout(2000)

        page.goto(
            "https://invoicing.eta.gov.eg/documents",
            wait_until="networkidle",
            timeout=30000,
        )
        try:
            page.locator(f"text={iid}").first.click(timeout=5000)
        except Exception:
            if uuid:
                page.locator(f"text={uuid}").first.click(timeout=5000)

        pdf_path = ""
        try:
            with page.expect_download(timeout=15000) as dl_info:
                page.locator(
                    "a:has-text('PDF'), button:has-text('PDF'), a:has-text('View PDF')"
                ).first.click()
            dl = dl_info.value
            pdf_name = f"{issuer_name} {iid}.pdf"
            pdf_path = os.path.join(pdf_dir, pdf_name)
            dl.save_as(pdf_path)
        except Exception as e:
            self._log(f"⚠️ PDF download failed: {e}")

        return uuid, pdf_path


class InvoiceSubmitter:
    """Runs invoice submissions in a background thread (single taxpayer profile)."""

    def __init__(
        self,
        invoices: list[dict],
        pin: str,
        taxpayer_key: str,
        log_cb: Callable[[str], None],
        status_cb: Callable[[int, str, str], None],
        done_cb: Callable[[], None],
    ):
        self.invoices = invoices
        self.pin = pin
        self.taxpayer_key = taxpayer_key
        self.taxpayer_arabic = TAXPAYERS[taxpayer_key]["arabic"]
        self.log = log_cb
        self.set_status = status_cb
        self.on_done = done_cb

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _ts(self):
        return datetime.now().strftime("%H:%M:%S")

    def _log(self, msg: str):
        self.log(f"[{self._ts()}] {msg}")

    def _run(self):
        if MOCK_MODE:
            self._run_mock()
        else:
            self._run_real()
        self.on_done()

    # ── MOCK ───────────────────────────────────────────────────────────────

    def _run_mock(self):
        self._log("🧪 MOCK MODE is ON — no real browser will open.")
        self._log("Navigating to ETA portal login page...")
        time.sleep(0.6)
        self._log("Entering credentials...")
        time.sleep(0.6)
        self._log("✔ Logged in successfully.")
        time.sleep(0.4)
        self._log(f"Selecting taxpayer profile: {self.taxpayer_arabic}...")
        time.sleep(0.6)
        self._log(f"✔ Taxpayer selected: {self.taxpayer_arabic}")

        cfg = load_config()
        base_dir = cfg.get("pdf_save_path", "D:\\eInvoices")
        pdf_dir = pdf_subdir(base_dir, self.taxpayer_key)

        for idx, inv in enumerate(self.invoices):
            iid = inv.get("internal_id", f"INV-{idx+1}")
            self._log(f"Starting invoice: {iid}")
            self.set_status(idx, "⏳ Running...", "")

            for step in [
                "Navigating to portal...",
                "Filling basic information...",
                f"Searching for receiver TRN: {inv.get('receiver_trn', '')}...",
                "Receiver found: شركة تجريبية للاختبار",
                "Adding line item...",
                "Signing with USB token...",
            ]:
                time.sleep(0.8)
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
            self.set_status(idx, "✅ Success", pdf_path)

            try:
                months = float(inv.get("months", 1))
                unit_price = float(inv.get("unit_price", 0))
            except ValueError:
                months, unit_price = 1.0, 0.0

            save_submission({
                "date_submitted": datetime.now().isoformat(sep=" ", timespec="seconds"),
                "taxpayer": self.taxpayer_key,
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

        self._log("✔ All invoices processed.")

    # ── REAL ───────────────────────────────────────────────────────────────

    def _run_real(self):
        if is_chrome_running():
            self._log(
                "⚠️ Please close Chrome before running. "
                "Chrome must be closed for the automation to use your session."
            )
            for idx in range(len(self.invoices)):
                self.set_status(idx, "❌ Failed", "")
            return

        cfg = load_config()
        user_data_dir = cfg.get("chrome_profile_path", "")
        headless = cfg.get("headless", False)
        base_dir = cfg.get("pdf_save_path", "D:\\eInvoices")
        pdf_dir = pdf_subdir(base_dir, self.taxpayer_key)

        manager = BrowserManager()
        try:
            ctx = manager.launch(headless=headless, user_data_dir=user_data_dir)
            page = ctx.new_page()

            session = _InvoiceSession(page, ctx, self._log, self.pin)
            session.login_if_needed()

            self._log(f"Selecting taxpayer: {self.taxpayer_arabic}...")
            session.select_taxpayer(self.taxpayer_arabic)
            self._log(f"✔ Taxpayer active: {self.taxpayer_arabic}")

            issuer_name = self.taxpayer_arabic
            try:
                issuer_name = page.locator(
                    ".user-name, .issuer-name, [data-testid='user-name']"
                ).first.inner_text(timeout=3000).strip()
            except Exception:
                pass

            for idx, inv in enumerate(self.invoices):
                iid = inv.get("internal_id", f"INV-{idx+1}")
                self._log(f"Starting invoice: {iid}")
                self.set_status(idx, "⏳ Running...", "")
                try:
                    uuid, pdf_path = session.submit_invoice(inv, iid, pdf_dir, issuer_name)
                    self._log(f"📄 PDF saved: {pdf_path}")
                    self.set_status(idx, "✅ Success", pdf_path)
                    try:
                        months = float(inv.get("months", 1))
                        unit_price = float(inv.get("unit_price", 0))
                    except ValueError:
                        months, unit_price = 1.0, 0.0
                    save_submission({
                        "date_submitted": datetime.now().isoformat(sep=" ", timespec="seconds"),
                        "taxpayer": self.taxpayer_key,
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
                    for j in range(idx, len(self.invoices)):
                        self.set_status(j, "❌ Failed", "")
                    break
                except Exception as e:
                    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                    sc_path = os.path.join(pdf_dir, f"ERROR_{iid}_{ts}.png")
                    try:
                        page.screenshot(path=sc_path)
                    except Exception:
                        sc_path = ""
                    self._log(f"❌ Error on {iid}: {e}")
                    self.set_status(idx, "❌ Failed", sc_path)
                    save_submission(self._error_record(inv, iid, str(e), sc_path))
        finally:
            manager.close()
        self._log("✔ All invoices processed.")

    def _error_record(self, inv, iid, msg, sc_path):
        try:
            months = float(inv.get("months", 1))
            unit_price = float(inv.get("unit_price", 0))
        except ValueError:
            months, unit_price = 1.0, 0.0
        return {
            "date_submitted": datetime.now().isoformat(sep=" ", timespec="seconds"),
            "taxpayer": self.taxpayer_key,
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
            "error_message": msg,
        }
