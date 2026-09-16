"""
Start Peiro Atelier Inventory (developer mode).

Usage (from project root):
    python run.py
    python peiro_app.py

For a standalone Windows .exe (no Python on target PC):
    build_exe.bat
    → share dist\\PeiroAtelier_Portable\\
"""

from peiro_app import main

if __name__ == "__main__":
    main()
