"""Chạy python main.py để nhập token tại máy và theo dõi trận trên web."""
import argparse
import tkinter as tk
from tkinter import ttk

from api import Api
from gui import App
from runner import Bot
from match_archive import Library, save_live

SERVER = "https://procon-server.2nghin0tram16.workers.dev"
TOKEN = "team_SBdFm3jnXEUooOHaPbROLtpm9qgMBnZyqA-A0c5uFAY"  # dán token của đội vào đây, hoặc chạy với --token


def start_bot(root, server, token, match):
    """Kết nối với server. Luồng Bot tự nhận bàn và gửi lệnh, GUI chỉ hiển thị."""
    bot = Bot(Api(server, token), match)
    bot.on_finish = save_live
    App(root, bot)
    bot.start()


def login(root, server, match, initial_token=""):
    """Chỉ khởi động bot khi người chơi đã chọn phạm vi và bấm nút."""
    root.title("WallWar - Kết nối bot Python")
    panel = ttk.Frame(root, padding=22)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Cho bot tự đánh trên WallWar", font=("Segoe UI", 15, "bold")).pack(anchor="w")
    ttk.Label(panel, text=server).pack(anchor="w", pady=(2, 14))
    ttk.Label(panel, text="Token đội  •  Có thể thay đổi cho phiên này").pack(anchor="w")
    secret = ttk.Entry(panel, show="*", width=56)
    secret.insert(0, initial_token)
    secret.pack(fill="x", pady=(4, 12))
    if not initial_token:
        secret.focus_set()
    ttk.Label(panel, text="ID ván cần chơi (mỗi trận gồm hai ván có ID riêng)").pack(anchor="w")
    number = ttk.Entry(panel)
    number.pack(fill="x", pady=4)
    if match is not None:
        number.insert(0, str(match))

    # Giữ phạm vi cũ khi đã có token, nhưng luôn chờ người chơi bấm kết nối.
    all_games = tk.BooleanVar(value=bool(initial_token) and match is None)
    if match is None:
        if all_games.get():
            number.configure(state="disabled")
        ttk.Checkbutton(
            panel, text="Tự chơi mọi ván của đội, kể cả ván mới khi bot đang mở",
            variable=all_games,
            command=lambda: number.configure(state="disabled" if all_games.get() else "normal"),
        ).pack(anchor="w")
    else:
        number.configure(state="readonly")

    notice = ttk.Label(panel, foreground="#b42318")
    notice.pack(anchor="w", pady=6)

    def connect():
        token = secret.get().strip()
        value = number.get().strip()
        if not token or not token.isprintable() or not token.isascii():
            notice.configure(text="Hãy dán đúng token đội từ trang WallWar.")
            return
        if not all_games.get() and not (value.isdecimal() and len(value) <= 20):
            notice.configure(text="Nhập ID ván bằng số hoặc chọn chơi mọi ván.")
            return
        only = None if all_games.get() else int(value)
        secret.delete(0, "end")
        panel.destroy()
        start_bot(root, server, token, only)

    ttk.Button(panel, text="Kết nối và tự đánh", command=connect).pack(fill="x")
    ttk.Button(panel, text="Trận đã lưu", command=lambda: Library(
        tk.Toplevel(root), server, secret.get())).pack(fill="x", pady=5)
    ttk.Label(panel, text="Đóng cửa sổ bot để ngừng gửi lệnh.").pack(pady=(10, 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", action="store_true")
    ap.add_argument("--server", default=SERVER)
    ap.add_argument("--token")
    ap.add_argument("--match", type=int, default=None, help="chỉ chơi ván có id này")
    a = ap.parse_args()
    root = tk.Tk()
    # Không điền token của giải cho một server khác.
    default_token = TOKEN if a.server.rstrip("/") == SERVER.rstrip("/") else ""
    token = a.token if a.token is not None else default_token
    if a.history:
        Library(root, a.server, token)
    else:
        login(root, a.server, a.match, token)
    root.mainloop()


if __name__ == "__main__":
    main()
