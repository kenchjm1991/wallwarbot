"""Phòng đấu cục bộ. Hai bộ điều khiển độc lập, không cần tài khoản."""
import json
import tkinter as tk
from tkinter import ttk, messagebox
from concurrent.futures import ThreadPoolExecutor

from dau_thu import HERE, Boss, AOuter, Atlas, perspective, play, scores, decide
from gui import App, breakdown, label, row, card, INK, MUTED, BG, NAVY, MINE, OPP
from strategy import STYLES

MAPS = {m["name"]:m for m in json.loads((HERE/"danh-sach.json").read_text(encoding="utf8"))}
BOTS = {**STYLES, "boss":"Boss siêu khó V2"}
SPEED = {"Chậm":900, "Vừa":300, "Nhanh":80, "Tối đa":1}


class Duel:
    def __init__(self, name, styles, first, turns):
        self.board = json.loads((HERE/(name+".json")).read_text(encoding="utf8"))["board"]
        for key in ("walls","territories"):
            self.board[key] = [[0]*self.board["width"] for _ in range(self.board["height"])]
        self.styles = styles
        self.first = first
        self.info = dict(id=MAPS[name]["id"],turns=turns,bonus=dict(wall=10,territory=30,castle=100))
        self.turn = 0
        self.bots = []
        for side,s in enumerate(styles,1):
            if s=="atlas":
                self.bots.append(Atlas(perspective(self.board,side)))
            elif s=="a_outer":
                self.bots.append(AOuter(perspective(self.board,side)))
            else:
                self.bots.append(Boss() if s=="boss" else None)
        self.points = [(0,0)]

    @property
    def side(self):
        return self.first if self.turn%2==0 else 3-self.first

    @property
    def done(self):
        return self.turn>=self.info["turns"]

    def think(self):
        i = self.side-1
        view = perspective(self.board,self.side)
        game = dict(self.info, first=self.first==self.side, turn=self.turn,
                    opponent=BOTS[self.styles[1-i]])
        if self.bots[i] is not None:
            return self.bots[i].decide(game,view)
        return decide(dict(game,style=self.styles[i]),view)

    def apply(self,actions):
        play(self.board,self.side,actions)
        self.turn += 1
        self.points.append(scores(self.info,self.board))


def combo(parent, values, index=0, width=14):
    field = ttk.Combobox(parent,state="readonly",values=list(values),width=width,
                         font=("Segoe UI",-14))
    field.current(index)
    return field


