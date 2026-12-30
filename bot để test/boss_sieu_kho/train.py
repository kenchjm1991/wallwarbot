"""Mở bằng Luyen-tap.bat. Không cần mạng hoặc token."""
import tkinter as tk
from tkinter import ttk, messagebox
from arena import Match
from gui import App


class Training(App):
    def __init__(self, root):
        self.root = root
        self.running = False
        root.title("WallWar   •   Phòng tập Boss siêu khó")
        root.geometry("870x880")
        top = ttk.Frame(root, padding=8)
        top.pack(fill="x")
        def select(title, items, default):
            ttk.Label(top,text=title).pack(side="left",padx=4)
            field = ttk.Combobox(top,values=items,width=5,state="readonly")
            field.set(default)
            field.pack(side="left")
            return field
        self.seed = select("Mã sân",list(range(1,101)),13)
        self.size = select("Cạnh",list(range(11,26,2)),17)
        self.count = select("Thợ",[2,3,4,5,6],4)
        self.turns = select("Lượt",[60,80,100,120,160,200],80)
        self.first = tk.BooleanVar(value=True)
        ttk.Checkbutton(top,text="Bạn đi trước",variable=self.first).pack(side="left",padx=5)
        ttk.Button(top,text="Tạo lại sân",command=self.reset).pack(side="right")
        toolbar = ttk.Frame(root,padding=6)
        toolbar.pack(fill="x")
        self.button = ttk.Button(toolbar,command=self.toggle)
        self.button.pack(side="left",padx=4)
        ttk.Button(toolbar,text="Đi 1 lượt",command=self.single).pack(side="left")
        self.speed = ttk.Combobox(toolbar,state="readonly",width=8,values=["Chậm","Vừa","Nhanh"])
        self.speed.current(1)
        self.speed.pack(side="left",padx=8)
        ttk.Label(toolbar,text="● Bot của bạn",foreground="#1f6feb").pack(side="left")
        ttk.Label(toolbar,text="● Boss siêu khó",foreground="#d1242f").pack(side="left",padx=8)
        self.info = ttk.Label(root,font=("Segoe UI",12,"bold"))
        self.info.pack(pady=5)
        self.cv = tk.Canvas(root,bg="white",highlightthickness=0)
        self.cv.pack(fill="both",expand=True,padx=8)
        ttk.Label(root,text="Tường 10   •   Lãnh thổ 30   •   Lâu đài 100     |     Đổi thông số rồi bấm Tạo lại sân").pack(pady=8)
        self.cv.bind("<Configure>",lambda event:self.render())
        self.reset()
        self.tick()

    def reset(self):
        self.match = Match(int(self.seed.get()),int(self.size.get()),int(self.count.get()),
                           int(self.turns.get()),self.first.get())
        self.running = False
        self.render()

    def render(self):
        m = self.match
        self.button.configure(text="Tạm dừng" if self.running else "Tự đấu")
        if m.turn == m.info["turns"]:
            a,b = m.result()
            status = "Bạn thắng" if a>b else "Boss thắng" if b>a else "Bằng điểm"
        else:
            status = "Tới lượt bạn" if (m.turn%2==0)==m.info["first"] else "Tới lượt boss"
        self.draw(dict(info=m.info,board=m.board,turn=m.turn,status=status,log=""))

    def toggle(self):
        if self.match.turn < self.match.info["turns"]:
            self.running = not self.running
            self.render()

    def single(self):
        self.running = False
        self.advance()

    def advance(self):
        try:
            self.match.step()
        except Exception as exc:
            self.running = False
            messagebox.showerror("Lỗi khi đấu",str(exc))
        if self.match.turn == self.match.info["turns"]:
            self.running = False
        self.render()

    def tick(self):
        if self.running:
            self.advance()
        self.root.after((850,220,10)[self.speed.current()],self.tick)


if __name__ == "__main__":
    window = tk.Tk()
    Training(window)
    window.mainloop()
