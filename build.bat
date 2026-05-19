@echo off
pip install pyinstaller
pyinstaller --onefile --windowed --name "ETA_Invoice_Submitter" main.py
echo Build complete. Find ETA_Invoice_Submitter.exe in the dist folder.
pause