class Room:
    def __init__(self,root):
        self.root = root
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = self.timer = None
        self.running = False
        root.title("WallWar  •  Phòng đấu bot")
        root.configure(bg=BG)
        root.geometry(f"{min(1140,root.winfo_screenwidth()-40)}x{min(810,root.winfo_screenheight()-90)}")
        root.minsize(840,640)
        root.protocol("WM_DELETE_WINDOW",self.close)
        bar = tk.Frame(root,bg=NAVY,padx=18,pady=11)
        bar.pack(fill="x")
        label(bar,"WALLWAR    /    Phòng đấu bot",18,"white",True).pack(side="left")
        label(bar,"Ngoại tuyến    •    18 sân",14,"#c6dcff").pack(side="right")
        body = tk.Frame(root,bg=BG,padx=12,pady=10)
        body.pack(fill="both",expand=True)
        panel = tk.Frame(body,bg=BG,width=342)
        panel.pack(side="right",fill="y",padx=(12,0))
        panel.pack_propagate(False)
        self.cv = tk.Canvas(body,bg="white",highlightthickness=0)
        self.cv.pack(fill="both",expand=True)
        setup = card(panel)
        self.teams = []
        for i,(title,color) in enumerate((("●  Xanh",MINE),("●  Đỏ",OPP))):
            line = row(setup,3)
            label(line,title,15,color,True).pack(side="left")
            default = "atlas" if i == 0 else "basic"
            bot = combo(line,BOTS.values(),list(BOTS).index(default),22)
            bot.pack(side="right")
            self.teams.append(bot)
        line = row(setup,(9,2))
        label(line,"Bản đồ",14,INK,True).pack(side="left")
        self.map = combo(line,MAPS,width=7)
        self.map.pack(side="left",padx=(7,0))
        self.turns = combo(line,range(60,201,10),4,5)
        self.turns.pack(side="right")
        label(line,"Lượt",14,INK,True).pack(side="right",padx=7)
        self.detail = label(setup,"",13,MUTED,wraplength=312,justify="left")
        self.detail.pack(anchor="w",pady=4)
        line = row(setup,3)
        self.first = combo(line,["Xanh đi trước","Đỏ đi trước"],width=14)
        self.first.pack(side="left")
        self.speed = combo(line,SPEED,1,8)
        self.speed.pack(side="right")
        label(line,"Tốc độ",13).pack(side="right",padx=6)
        self.config = self.teams+[self.map,self.turns,self.first]
        for widget in self.config:
            widget.bind("<<ComboboxSelected>>",self.reset)
        self.start = tk.Button(setup,text="Bắt đầu",command=self.toggle,fg="white",bg=MINE,
                               activebackground="#154eb5",activeforeground="white",relief="flat",
                               font=("Segoe UI",-16,"bold"),cursor="hand2",pady=5)
        self.start.pack(fill="x",pady=(10,6))
        line = row(setup)
        self.single = ttk.Button(line,text="Đi 1 lượt",command=self.step)
        self.single.pack(side="left",fill="x",expand=True)
        ttk.Button(line,text="Trận mới",command=self.reset).pack(side="left",fill="x",expand=True,padx=4)
        self.return_leg = ttk.Button(line,text="Lượt về",command=self.reverse)
        self.return_leg.pack(side="left",fill="x",expand=True)

        result = card(panel)
        line = row(result)
        self.phase = label(line,"",16,INK,True)
        self.phase.pack(side="left")
        self.counter = label(line,"",14,MUTED)
        self.counter.pack(side="right")
        self.progress = ttk.Progressbar(result)
        self.progress.pack(fill="x",pady=8)
        table = row(result)
        table.columnconfigure(0,weight=1)
        self.stats = []
        for y,title in enumerate(("Điểm số","Tường  ×10","Lãnh thổ  ×30","Lâu đài  ×100")):
            label(table,title,14,INK if not y else MUTED,not y).grid(row=y,column=0,sticky="w")
            cells = []
            for i,color in enumerate((MINE,OPP),1):
                table.columnconfigure(i,minsize=80)
                item = label(table,"",22 if not y else 14,color,True)
                item.grid(row=y,column=i,pady=1)
                cells.append(item)
            self.stats.append(cells)
        self.plot = tk.Canvas(panel,height=145,bg="white",highlightthickness=0)
        self.plot.pack(fill="both",expand=True)
        self.reset()
        self.cv.bind("<Configure>",lambda e:self.render())
        self.plot.bind("<Configure>",lambda e:self.graph())

    def reset(self,event=None):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if self.pending is not None:
            self.pending.cancel()
            self.pending = None
        self.running = False
        for w in self.config:
            w.configure(state="readonly")
        m = MAPS[self.map.get()]
        self.detail["text"] = f"{m['width']} × {m['height']}   ·   {m['mason']} thợ   ·   {m['castles']} thành   ·   {m['ponds']} ao"
        self.game = Duel(self.map.get(),[list(BOTS)[w.current()] for w in self.teams],
                         self.first.current()+1,int(self.turns.get()))
        for side,bot in zip(("Xanh","Đỏ"),self.game.bots):
            if isinstance(bot,AOuter) and not bot.active:
                self.detail["text"] = f"{side} không ở A ngoài → dùng Cơ bản"
        self.render()

    def reverse(self):
        self.first.current(1-self.first.current())
        self.reset()
        self.toggle()

    def toggle(self):
        if self.game.done:
            self.reset()
        self.running = not self.running
        if self.running and self.pending is None:
            self.step()
        elif self.timer is not None and not self.running and self.pending is None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.render()

    def step(self):
        self.timer = None
        if self.game.done or self.pending is not None:
            return
        for w in self.config:
            w.configure(state="disabled")
        # Máy tính tìm nước trên luồng riêng, Tk vẫn xử lý nút tạm dừng.
        self.pending = self.pool.submit(self.game.think)
        self.single.configure(state="disabled")
        self.timer = self.root.after(12,self.finish)

    def finish(self):
        if not self.pending.done():
            self.timer = self.root.after(15,self.finish)
            return
        future,self.pending,self.timer = self.pending,None,None
        try:
            self.game.apply(future.result())
        except Exception as exc:
            self.running = False
            self.render()
            messagebox.showerror("Không thực hiện được lượt",str(exc))
            return
        if self.game.done:
            self.running = False
            for w in self.config:
                w.configure(state="readonly")
        self.render()
        if self.running:
            self.timer = self.root.after(SPEED[self.speed.get()],self.step)

    def graph(self):
        cv = self.plot
        cv.delete("all")
        w,h = cv.winfo_width(),cv.winfo_height()
        if h<55 or w<60:
            return
        cv.create_text(14,15,text="Điểm theo lượt",anchor="w",fill=MUTED,font=("Segoe UI",-13,"bold"))
        scale = max(1,max(max(pair) for pair in self.game.points))
        for i in range(3):
            y = 32+(h-44)*i/2
            cv.create_line(12,y,w-12,y,fill=BG)
        for i,color in enumerate((MINE,OPP)):
            coords = [(12+t*(w-24)/self.game.info["turns"],h-12-pair[i]*(h-44)/scale)
                      for t,pair in enumerate(self.game.points)]
            if len(coords)>1:
                cv.create_line(coords,fill=color,width=2)

    def render(self):
        g = self.game
        if g.turn and not any(isinstance(b,AOuter) and not b.active for b in g.bots):
            info = [side+" · "+b.summary for side,b in zip(("Xanh","Đỏ"),g.bots)
                    if isinstance(b,Atlas)]
            if info:
                self.detail["text"] = "\n".join(info)
        App.paint(self,g.board)
        self.graph()
        self.progress.configure(value=g.turn,maximum=g.info["turns"])
        self.counter["text"] = f"Lượt {g.turn}/{g.info['turns']}"
        blue,red = g.points[-1]
        a,b = breakdown(g.board)
        for line,values in zip(self.stats,[(blue,red),*zip(a,b)]):
            for item,value in zip(line,values):
                item["text"] = str(value)
        if g.done:
            title = "Xanh thắng" if blue>red else "Đỏ thắng" if red>blue else "Bằng điểm"
        elif g.turn==0 and not self.running:
            title = "Sẵn sàng"
        else:
            title = "Lượt xanh" if g.side==1 else "Lượt đỏ"
        self.phase["text"] = title
        self.start["text"] = ("Đấu lại" if g.done else "Tạm dừng" if self.running else
                              "Tiếp tục" if g.turn else "Bắt đầu")
        self.single.configure(state="disabled" if self.running or g.done or self.pending else "normal")
        self.return_leg.configure(state="normal" if g.done else "disabled")

    def close(self):
        if self.pending:
            self.pending.cancel()
        self.pool.shutdown(wait=False)
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    Room(window)
    window.mainloop()
