============================================================
  Peiro Atelier Inventory — Windows App
  Works on Windows 10 and Windows 11
  No Python or other software needs to be installed
============================================================

HOW TO USE ON THE INVENTORY PC
------------------------------
1. Copy the whole folder "PeiroAtelier_Portable" to the PC
   (USB drive, network share, etc.)

2. RECOMMENDED — Start Menu + Desktop shortcuts:
      Double-click:  Install.bat

   Then open the app from:
      Start Menu → search "Peiro Atelier"
      or Desktop → "Peiro Atelier"

   OR run without installing:
      Double-click:  PeiroAtelier.exe

3. A black window opens — that means the app is running.
   Your browser should open automatically to:
      http://127.0.0.1:8000

4. Keep the black window open while you use inventory.
   Closing that window STOPS the app.

5. To use again later:
   - Start Menu → Peiro Atelier   (after Install.bat)
   - or double-click PeiroAtelier.exe


WHAT INSTALL.BAT DOES
---------------------
- Copies the app to:
    %LOCALAPPDATA%\PeiroAtelier
  (example: C:\Users\YourName\AppData\Local\PeiroAtelier)

- Creates Start Menu shortcut:  Peiro Atelier
- Creates Desktop shortcut:     Peiro Atelier
- Does NOT require Administrator rights
- Does NOT delete your existing data on reinstall


FIRST RUN
---------
- The app creates a "data" folder next to the .exe
  (this holds your stock database).
- If Footwear_Barcode_Data.xlsx is in the same folder,
  the product catalog is loaded automatically.


IMPORTANT — BACKUP
------------------
If you used Install.bat, live data is here:

   %LOCALAPPDATA%\PeiroAtelier\data\peiro_atelier.db
   %LOCALAPPDATA%\PeiroAtelier\data\settings.json

If you only run the portable .exe, data is next to the .exe:

   data\peiro_atelier.db
   data\settings.json

Copy the whole "data" folder regularly to a USB drive
or another PC (daily recommended).


REMOVE SHORTCUTS ONLY
---------------------
Run: Uninstall_Shortcuts.bat
(or from installed folder: Uninstall_Shortcuts.bat)

This removes Start Menu / Desktop icons.
Your data folder is NOT deleted (back it up first if
you also delete the app folder).


IF THE BROWSER DOES NOT OPEN
----------------------------
Open Chrome/Edge manually and go to:

   http://127.0.0.1:8000


IF YOU SEE "PORT ALREADY IN USE"
--------------------------------
Another copy of Peiro Atelier is already running.
Close the other black window, or restart the PC.


WINDOWS SMARTSCREEN / ANTIVIRUS
-------------------------------
Windows may say "Windows protected your PC" because the
app is new and not code-signed yet.

  More info → Run anyway

That is normal for internal company tools until a
certificate is added later.


MULTI-DEVICE (LATER)
--------------------
This package is set for local use on one PC for now.
Network multi-device can be enabled in a future update.


SUPPORT
-------
Keep the black console window when reporting problems —
error messages appear there.
============================================================
