"""Bảng theo dõi ván đấu. Tk chỉ đọc trạng thái và thay cấu hình theo ID."""
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from model import CASTLE, POND, scores
from runner import Settings, delay_limit, send_time, STYLES
from strategy import NOTES
from score_chart import ScoreChart

MINE, OPP = "#1f6feb", "#d1242f"
BG, INK, MUTED, NAVY = "#edf2f8", "#152844", "#52657e", "#10213d"
GREEN = "#07765d"


def breakdown(board):
    """Số tường, ô lãnh thổ và lâu đài. Ô chung được tính cho cả hai bên."""
    result = []
    for team in (1,2):
        walls = sum(row.count(team) for row in board.get("walls") or [])
        land = castles = 0
        for y,row in enumerate(board.get("territories") or []):
            for x,value in enumerate(row):
                if value & team:
                    land += 1
                    castles += board["structures"][y][x] == CASTLE
        result.append((walls,land,castles))
    return result


def label(parent, text="", size=14, color=INK, bold=False, **kw):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=color, padx=0, pady=0,
                    font=("Segoe UI", -size, "bold" if bold else "normal"), **kw)


def row(parent, pad=0):
    line = tk.Frame(parent, bg=parent["bg"])
    line.pack(fill="x", pady=pad)
    return line


def card(parent):
    box = tk.Frame(parent, bg="white", padx=16, pady=12,
                   highlightbackground="#dae3ef", highlightthickness=1)
    box.pack(fill="x", pady=(0,9))
    return box


