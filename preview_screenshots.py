"""Auto-screenshots the redesigned UI and saves PNGs to disk."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.db import init_db
init_db()

import customtkinter as ctk
from PIL import ImageGrab

OUT = os.path.join(os.path.dirname(__file__), "ui_preview")
os.makedirs(OUT, exist_ok=True)

def grab(root, name):
    root.wm_attributes('-topmost', True)
    root.lift()
    root.focus_force()
    root.update_idletasks()
    root.update()
    time.sleep(0.6)
    x = root.winfo_rootx()
    y = root.winfo_rooty()
    w = root.winfo_width()
    h = root.winfo_height()
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
    path = os.path.join(OUT, name)
    img.save(path)
    print(f"Saved: {path}")
    return path

def grab_toplevel(win, name):
    win.wm_attributes('-topmost', True)
    win.lift()
    win.focus_force()
    win.update_idletasks()
    win.update()
    time.sleep(0.6)
    x = win.winfo_rootx()
    y = win.winfo_rooty()
    w = win.winfo_width()
    h = win.winfo_height()
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
    path = os.path.join(OUT, name)
    img.save(path)
    print(f"Saved: {path}")
    return path


ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# ── Screenshot 1: Taxpayer Dialog ────────────────────────────────────────────
from ui.taxpayer_dialog import TaxpayerDialog

root = ctk.CTk()
root.withdraw()
root.update()

dlg = TaxpayerDialog(root)
dlg.update_idletasks()
dlg.update()
# Center on screen
sw = root.winfo_screenwidth()
sh = root.winfo_screenheight()
w = dlg.winfo_reqwidth()
h = dlg.winfo_reqheight()
dlg.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")
dlg.update()
time.sleep(0.5)
grab_toplevel(dlg, "1_taxpayer_dialog.png")
dlg.result = "khaled"
dlg.grab_release()
dlg.destroy()

# ── Build main app ────────────────────────────────────────────────────────────
from ui.app import App, _Sidebar, _HeaderBar
from ui.submission_tab import SubmissionTab
from ui.history_tab import HistoryTab
from ui import theme as T

app = ctk.CTk()
app.configure(fg_color=T.BG_WINDOW)
app.title("ETA Invoice Submitter")
app.geometry("1140x780")

# Build main layout manually (same as App._build_ui but no dialog)
active_key = "khaled"

app.grid_rowconfigure(0, weight=1)
app.grid_columnconfigure(0, weight=0)
app.grid_columnconfigure(1, weight=1)

sidebar = _Sidebar(
    app,
    on_page_switch=lambda p: None,
    on_run_all=lambda: None,
    on_switch_taxpayer=lambda: None,
)
sidebar.grid(row=0, column=0, sticky="nsew")
sidebar.update_taxpayer("Khaled Mohamed")
sidebar.set_active("submission")

right = ctk.CTkFrame(app, fg_color=T.BG_WINDOW, corner_radius=0)
right.grid(row=0, column=1, sticky="nsew")
right.grid_rowconfigure(0, weight=0)
right.grid_rowconfigure(1, weight=1)
right.grid_columnconfigure(0, weight=1)

hbar = _HeaderBar(right)
hbar.grid(row=0, column=0, sticky="ew")
hbar.set_title("New Submission")
hbar.update_taxpayer("Khaled Mohamed")

pgc = ctk.CTkFrame(right, fg_color=T.BG_WINDOW, corner_radius=0)
pgc.grid(row=1, column=0, sticky="nsew")
pgc.grid_rowconfigure(0, weight=1)
pgc.grid_columnconfigure(0, weight=1)

sub_tab = SubmissionTab(pgc, taxpayer_key=active_key)
sub_tab.grid(row=0, column=0, sticky="nsew")

hist_tab = HistoryTab(pgc, taxpayer_key=active_key)
hist_tab.grid(row=0, column=0, sticky="nsew")

# Pre-fill some sample rows
import tkinter as tk
for row in sub_tab._rows:
    row["internal_id"].set("INV-2024-001")
    row["receiver_trn"].set("204561234")
    row["description"].set("Monthly Accounting Services")
    row["months"].set("3")
    row["unit_price"].set("5000")
sub_tab._update_run_btn()

# Screenshot 2: Submission tab
sub_tab.tkraise()
app.update_idletasks()
app.update()
time.sleep(0.6)

# Center window
sw = app.winfo_screenwidth()
sh = app.winfo_screenheight()
app.geometry(f"1140x780+0+0")
app.update()
time.sleep(0.5)
grab(app, "2_submission_tab.png")

# Screenshot 3: Add a couple more rows then grab
for _ in range(2):
    sub_tab._add_row()
rows_to_fill = [
    ("INV-2024-002", "301234567", "Legal Consulting", "1", "8500"),
    ("INV-2024-003", "412345678", "Audit Services Q4", "2", "12000"),
]
for i, (iid, trn, desc, months, price) in enumerate(rows_to_fill, start=1):
    if i < len(sub_tab._rows):
        sub_tab._rows[i]["internal_id"].set(iid)
        sub_tab._rows[i]["receiver_trn"].set(trn)
        sub_tab._rows[i]["description"].set(desc)
        sub_tab._rows[i]["months"].set(months)
        sub_tab._rows[i]["unit_price"].set(price)
# Mark one as success, one as failed (for visual demo)
if len(sub_tab._rows) >= 2:
    sub_tab._update_row_status(0, "✅ Success", "")
if len(sub_tab._rows) >= 3:
    sub_tab._update_row_status(2, "❌ Failed", "")
sub_tab._update_run_btn()
sub_tab._log_append("Starting submission batch...")
sub_tab._log_append("[INV-2024-001] Navigating to ETA portal...")
sub_tab._log_append("[INV-2024-001] Invoice submitted successfully. UUID: a3f9-bc12")
sub_tab._log_append("[INV-2024-003] Error: PIN authentication failed.")
app.update()
time.sleep(0.5)
grab(app, "3_submission_with_data.png")

# Screenshot 4: History tab
from database.db import save_submission
from datetime import datetime, timedelta
import random

sample_data = [
    ("INV-2024-001", "204561234", "Monthly Accounting Services", 3, 5000, "success", "a3f9bc12-1234-5678-abcd-ef0123456789"),
    ("INV-2024-002", "301234567", "Legal Consulting", 1, 8500, "success", "b4fa0d23-2345-6789-bcde-f01234567890"),
    ("INV-2024-003", "412345678", "Audit Services Q4", 2, 12000, "failed",  ""),
    ("INV-2024-004", "523456789", "Tax Advisory Services", 1, 3500, "success", "c5gb1e34-3456-789a-cdef-012345678901"),
    ("INV-2024-005", "634567890", "Financial Reporting", 6, 2000, "success", "d6hc2f45-4567-89ab-def0-123456789012"),
]
for iid, trn, desc, months, price, status, uuid in sample_data:
    days_ago = random.randint(1, 90)
    save_submission({
        "date_submitted": (datetime.now() - timedelta(days=days_ago)).isoformat(),
        "taxpayer": active_key,
        "internal_id": iid,
        "receiver_trn": trn,
        "description": desc,
        "months": months,
        "unit_price": price,
        "total_amount": months * price,
        "status": status,
        "eta_uuid": uuid,
        "pdf_path": "",
        "error_screenshot_path": "",
        "error_message": "",
    })

hist_tab.refresh()
hist_tab.tkraise()
sidebar.set_active("history")
hbar.set_title("Submission History")
app.update()
time.sleep(0.5)
grab(app, "4_history_tab.png")

app.destroy()
print("\nAll screenshots saved to:", OUT)
