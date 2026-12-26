"""Local display preference, independent of device pairing and network data."""
import os
from pathlib import Path
import sys
from tkinter import messagebox
import customtkinter as ctk

SETTING = Path(os.environ["LOCALAPPDATA"]) / "PCGuardian" / "language.txt"
try:
    interactive = getattr(sys, "frozen", False) or Path(sys.argv[0]).name == "main.py"
    EN = interactive and "--self-test" not in sys.argv and SETTING.read_text("utf8") == "en"
except (OSError, UnicodeError):
    EN = False


def tr(turkish, english):
    return english if EN else turkish


def button(header):
    def choose():
        try:
            target = "tr" if EN else "en"
            if not messagebox.askyesno("PC Guardian", tr("Switch to English on next launch?", "Sonraki açılışta Türkçeye geçilsin mi?"), parent=header):
                return
            SETTING.parent.mkdir(parents=True, exist_ok=True)
            SETTING.write_text(target, "utf8")
            messagebox.showinfo("PC Guardian", tr(
                "English selected. Exit from the system tray and reopen PC Guardian.",
                "Türkçe seçildi. Sistem tepsisinden tamamen çıkıp PC Guardian’ı yeniden açın."), parent=header)
        except OSError as exc:
            messagebox.showerror("PC Guardian", str(exc), parent=header)
    btn = ctk.CTkButton(header, text=tr("EN","TR"), command=choose, width=42, height=31,
                  corner_radius=15, fg_color="#253958")
    btn.pack(side="right", padx=(0,8))
    return btn
