"""Các kế hoạch khai cuộc và mô phỏng chung cho luyện tập lẫn thi đấu."""
from collections import deque
import sys
from .profiles import ROOT

# Dùng chung luật mô phỏng của sân tập, không tạo một bản sao dễ lệch luật.
BOSS_DIR = str(ROOT/"bot để test"/"boss_sieu_kho")
if BOSS_DIR not in sys.path:
    sys.path.insert(0,BOSS_DIR)
from text.position import Field, pop
from text.tactics import attack, predict
from text.boss import alternatives

LABELS = ("Cân bằng","Áp sát","Cụm thành","Xây nhanh","Tranh thành",
          "Đột kích","Cơ động","Tiết kiệm","Địa hình","Vành đai","Chia cánh","Cắt đường")
FOCUS = {"home":"Cụm gần nhà","gate":"Cửa sông","core":"Trung tâm",
         "wide":"Vùng rộng","wing":"Hai cánh"}


def distances(f, sources, blocked=0):
    dist = dict.fromkeys(sources,0)
    queue = deque(sources)
    while queue:
        p = queue.popleft()
        for q,_ in f.walk[p]:
            if q not in dist and not f.bit[q] & (f.ponds|blocked):
                dist[q] = dist[p]+1
                queue.append(q)
    return dist


class Plans:
    def __init__(self, board, bonus, profile):
        self.f = f = Field(board,bonus)
        self.profile = profile
        state = f.read(board)
        self.width = board["width"]
        self.h = board["height"]
        self.xy = {p:(x,y) for x,y,p in f.cells}
        self.city = [p for _,_,p in f.cells if f.castles&f.bit[p]]
        self.center = f.square[self.width//2,self.h//2]
        self.us = distances(f,state.men)
        self.them = distances(f,state.foes)
        self.access = {q for p in self.us for q,_ in f.side[p]}
        self.cache = {}
        self.home = self.neighborhoods(state.men,"home")
        self.gates = self.chokes(state)
        focus = profile.focus
        if focus=="gate":
            self.main = self.gates or self.home
        elif focus=="home":
            self.main = self.home
        elif focus=="wing":
            self.main = self.neighborhoods(state.men,"wing")
        else:
            self.main = self.district(focus)
        self.big = self.district("wide")
        self.goals = {8:self.main, 9:self.big, 10:self.home, 11:self.gates}

    def distance(self,p,q):
        x,y = self.xy[p]
        u,v = self.xy[q]
        return max(abs(x-u),abs(y-v))

    def contour(self,p,r):
        """R=1 khép một ô. Mở rộng qua thành sát nhau vì không thể xây lên đó."""
        if (p,r) in self.cache:
            return self.cache[p,r]
        f = self.f
        x,y = self.xy[p]
        self.cache[p,r] = None
        if min(x,y,self.width-1-x,self.h-1-y)<r:
            return None
        area = {p+i+f.stride*j for i in range(1-r,r) for j in range(1-r,r)
                if abs(i)+abs(j)<r}
        todo, rim = list(area),set()
        while todo:
            cell = todo.pop()
            if len(f.side[cell])<4:
                return None
            for q,_ in f.side[cell]:
                if q in area or q in rim:
                    continue
                if f.bit[q]&f.castles or q not in self.access:
                    area.add(q)
                    todo.append(q)
                else:
                    rim.add(q)
        # Điểm tĩnh của một đường bao, chưa trừ tường đã có, chưa tính đối thủ đáp trả.
        castles = sum(bool(f.bit[q]&f.castles) for q in area)
        worth = f.castle*castles + f.land*len(area)
        pressure = sum(max(0,3-self.them.get(q,99)) for q in rim)
        result = sum(f.bit[q] for q in rim), len(rim), worth, pressure
        self.cache[p,r] = result
        return result

    def neighborhoods(self, men, mode):
        result = 0
        for start in men:
            dist = distances(self.f,[start])
            best,choice = 0,0
            cities = sorted(self.city,key=lambda p:dist.get(p,99))
            for c in cities[:6]:
                if c not in dist:
                    continue
                for radius in range(1,self.profile.radius+1):
                    option = self.contour(c,radius)
                    if not option:
                        continue
                    rim,n,worth,risk = option
                    if n > 2*self.profile.opening+3:
                        continue
                    travel = max(0,dist[c]-radius+1)
                    value = worth/(n+2.3*travel+.75*risk+1)
                    if mode=="wing":
                        value *= (1+self.distance(c,self.center)/self.width)
                        value *= 1.3 if abs(self.us.get(c,99)-self.them.get(c,99))<=2 else 1
                    else:
                        value /= 1+.09*dist[c]
                    if value>best:
                        best,choice = value,rim
            result |= choice
        return result

    def district(self,mode):
        best,chosen = 0,0
        points = [self.center]+sorted(self.city,key=lambda p:self.distance(p,self.center))[:18]
        for center in points:
            for radius in range(1,self.profile.radius+4):
                option = self.contour(center,radius)
                if not option:
                    continue
                rim,n,worth,risk = option
                if n>self.profile.opening*4:
                    continue
                cost = n+max(0,self.us.get(center,99)-radius)+.8*risk
                value = worth/(cost+1)
                if mode=="core":
                    value /= 1+.32*self.distance(center,self.center)
                if value>best:
                    best,chosen = value,rim
        return chosen or self.home

    def chokes(self,s):
        """Cửa mà ta tới được trước hoặc cùng lúc và đối thủ khó lách qua."""
        f = self.f
        mask = 0
        for p in s.men:
            dist = distances(f,[p])
            best,q0 = 0,None
            for q,n in dist.items():
                if n>self.profile.opening or n<1 or not f.build&f.bit[q]:
                    continue
                rival = self.them.get(q,99)
                if rival+1<n or rival>self.profile.opening:
                    continue
                water = sum(bool(f.bit[v]&f.ponds) for v,d in f.walk[q])
                score = (water+1)/(1+n+.8*abs(n-rival))
                if score>best:
                    best,q0 = score,q
            if q0 is not None:
                mask |= f.bit[q0]
        return mask

    def moves(self,s,plan,left,age):
        if plan<8:
            return attack(self.f,s,plan,left)
        goal = self.goals[plan] & ~s.walls
        if age >= self.profile.opening or not goal:
            return attack(self.f,s,self.profile.policy,left)
        return attack(self.f,s,1 if plan==11 else 7,left,goal)


def reply(f,s,model,left):
    return predict(f,s) if model==-1 else attack(f,s,model,left)
