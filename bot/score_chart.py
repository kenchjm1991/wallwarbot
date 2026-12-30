"""Biểu đồ nổi trên bàn cờ, không mở cửa sổ mới hay gọi thêm API."""
import tkinter as tk

INK, GRAY = "#142945", "#526984"
BLUE, RED = "#1865db", "#d22e47"
WIDTH, HEIGHT = 450, 260
LEFT, RIGHT, TOP, BASE = 56, WIDTH-22, 88, HEIGHT-46


def tick_size(peak):
    unit = 1
    while True:
        for scale in (1, 2, 5):
            if 4 * scale * unit >= peak:
                return scale * unit
        unit *= 10


class ScoreChart:
    def __init__(self, root, button):
        self.root, self.button = root, button
        self.canvas = tk.Canvas(root, bg="white", highlightthickness=1,
                                highlightbackground="#aebfd6", cursor="crosshair")
        self.timer = None
        self.game = None
        self.visible = False
        self.cursor = None
        button.bind("<Enter>", self.show)
        button.bind("<Leave>", self.leave)
        self.canvas.bind("<Enter>", self.cancel)
        self.canvas.bind("<Leave>", self.leave)
        self.canvas.bind("<Motion>", self.hover)
        root.bind("<Escape>", self.hide, add="+")

    def cancel(self, event=None):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None

    def leave(self, event=None):
        self.cancel()
        self.timer = self.root.after(220, self.hide)

    def hide(self, event=None):
        self.cancel()
        self.canvas.place_forget()
        self.visible = False
        self.cursor = None
        self.button.configure(bg="#eaf2ff", fg=BLUE)

    def update(self, game):
        old = self.game
        self.game = game
        if not self.visible:
            return
        if not old or old["info"]["id"] != game["info"]["id"]:
            self.cursor = None
        self.position()
        if not old or old.get("points") is not game.get("points") or old["info"]["id"] != game["info"]["id"]:
            self.draw()

    def position(self):
        x = self.button.winfo_rootx() - self.root.winfo_rootx() - WIDTH - 3
        y = self.button.winfo_rooty() - self.root.winfo_rooty() - 20
        self.canvas.place(x=max(2,x), y=max(2,min(y,self.root.winfo_height()-HEIGHT-3)),
                          width=WIDTH, height=HEIGHT)
        tk.Misc.tkraise(self.canvas)

    def show(self, event=None):
        self.cancel()
        self.visible = True
        self.button.configure(bg=BLUE, fg="white")
        self.position()
        self.draw()

    def text(self, x, y, value, size=12, color=GRAY, bold=False, anchor="w", tag="base"):
        self.canvas.create_text(x,y,text=value,anchor=anchor,fill=color,tags=tag,
                                font=("Segoe UI",-size,"bold" if bold else "normal"))

    def draw(self):
        cv = self.canvas
        cv.delete("all")
        self.text(18,21,"Điểm theo lượt",17,INK,True)
        self.points = self.game.get("points",{}) if self.game else {}
        if not self.points:
            self.text(WIDTH/2,HEIGHT/2,"Đang chờ điểm từ server…",14,anchor="center")
            return
        self.turns = sorted(self.points)
        self.total = max(self.game["info"]["turns"],1)
        self.unit = tick_size(max(4,max(max(pair) for pair in self.points.values())))
        self.text(155,22,f"Ván #{self.game['info']['id']}",13)
        for i in range(5):
            y = self.y(i*self.unit)
            cv.create_line(LEFT,y,RIGHT,y,fill="#e0e7f0")
            self.text(LEFT-9,y,str(i*self.unit),anchor="e")
            t = round(i*self.total/4)
            self.text(self.x(t),BASE+13,str(t),anchor="center")
        gap = False
        for team,color in enumerate((BLUE,RED)):
            for a,b in zip(self.turns,self.turns[1:]):
                x,y = self.x(a),self.y(self.points[a][team])
                u,v = self.x(b),self.y(self.points[b][team])
                if b > a+1:
                    gap = True
                    cv.create_line(x,y,u,v,fill=color,dash=(3,5))
                else:
                    cv.create_line(x,y,u,y,u,v,fill=color,width=2,joinstyle="round")
        hint = "Nét đứt đánh dấu khoảng thiếu dữ liệu" if gap else "Rê chuột trên biểu đồ để xem điểm từng lượt"
        self.text(LEFT,HEIGHT-12,hint,11)
        self.focus_turn()

    def x(self,turn):
        return LEFT+(RIGHT-LEFT)*turn/self.total

    def y(self,score):
        return BASE-(BASE-TOP)*score/(4*self.unit)

    def hover(self,event):
        if self.points:
            self.cursor = event.x if LEFT<=event.x<=RIGHT and TOP-10<=event.y<=BASE+15 else None
            self.focus_turn()

    def focus_turn(self):
        cv = self.canvas
        cv.delete("focus")
        turn = self.turns[-1] if self.cursor is None else min(self.turns,key=lambda t:abs(self.x(t)-self.cursor))
        pair = self.points[turn]
        x = self.x(turn)
        cv.create_line(x,TOP,x,BASE,fill="#91a3bb",dash=(3,3),tags="focus")
        self.text(WIDTH-18,21,f"Lượt {turn} / {self.total}",14,INK,True,"e","focus")
        for i,(pos,color,name) in enumerate(((20,BLUE,"Bạn"),(148,RED,"Đối thủ"))):
            cv.create_line(pos,54,pos+14,54,width=3,fill=color,tags="focus")
            self.text(pos+20,53,f"{name}  {pair[i]}",15,color,True,tag="focus")
            y = self.y(pair[i])
            r = 6 if not i and pair[0]==pair[1] else 4
            cv.create_oval(x-r,y-r,x+r,y+r,fill=color,outline="white",tags="focus")
        diff = pair[0]-pair[1]
        self.text(WIDTH-18,53,f"{diff:+} điểm" if diff else "Bằng điểm",13,
                  BLUE if diff>0 else RED if diff<0 else GRAY,True,"e","focus")