class App:
    def __init__(self, root, bot):
        self.root, self.bot = root, bot
        self.selected = None
        self.manual_pick = False
        self.last_frame = None
        root.title("WallWar  •  Điều khiển bot Python")
        root.configure(bg=BG)
        root.minsize(830,650)
        root.geometry(f"{min(1160,root.winfo_screenwidth()-40)}x{min(820,root.winfo_screenheight()-90)}")

        header = tk.Frame(root, bg=NAVY, padx=16, pady=11)
        header.pack(fill="x")
        label(header,"WALLWAR",19,"white",True).pack(side="left",padx=(0,24))
        self.combo = ttk.Combobox(header,state="readonly",width=37,font=("Segoe UI",-14))
        self.combo.pack(side="left")
        self.combo.bind("<<ComboboxSelected>>",self.pick)
        self.status = label(header,"",13,"#c8dcff",anchor="e")
        self.status.pack(side="right",fill="x",expand=True,padx=(12,0))

        body = tk.Frame(root,bg=BG,padx=12,pady=12)
        body.pack(fill="both",expand=True)
        side = tk.Frame(body,bg=BG,width=348)
        side.pack(side="right",fill="y",padx=(12,0))
        side.pack_propagate(False)
        self.cv = tk.Canvas(body,bg="white",highlightthickness=0)
        self.cv.pack(fill="both",expand=True)

        box = card(side)
        line = row(box)
        self.phase = label(line,"Chờ ván đấu",17,INK,True)
        self.phase.pack(side="left")
        self.turn = label(line,"—",15,MUTED,True)
        self.turn.pack(side="right")
        self.progress = tk.Canvas(box,height=6,bg="#e2e9f3",highlightthickness=0)
        self.progress.pack(fill="x",pady=(10,7))
        self.meta = label(box,"Đang lấy danh sách ván…",13,MUTED)
        self.meta.pack(anchor="w")

        box = card(side)
        box.columnconfigure(0,weight=1)
        for i in (1,2):
            box.columnconfigure(i,minsize=85)
        heading = tk.Frame(box,bg="white")
        heading.grid(row=0,column=0,sticky="w")
        label(heading,"Điểm số",16,INK,True).pack(side="left")
        help_button = label(heading,"?",13,MINE,True,width=2,cursor="hand2")
        help_button.configure(bg="#eaf2ff")
        help_button.pack(side="left",padx=(7,0))
        self.chart = ScoreChart(root,help_button)
        self.totals = []
        for i,(name,color) in enumerate((("Bạn",MINE),("Đối thủ",OPP)),1):
            label(box,name,14,color,True).grid(row=0,column=i)
            self.totals.append(label(box,"—",25,color,True))
            self.totals[-1].grid(row=1,column=i)
        self.diff = label(box,"",13,GREEN,True)
        self.diff.grid(row=1,column=0,sticky="w")
        tk.Frame(box,bg=BG,height=1).grid(row=2,column=0,columnspan=3,sticky="ew",pady=6)
        self.stats = []
        for i in range(3):
            cells = [label(box,"—",14,MUTED if j==0 else INK,j>0) for j in range(3)]
            for j,cell in enumerate(cells):
                cell.grid(row=i+3,column=j,sticky="w" if j==0 else "",pady=1)
            self.stats.append(cells)

        box = card(side)
        titlebar = row(box)
        label(titlebar,"Chiến thuật",16,INK,True).pack(side="left")
        self.notes = None
        self.notes_button = tk.Button(titlebar,text="ⓘ  Ghi chú",command=self.show_notes,
                                      font=("Segoe UI",-13,"bold"),bg="#eaf2ff",fg=MINE,
                                      relief="flat",cursor="hand2",padx=8,pady=0)
        self.notes_button.pack(side="right")
        self.style = tk.StringVar(value="basic")
        self.style_buttons = {}
        self.choices = choices = row(box,(4,0))
        choices.columnconfigure((0,1),weight=1,uniform="strategy")
        for key,title in STYLES.items():
            parent = titlebar if key=="atlas" else choices
            button = tk.Radiobutton(parent,text=title,value=key,variable=self.style,
                                    command=self.save,anchor="w",font=("Segoe UI",-14),
                                    bg="white",fg=INK,activebackground="#eaf2ff",pady=0)
            if key=="atlas":
                button.pack(side="right",padx=6)
            else:
                i = len(choices.winfo_children())-1
                button.grid(row=i//2,column=i%2,sticky="ew",padx=1,pady=1)
            self.style_buttons[key] = button

        box = card(side)
        line = row(box)
        label(line,"Độ trễ gửi lệnh",16,INK,True).pack(side="left")
        self.delay_text = label(line,"—",16,MINE,True)
        self.delay_text.pack(side="right")
        self.mode = tk.StringVar(value="auto")
        self.early = tk.BooleanVar(value=True)
        line = row(box,(6,2))
        self.controls = []
        for title,value in (("Tự động","auto"),("Chỉnh tay","manual")):
            radio = tk.Radiobutton(line,text=title,value=value,variable=self.mode,bg="white",
                                   fg=INK,activebackground="white",font=("Segoe UI",-14),command=self.save)
            radio.pack(side="left",padx=(0,14))
            self.controls.append(radio)
        self.slider = tk.Scale(box,from_=0,to=1,resolution=.1,orient="horizontal",showvalue=False,
                               bg="white",troughcolor="#d8e5fb",activebackground=MINE,
                               sliderlength=18,width=13,highlightthickness=0,command=self.save)
        self.slider.pack(fill="x")
        line = row(box)
        label(line,"0 giây",12,MUTED).pack(side="left")
        self.limit = label(line,"",12,MUTED)
        self.limit.pack(side="right")
        check = tk.Checkbutton(box,text="Gửi trước trong lượt đối thủ",variable=self.early,
                               bg="white",activebackground="white",fg=INK,
                               font=("Segoe UI",-14),command=self.save)
        check.pack(anchor="w",pady=(4,2))
        self.controls.append(check)
        self.controls.extend(self.style_buttons.values())
        self.hint = label(box,"",13,MUTED,wraplength=308,justify="left",height=2,anchor="w")
        self.hint.pack(fill="x")

        box = card(side)
        self.queue = label(box,"Chưa có lệnh",15,INK,True,anchor="w")
        self.queue.pack(fill="x")
        self.log = label(box,"",14,GREEN,anchor="w")
        self.log.pack(fill="x",pady=(4,1))
        self.timing = label(box,"",13,MUTED)
        self.timing.pack(anchor="w")
        self.history = tk.Frame(side,bg=BG)
        self.history.pack(fill="both",expand=True)
        self.entries = []
        for _ in range(5):
            line = row(self.history,2)
            stamp = label(line,"",13,MUTED)
            stamp.pack(side="left",padx=(14,20))
            text = label(line,"",13)
            text.pack(side="left")
            self.entries.append((stamp,text))
        side.bind("<Configure>",self.resize_panel)
        self.enable(False)
        self.tick()

    def show_notes(self):
        """Cửa sổ không chặn, người chơi vẫn đổi chiến thuật khi đang đọc."""
        if self.notes is not None and self.notes.winfo_exists():
            self.notes.lift()
            return
        self.notes = win = tk.Toplevel(self.root)
        win.title("WallWar • Ghi chú chiến thuật")
        win.geometry(f"580x{min(640,win.winfo_screenheight()-100)}")
        win.transient(self.root)
        win.bind("<Escape>",lambda event:win.destroy())
        top = tk.Frame(win,bg=NAVY,padx=18,pady=12)
        top.pack(fill="x")
        label(top,"Ghi chú chiến thuật",18,"white",True).pack(side="left")
        ttk.Button(top,text="Đóng",command=win.destroy).pack(side="right")
        scroll = ttk.Scrollbar(win)
        scroll.pack(side="right",fill="y")
        page = tk.Text(win,wrap="word",font=("Segoe UI",-15),bg="white",fg=INK,
                       padx=20,pady=12,borderwidth=0,yscrollcommand=scroll.set)
        page.pack(fill="both",expand=True)
        scroll.configure(command=page.yview)
        page.tag_configure("name",font=("Segoe UI",-16,"bold"),foreground=MINE,
                           spacing1=8,spacing3=2)
        def show(detail=False):
            page.configure(state="normal")
            page.delete("1.0","end")
            if detail:
                guide = Path(__file__).with_name("CHIEN-THUAT-ATLAS-24.txt")
                try:
                    page.insert("end",guide.read_text(encoding="utf-8-sig"))
                except OSError:
                    page.insert("end","Không mở được "+guide.name)
                page.configure(font=("Consolas",-14))
                win.geometry(f"{min(940,win.winfo_screenwidth()-60)}x{min(730,win.winfo_screenheight()-100)}")
            else:
                page.configure(font=("Segoe UI",-15))
                for key,name in STYLES.items():
                    page.insert("end",name+"\n","name")
                    page.insert("end",NOTES[key]+"\n")
            toggle.configure(text="Tất cả chiến thuật" if detail else "Đọc Atlas 24",
                             command=lambda:show(not detail))
            page.yview_moveto(0)
            page.configure(state="disabled")
        toggle = ttk.Button(top)
        toggle.pack(side="right",padx=6)
        show()

    def resize_panel(self,event):
        # Ưu tiên các nút gửi và thông tin phản hồi trên màn hình thấp.
        compact = event.height < 785
        small = event.height < 710
        columns = 2
        for i,button in enumerate(self.choices.winfo_children()):
            button.configure(font=("Segoe UI",-13 if small else -14))
            button.grid_configure(row=i//columns,column=i%columns,
                                  pady=0 if small else 1)
        for box in event.widget.winfo_children():
            if box != self.history:
                box.configure(pady=1 if small else 3 if compact else 12)
                box.pack_configure(pady=(0,3 if compact else 9))
        if small:
            self.hint.pack_forget()
        elif not self.hint.winfo_manager():
            self.hint.pack(fill="x")

    def pick(self, event):
        self.manual_pick = True
        self.select_game()

    def enable(self, enabled):
        for control in self.controls:
            control.configure(state="normal" if enabled else "disabled")
        for key,button in self.style_buttons.items():
            chosen = key == self.style.get()
            button.configure(bg="#eaf2ff" if chosen else "white",fg=MINE if chosen else INK)
        manual = self.mode.get()=="manual"
        self.slider.configure(state="normal" if enabled and manual else "disabled")
        self.delay_text["text"] = (f"{self.slider.get():.1f} giây" if manual else "Sớm nhất") if enabled else "—"
        self.hint["text"] = ("Tính từ khi nhận lượt của bạn. Bot giảm độ trễ nếu sắp hết giờ."
                             if manual else "Gửi ngay khi tính xong và API còn lượt yêu cầu.")

    def save(self, *args):
        if self.selected is None:
            return
        game = self.bot.games[self.selected]
        if game["done"]:
            return
        delay = self.slider.get() if self.mode.get()=="manual" else None
        self.bot.settings[self.selected] = Settings(delay,self.early.get(),self.style.get())
        self.enable(True)

    def select_game(self):
        games = list(self.bot.games.values())
        names = [f"Ván #{g['info']['id']}   ·   {g['info'].get('opponent','')}" for g in games]
        if not games:
            return None
        if list(self.combo["values"])!=names:
            self.combo["values"] = names
        i = self.combo.current()
        if not self.manual_pick:
            i = next((j for j,g in enumerate(games) if g.get("checked") and not g["done"]),
                     next((j for j,g in enumerate(games) if not g["done"]),len(games)-1))
        if i<0:
            i = 0
        if i != self.combo.current():
            self.combo.current(i)
        g = games[i].copy()
        key = g["info"]["id"]
        if self.selected != key:
            self.selected = key
            self.last_frame = None
            cfg = self.bot.config(g)
            self.style.set(cfg.style)
            limit = delay_limit(g["info"])
            self.mode.set("auto" if cfg.delay is None else "manual")
            self.early.set(cfg.early)
            self.limit["text"] = f"{limit:g} giây"
            self.slider.configure(state="normal",to=limit)
            self.slider.set(cfg.delay or 0)
            self.enable(not g["done"])
        return g

    def tick(self):
        g = self.select_game()
        self.status["text"] = self.bot.msg
        if g:
            self.display(g)
        elif self.last_frame != self.cv.winfo_width():
            self.last_frame = self.cv.winfo_width()
            self.cv.delete("all")
            self.cv.create_text(self.cv.winfo_width()/2,self.cv.winfo_height()/2,
                                text="Đang chờ ván đấu",fill=MUTED,font=("Segoe UI",-18))
        self.root.after(150,self.tick)

    def display(self,g):
        self.chart.update(g)
        info,b = g["info"],g["board"]
        finished,total = g["turn"],info["turns"]
        current = min(total,finished+1) if g.get("checked") else 0
        self.phase["text"] = g["status"]
        self.turn["text"] = f"Lượt {current}/{total}"
        self.progress.delete("all")
        self.progress.create_rectangle(0,0,self.progress.winfo_width()*finished/max(1,total),6,
                                       fill=MINE,outline="")
        order = "Đi trước" if info["first"] else "Đi sau"
        self.meta["text"] = f"{order}   ·   {info.get('turnSeconds','?')} giây/lượt   ·   {b['mason']} thợ   ·   {b['width']} × {b['height']}"
        if g["done"]:
            self.enable(False)
            self.hint["text"] = "Ván đã kết thúc. Chọn ván đang chờ hoặc đang chơi để chỉnh thời gian gửi."
        frame = (finished,self.cv.winfo_width(),self.cv.winfo_height(),bool(g.get("checked")))
        if frame != self.last_frame:
            self.last_frame = frame
            self.paint(b)
            a,z = scores(info,b)
            self.totals[0]["text"],self.totals[1]["text"] = str(a),str(z)
            self.diff.configure(text=f"{a-z:+} điểm" if a!=z else "Bằng điểm",fg=GREEN if a>=z else OPP)
            ours,theirs = breakdown(b)
            for i,(title,key) in enumerate((("Tường","wall"),("Lãnh thổ","territory"),("Lâu đài","castle"))):
                name,one,two = self.stats[i]
                name["text"] = f"{title}  ×{info['bonus'][key]}"
                one["text"],two["text"] = str(ours[i]),str(theirs[i])

        p = g.get("pending")
        cfg = self.bot.config(g)
        if cfg.style == "atlas" and not g["done"]:
            self.hint["text"] = g["atlas"].summary if g.get("atlas") else "Atlas 24 · Chờ nhận diện sân…"
        if cfg.style == "a_outer" and not g["done"]:
            self.hint["text"] = g["outer"].summary if g.get("outer") else "Chờ nhận diện vị trí xuất phát…"
        if g["done"]:
            message = "Đã kết thúc gửi lệnh"
        elif g.get("sending"):
            message = f"Đang gửi lượt {g['sending']}…"
        elif p:
            wait = send_time(p,cfg)-time.monotonic()
            message = f"Gửi lượt {p.target} sau {wait:.1f} giây" if wait>0 else f"Chờ API  ·  Lượt {p.target}"
        elif g["status"]=="Lượt đối thủ" and not cfg.early:
            message = "Chờ đến lượt bạn"
        else:
            message = "Chờ cập nhật từ server"
        self.queue["text"] = message
        self.log.configure(text=g["log"] or "Chưa gửi lệnh",fg=GREEN if g.get("http")==200 else MUTED if not g["log"] else OPP)
        self.timing["text"] = (f"Phản hồi {g['rtt']*1000:.0f} ms   ·   Tổng {g['elapsed']:.2f} giây"
                               if "rtt" in g else "Thời gian phản hồi  —")
        previous = g.get("history",())[1:]
        for i,(stamp,line) in enumerate(self.entries):
            if i<len(previous) and (i+1)*(line.winfo_reqheight()+4)<=self.history.winfo_height():
                when,text,code = previous[i]
                stamp["text"] = when
                line.configure(text=text,fg=INK if code==200 else OPP)
            else:
                stamp["text"] = line["text"] = ""

    def draw(self,g):
        """Giao diện phòng tập dùng chung hàm vẽ, không cần kết nối server."""
        info,b = g["info"],g["board"]
        me,opp = scores(info,b)
        self.info["text"] = f"Lượt {g['turn']}/{info['turns']} · {g['status']} · Điểm {me} - {opp}"
        self.paint(b)

    def paint(self,b):
        cv = self.cv
        cv.delete("all")
        w, h = b["width"], b["height"]
        size = max(4, min(cv.winfo_width() / w, cv.winfo_height() / h))
        left = (cv.winfo_width()-size*w)/2
        top = (cv.winfo_height()-size*h)/2
        for y in range(h):
            for x in range(w):
                x0, y0 = left + x * size, top + y * size
                t = b["territories"][y][x] if b.get("territories") else 0
                fill = {0: "white", 1: "#cfe0fb", 2: "#f8d0d3", 3: "#e3d3f5"}[t]
                if b["structures"][y][x] == POND:
                    fill = "#9dd6e5"
                cv.create_rectangle(x0, y0, x0 + size, y0 + size, fill=fill, outline="#cbd5e1")
                wall = b["walls"][y][x] if b.get("walls") else 0
                if wall:
                    p = size * 0.12
                    cv.create_rectangle(x0 + p, y0 + p, x0 + size - p, y0 + size - p, fill=MINE if wall == 1 else OPP, outline="")
                if b["structures"][y][x] == CASTLE:
                    cv.create_text(x0 + size / 2, y0 + size / 2, text="♜", fill="#b8860b", font=("Segoe UI Symbol", -max(6,int(size * 0.62))))
                m = b["masons"][y][x]
                if m:
                    p = size * 0.18
                    cv.create_oval(x0 + p, y0 + p, x0 + size - p, y0 + size - p, fill=MINE if m > 0 else OPP, outline="white", width=2)
                    cv.create_text(x0 + size / 2, y0 + size / 2, text=str(abs(m)), fill="white", font=("Segoe UI", -max(6,int(size * 0.37)), "bold"))
