# Peiro Atelier — Inventory Management

Leather footwear inventory for **Peiro Atelier** factory use.  
Shared web app: one server, many devices (office PC, owner PC, phones).

## Milestone 6 (current)

- **Global search** — barcode / article quick find  
- **Size-run stock in** — production for full size run (article + colour)  
- **Sales return** — put sold pairs back into stock  
- **Edit SKU** — change MRP / leather (optional: whole article MRP)  
- Dashboard charts, A4 barcode labels, tools, settings, multi-device  

## Windows app (no Python on target PC)

Build on a developer PC that has Python:

```bat
build_exe.bat
```

Share this folder to the inventory PC:

```
dist\PeiroAtelier_Portable\
  PeiroAtelier.exe
  Footwear_Barcode_Data.xlsx
  README_FOR_USER.txt
```

On the inventory PC (Windows 10 or 11): **double-click `PeiroAtelier.exe`**.  
Browser opens at http://127.0.0.1:8000 — no Python install needed.

Data is stored next to the `.exe` in a `data\` folder — back that up regularly.

## Developer setup

```bash
cd Project_1
python -m pip install -r requirements.txt
python peiro_app.py
```

Open http://127.0.0.1:8000

## Main features by tab

| Tab | Features |
|-----|----------|
| Dashboard | Today + weekly/monthly sales charts |
| Stock In | Scan stock in + **size-run** production |
| Record Sales | Sale + **return** |
| Notifications | Low stock |
| Product Catalogue | Add article, Excel, **Edit SKU** |
| Tools & Reports | Matrix, adjust, sales Excel, A4 labels |
| Settings | Threshold, PIN, DB backup |
