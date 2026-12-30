"""Thư viện trận đấu ngoại tuyến. Đồng bộ chỉ dùng GET."""
import json
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from api import Api
from gui import App
from model import scores
from score_history import replay

FOLDER = Path(__file__).resolve().parents[3] / "Tran-da-luu"


def save(info,logs,turn,names,score,match=None,map_name=""):
    FOLDER.mkdir(exist_ok=True)
    path = FOLDER / f"van-{int(info['id'])}.json"
    config = {k:info[k] for k in ("id","board","turns","bonus","first")}
    data = dict(info=config,logs=logs,turn=turn,names=names,score=score,match=match,map=map_name)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")
    tmp.replace(path)


def save_live(info,data):
    opponent = info.get("opponent","")
    if not opponent or opponent.lower().startswith("bot (") or not data.get("logs"):
        return False
    path = FOLDER / f"van-{int(info['id'])}.json"
    if not path.exists():
        save(info,data["logs"],data["turn"],["Bạn",opponent],scores(info,data["board"]))
    return True


def sync(api):
    code,overview = api.req("GET","/api/team/overview")
    if code!=200:
        return f"Không đọc được lịch sử đội ({code})"
    count = errors = 0
    for m in overview["matches"]:
        if m.get("botLevel") or any(m[k].get("bot") for k in ("team1","team2")):
            continue
        for gid,status in zip(m["gameIds"],m["gameStatus"]):
            if status!="finished":
                continue
            code,r = api.req("GET",f"/api/public/games/{int(gid)}/replay")
            if code!=200:
                errors+=1
                continue
            order = ("team1","team2") if r["firstTeam"]=="team1" else ("team2","team1")
            names = [m[k]["name"] for k in order]
            totals = [r["score"][k]["total"] for k in ("first","second")]
            save(dict(r["config"],id=gid,first=True),r["logs"],r["finalTurn"],
                 names,totals,m["id"],m.get("mapName",""))
            count+=1
    return f"Đã đồng bộ {count} ván gặp đội khác. Lỗi tải {errors} ván."


class Library:
    def __init__(self,root,server,token):
        self.root = root
        self.server = server
        self.timer = None
        self.frames = []
        root.title("WallWar  •  Trận đã lưu")
        root.geometry("840x690")
        self.combo = ttk.Combobox(root,state="readonly")
        self.combo.pack(fill="x",padx=10,pady=8)
        self.combo.bind("<<ComboboxSelected>>",self.load)
        login = ttk.Frame(root,padding=6)
        login.pack(fill="x")
        ttk.Label(login,text="Token đội").pack(side="left")
        self.secret = ttk.Entry(login,show="*",width=32)
        self.secret.insert(0,token)
        self.secret.pack(side="left",padx=6)
        self.button = ttk.Button(login,text="Đồng bộ trận gặp đội khác",command=self.download)
        self.button.pack(side="left")
        ttk.Button(login,text="Làm mới",command=self.refresh).pack(side="right")
        self.notice = ttk.Label(root,text="Đọc bản lưu không cần mạng. Nên đồng bộ ngoài giờ thi đấu.")
        self.notice.pack()
        self.score = ttk.Label(root,font=("Segoe UI",12,"bold"))
        self.score.pack(pady=5)
        bottom = ttk.Frame(root,padding=8)
        bottom.pack(side="bottom",fill="x")
        self.play = ttk.Button(bottom,text="Phát lại",command=self.toggle)
        self.play.pack(side="left")
        self.slider = tk.Scale(bottom,from_=0,to=1,orient="horizontal",showvalue=False,command=self.draw)
        self.slider.pack(side="left",fill="x",expand=True,padx=10)
        self.turn = ttk.Label(bottom,width=16)
        self.turn.pack(side="right")
        self.cv = tk.Canvas(root,bg="white",highlightthickness=0)
        self.cv.pack(fill="both",expand=True,padx=8)
        self.cv.bind("<Configure>",self.draw)
        self.refresh()

    def download(self):
        token = self.secret.get().strip()
        if not token:
            self.notice.configure(text="Nhập token để tải lịch sử.")
            return
        self.button.configure(state="disabled")
        self.notice.configure(text="Đang tải các ván đã kết thúc…")
        result = []
        def worker():
            try:
                result.append(sync(Api(self.server,token)))
            except Exception as exc:
                result.append(f"Không đồng bộ được ({type(exc).__name__}). Kiểm tra token và mạng.")
        def poll():
            if not result:
                self.root.after(150,poll)
                return
            self.button.configure(state="normal")
            self.notice.configure(text=result[0])
            self.refresh()
        threading.Thread(target=worker,daemon=True).start()
        poll()

    def refresh(self):
        self.items = []
        titles = []
        for path in sorted(FOLDER.glob("van-*.json"),key=lambda p:p.stat().st_mtime,reverse=True):
            try:
                d = json.loads(path.read_text(encoding="utf8"))
                a,b = d["names"]
                x,y = d["score"]
                prefix = f"Trận #{d['match']} · {d['map']} · " if d.get("match") else ""
                titles.append(f"{prefix}Ván #{d['info']['id']} · {a} {x} – {y} {b}")
                self.items.append(d)
            except (OSError,KeyError,ValueError,TypeError):
                continue
        self.combo["values"] = titles
        if titles:
            self.combo.current(0)
            self.load()
        else:
            self.score.configure(text="Chưa có ván nào. Bấm Đồng bộ để tìm trận cũ.")

    def load(self,event=None):
        self.stop()
        self.data = d = self.items[self.combo.current()]
        self.frames = [d["info"]["board"]]
        try:
            replay(d["info"],self.frames[0],None,0,d["turn"],d["logs"],self.frames)
        except (KeyError,IndexError,TypeError):
            self.frames = []
            self.cv.delete("all")
            self.score.configure(text="Nhật ký thiếu lượt. Hãy đồng bộ lại.")
            return
        self.slider.configure(to=d["turn"])
        self.slider.set(0)
        self.draw()

    def draw(self,*args):
        if not self.frames:
            return
        i = min(self.slider.get(),len(self.frames)-1)
        board = self.frames[i]
        App.paint(self,board)
        a,b = self.data["names"]
        x,y = scores(self.data["info"],board)
        if i==self.data["turn"]:
            x,y = self.data["score"]
        self.score.configure(text=f"Xanh · {a}    {x}   –   {y}    {b} · Đỏ")
        self.turn.configure(text=f"Lượt {i}/{self.data['turn']}")

    def stop(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.timer = None
        self.play.configure(text="Phát lại")

    def toggle(self):
        if not self.frames:
            return
        if self.timer is not None:
            self.stop()
            return
        if self.slider.get()>=len(self.frames)-1:
            self.slider.set(0)
        self.play.configure(text="Tạm dừng")
        def advance():
            if self.slider.get()>=len(self.frames)-1:
                self.stop()
                return
            self.slider.set(self.slider.get()+1)
            self.timer = self.root.after(450,advance)
        self.timer = self.root.after(450,advance)
