from language import EN, tr
from collections import deque
import winsound
import customtkinter as ctk


class DecisionNotices:
    """Display one result at a time without blocking the usage or network loop."""
    def __init__(self, root):
        self.root = root
        self.pending = deque()
        self.window = None

    def enqueue(self, gaming, accepted, minutes, reply=""):
        category = tr("Oyun", 'Gaming') if gaming else tr("Normal kullanım", 'Everyday use')
        title = tr("Talebin kabul edildi", 'Request approved') if accepted else tr("Talebin reddedildi", 'Request declined')
        detail = ((f'You received {minutes} extra minutes.' if EN else f"{minutes} dakika ek süre verildi.") if accepted
                  else (f'No time was added for your {minutes}-minute request.' if EN else f"{minutes} dakikalık talebin için süre eklenmedi."))
        self.pending.append((category, title, detail, accepted, reply))

    def update(self, locked):
        if self.window is not None:
            if not locked:
                return
            self.pending.appendleft(self.current)
            self.dismiss()
        if locked or not self.pending:
            return
        self.current = self.pending.popleft()
        category, title, detail, accepted, reply = self.current
        win = self.window = ctk.CTkToplevel(self.root)
        win.title(tr("PC Guardian · Ek süre", 'PC Guardian · Extra time'))
        win.configure(fg_color="#080F1D")
        win.protocol("WM_DELETE_WINDOW", self.dismiss)
        win.attributes("-topmost", True)
        x = max(0, win.winfo_screenwidth()-440)
        height = 315 if reply else 202
        y = max(0, win.winfo_screenheight()-height-108)
        win.geometry(f"400x{height}+{x}+{y}")
        color = "#5EE7C3" if accepted else "#FF9C99"
        ctk.CTkLabel(win, text=category, text_color="#B8C5DD",
                     font=("Segoe UI",14,"bold")).pack(pady=(12,0))
        ctk.CTkLabel(win, text=title, text_color=color,
                     font=("Segoe UI",22,"bold")).pack(pady=4)
        ctk.CTkLabel(win, text=detail, font=("Segoe UI",15)).pack(pady=4)
        if reply:
            self.message = ctk.CTkTextbox(win, height=100, wrap="word", fg_color="#131F32",
                                          font=("Segoe UI",15), text_color="#F1F5FF")
            self.message.pack(fill="x", padx=20, pady=4)
            self.message.insert("1.0", reply)
            self.message.configure(state="disabled")
        ctk.CTkButton(win, text=tr("Tamam", 'OK'), command=self.dismiss, height=34, corner_radius=14,
                      fg_color=color, text_color="#080F1D", hover_color="#D1DEF3").pack(pady=12)
        win.lift()
        win.after(20000 if reply else 12000, self.dismiss)
        try:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except RuntimeError:
            pass

    def dismiss(self):
        if self.window is not None:
            self.window.destroy()
            self.window = None
