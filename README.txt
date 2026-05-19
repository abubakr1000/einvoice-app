ETA Invoice Submitter — Setup & Usage
======================================

REQUIREMENTS
------------
- Windows 10 or 11
- Python 3.11 or newer (https://www.python.org/downloads/)
- Google Chrome installed
- ITIDA eSign application installed (for USB token signing)

INSTALLATION
------------
1. Install Python 3.11+ from https://www.python.org
   (check "Add Python to PATH" during installation)

2. Open a Command Prompt in this folder and run:
      pip install -r requirements.txt

3. Install the Playwright Chrome driver:
      playwright install chrome

4. Log in to the ETA invoicing portal in Google Chrome:
      https://invoicing.eta.gov.eg
   Stay logged in, then CLOSE Chrome completely.

5. Launch the app:
      python main.py

FIRST RUN
---------
On first run, config.json is created automatically in this folder
with the following defaults:
  - pdf_save_path : D:\eInvoices   (where PDFs are saved)
  - headless      : false          (set true to hide the browser)
  - chrome_profile_path : your default Chrome profile path

Edit config.json with Notepad to change these settings.

USING THE APP
-------------
1. On the "New Submission" tab, enter your USB Token PIN at the top.
2. Fill in the invoice rows:
   - Internal ID  : your internal reference (e.g. "Epsilon5")
   - Receiver TRN : the buyer's ETA Tax Registration Number
   - Description  : the service description (Arabic text supported)
   - Months       : number of months (quantity)
   - Unit Price   : price per month in EGP
3. Click "+ Add Row" to add more invoices.
4. Click "▶ Run All" to start the automation.
5. Watch the log area for progress. Each row's Status updates live.
6. Successful invoices show a "📄 Open PDF" button.
7. Failed invoices show a "🔍 View Error" button (opens screenshot).

HISTORY TAB
-----------
All past submissions are stored locally in submissions.db.
The History tab shows all submissions with their UUID and PDF links.

BUILDING AN .EXE
----------------
Run build.bat to create a standalone Windows executable.
The .exe will be in the dist\ folder.

MOCK MODE
---------
In automation/submitter.py, MOCK_MODE = True simulates submissions
without opening a real browser. Set to False for real use.

TROUBLESHOOTING
---------------
- "Chrome must be closed": close all Chrome windows before running.
- "Not logged in": open Chrome, log in to the portal, close Chrome, retry.
- "USB token dialog did not appear": plug in the USB token and retry.
- "Wrong PIN": check your PIN and retry.
- For any other error, check the error screenshot in D:\eInvoices\.
