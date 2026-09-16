# Project_1p1 — Peiro Atelier Inventory (session save)

**Saved:** 2026-07-28  
**Chat label:** `project_1p1`  
**Client product:** Peiro Atelier — Leather footwear inventory (factory)

This file is a handoff of everything built in this conversation so work can resume later.

---

## Product summary

Web-based inventory system for **Peiro Atelier**:

- Catalog from `Footwear_Barcode_Data.xlsx` (barcode-level SKUs)
- Stock in (production), sales, returns, adjustments
- Low-stock alerts, dashboard charts
- Add articles with auto barcodes
- Excel export + A4 CODE128 barcode labels
- Windows portable **`.exe`** + Start Menu install (no Python on target PC)

---

## Tech stack

| Layer | Choice |
|--------|--------|
| Backend | FastAPI + Uvicorn |
| DB | SQLite (`data/peiro_atelier.db`) |
| UI | HTML / CSS / JS (grey & black) |
| Excel | openpyxl |
| Charts | Chart.js (CDN) |
| Labels | JsBarcode CODE128 (CDN) |
| Packaging | PyInstaller → `PeiroAtelier.exe` |

---

## How to run (developer)

```bat
cd C:\Documents\Project_1
python -m pip install -r requirements.txt
python peiro_app.py
```

Browser: http://127.0.0.1:8000

---

## How to run (inventory PC — no Python)

**Share folder:**

```
C:\Documents\Project_1\dist\PeiroAtelier_Portable\
```

| File | Role |
|------|------|
| `PeiroAtelier.exe` | App (~100 MB) |
| `Footwear_Barcode_Data.xlsx` | Catalog seed |
| `Install.bat` | Start Menu + Desktop shortcuts |
| `Install-PeiroAtelier.ps1` | Installer script |
| `README_FOR_USER.txt` | User instructions |
| `Uninstall_Shortcuts.bat` | Remove shortcuts only |

**On inventory PC:**

1. Copy whole `PeiroAtelier_Portable` folder  
2. Double-click **`Install.bat`**  
3. Open **Start Menu → Peiro Atelier**  
4. Keep black console window open while using  

**Install location:** `%LOCALAPPDATA%\PeiroAtelier\`  
**Data:** `%LOCALAPPDATA%\PeiroAtelier\data\` (backup this)

**Rebuild exe later (dev PC):**

```bat
build_exe.bat
```

---

## App tabs (current)

1. **Dashboard** — today stats + sales charts (top articles, weekly, monthly, colours); common header hidden  
2. **Stock In** — scan barcode + **size-run stock in**  
3. **Record Sales** — sale + **sales return**  
4. **Notifications** — low stock (threshold from Settings)  
5. **Product Catalogue** — search, add article, edit SKU, Excel export  
6. **Tools & Reports** — size matrix, adjustments, sales Excel report, A4 labels  
7. **Settings** — low-stock threshold, optional PIN, DB backup  

**Global search** bar at top of main content.

---

## Milestones completed

| # | Scope |
|---|--------|
| M1 | Setup, SQLite, Excel import, product list |
| M2 | Stock in/out, history, low stock, grey/black UI, scan-ready barcodes |
| M3 | Sidebar tabs, date-only stock forms, add article, Excel export |
| M4 | Dashboard, settings, PIN lock, DB backup, sales analytics charts |
| M5 | Size matrix, adjustments, sales report Excel, A4 labels + filters |
| M6 | Size-run bulk stock in, sales return, edit SKU/MRP, global search |
| Deploy | Portable `.exe` + `Install.bat` Start Menu/Desktop shortcuts |

---

## Important business rules (from client)

- Company: **Peiro Atelier** (leather footwear, factory)
- Stock unit = **SKU / barcode** (article + colour + size)
- Barcode pattern: e.g. `A09BK08` (article + colour code + size)
- Multi-device desired long-term; **exe is local-only for now** (`127.0.0.1`)
- Low stock default: stock &gt; 0 and &lt; 3 (configurable)
- Language: English
- UI: modern grey/black

---

## Key paths

| Path | Purpose |
|------|---------|
| `app/` | Application source |
| `peiro_app.py` | Entry (dev + frozen) |
| `Footwear_Barcode_Data.xlsx` | Seed catalog |
| `data/` | Dev DB / settings (gitignored) |
| `dist/PeiroAtelier_Portable/` | **Share this to inventory PC** |
| `build_exe.bat` / `build_exe.spec` | Rebuild Windows app |
| `project_1p1.md` | This session save |

---

## Next ideas (not done yet)

- LAN multi-device in `.exe` (`0.0.0.0` + show IP)
- Proper Setup.exe (Inno Setup) with code signing
- Smaller exe (exclude unused heavy deps if any)
- Multi-godown / GST invoices / camera scan

---

## Resume prompt

> Continue Peiro Atelier from **project_1p1** in `C:\Documents\Project_1`.  
> Portable app is in `dist\PeiroAtelier_Portable`. Latest features through M6 + Windows install with Start Menu.

---

*End of project_1p1 save.*
