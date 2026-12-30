"""A ngoài. Mỗi ván có một AOuter, dùng chung địa hình tĩnh giữa các ván.

Đường di chuyển dùng 8 hướng. Đường bao và thao tác xây/phá chỉ dùng
4 hướng. Ô sông có thể đặt tường nhưng không thể đứng trên đó.
"""
from collections import defaultdict
from functools import lru_cache
from heapq import heappop, heappush
import json
from pathlib import Path
import sys
from typing import NamedTuple

from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, POND, STAY


MAPS = Path(__file__).resolve().parents[3] / "map"
INF = 10000


def flat(rows):
    return tuple(v for row in rows for v in row)


def positions(masons, sign):
    return tuple(sorted((p for p, v in enumerate(masons) if v*sign > 0),
                        key=lambda p: abs(masons[p])))


class Region(NamedTuple):
    inside: frozenset
    rim: frozenset
    castles: frozenset


class Terrain:
    def __init__(self, board):
        self.w = w = board["width"]
        self.cells = cells = flat(board["structures"])
        self.spawn = positions(flat(board["masons"]), 1)
        self.foes = positions(flat(board["masons"]), -1)
        self.castles = {p for p,c in enumerate(cells) if c == CASTLE}
        self.adj = []
        self.walk = []
        for p in range(len(cells)):
            x, y = p%w, p//w
            edges = [(p+dx+w*dy,d) for d,(dx,dy) in enumerate(DIRS)
                     if d and 0 <= x+dx < w and 0 <= y+dy < w]
            self.adj.append(tuple(q for q,d in edges if d%2 == 0))
            self.walk.append([(q,d) for q,d in edges if cells[q] != POND])
        self.regions = self.make_regions()
        self.homes = tuple(self.home(p) for p in self.spawn)

    def dist(self, a, b):
        return max(abs(a%self.w-b%self.w), abs(a//self.w-b//self.w))

    def region(self, seed):
        # Gộp các lâu đài kề nhau vì không thể đặt tường lên lâu đài.
        inside = set(seed)
        todo = list(seed)
        rim = set()
        while todo:
            p = todo.pop()
            if len(self.adj[p]) != 4:
                return None  # Thành sát biên không thể khép kín.
            for q in self.adj[p]:
                if q in inside or q in rim:
                    continue
                if q in self.castles or all(self.cells[r] == POND for r in self.adj[q]):
                    inside.add(q)
                    todo.append(q)
                else:
                    rim.add(q)
        return Region(frozenset(inside), frozenset(rim), frozenset(inside & self.castles))

    def make_regions(self):
        w = self.w
        areas = {}
        # Vòng đơn và các vòng hình thoi tận dụng tường chung giữa nhiều thành.
        for p in range(len(self.cells)):
            margin = min(p%w, p//w, w-1-p%w, w-1-p//w)
            for r in range(min(margin, 4)):
                seed = {p+dx+w*dy for dx in range(-r,r+1) for dy in range(-r,r+1)
                        if abs(dx)+abs(dy) <= r}
                area = self.region(seed)
                if area:
                    areas[area.inside] = area
        # Các thành nằm chéo có thể dùng chung một phần đường bao.
        for p in sorted(self.castles):
            for radius in (1,2):
                group = {q for q in self.castles if self.dist(p,q) <= radius}
                area = self.region(group)
                if area:
                    areas[area.inside] = area
        # Cả đội có thể vòng qua sông để bao trọn cụm trung tâm, thay vì
        # phải phá từng lớp tường ở giữa. Chỉ xét nếu còn đủ lượt phối hợp.
        for radius in range(5,w//2+1):
            area = self.region({p for p in range(w*w)
                                if abs(p%w-w//2)+abs(p//w-w//2) < radius})
            if area:
                areas[area.inside] = area
        return tuple(areas.values())

    def home(self, start):
        # Chọn cụm riêng cho mỗi cánh, không chạy xuyên tâm sang cánh khác.
        local = {p for p in self.castles if len(self.adj[p]) == 4
                 and self.dist(start,p) <= min(3,self.w//5)
                 and self.dist(start,p) <= min(self.dist(q,p) for q in self.spawn)
                 and self.dist(start,p) < min(self.dist(q,p) for q in self.foes)}
        def priority(area):
            return (len(area.castles & local), -len(area.rim),
                    -sum(self.dist(start,p) for p in area.castles))
        return max((a for a in self.regions if a.castles and
                    all(self.dist(start,p) <= min(3,self.w//5) for p in a.castles)),
                   key=priority)


@lru_cache(maxsize=6)
def terrain(width):
    if width not in (11,13,15,17,21,25):
        return None
    path = MAPS / f"A{width}.json"
    return Terrain(json.loads(path.read_bytes())["board"]) if path.exists() else None


class Routes:
    """Tìm đường ít lượt nhất, kể cả phá tường chắn từ cạnh vuông góc."""
    def __init__(self, field, start, enemy=False, reserved=()):
        m = field.map
        cost = self.cost = [INF]*len(m.cells)
        prev = self.prev = {}
        cost[start] = 0
        queue = [(0,start)]
        while queue:
            n,p = heappop(queue)
            if n != cost[p]:
                continue
            for q,d in m.walk[p]:
                if cost[q] <= n+1:
                    continue
                if not enemy and (field.units[q] or (p == start and q in reserved)):
                    continue
                obstacle = field.walls[q] == (1 if enemy else 2)
                if obstacle and d%2:
                    continue
                new = n+1+obstacle
                if new < cost[q]:
                    cost[q] = new
                    prev[q] = (p, DESTROY if obstacle else MOVE, d)
                    heappush(queue,(new,q))

    def path(self, p):
        while p in self.prev:
            yield p
            p = self.prev[p][0]

    def first(self, p):
        while True:
            parent,kind,d = self.prev[p]
            if parent not in self.prev:
                return kind,d,p
            p = parent


class Field:
    def __init__(self, m, game, board):
        self.map = m
        self.units = flat(board["masons"])
        self.men = positions(self.units,1)
        self.foes = positions(self.units,-1)
        self.walls = flat(board["walls"])
        self.land = flat(board["territories"])
        self.mine = {p for p,w in enumerate(self.walls) if w == 1}
        self.enemy = {p for p,w in enumerate(self.walls) if w == 2}
        self.left = (game["turns"]-game.get("turn",0)+1)//2
        self.opening = game.get("turn",0)<18
        self.bonus = game["bonus"]
        self.routes = [Routes(self,p) for p in self.men]
        self.work = set()
        self.moves = set()
        self.targets = set()
        self.risk = {q for p in self.foes for q in m.adj[p]}
        self.avoid = {}

    def threats(self, previous, alerts):
        """Mỗi thợ địch chỉ tính vào một cánh. Đứng yên ở tâm không phải tấn công."""
        attacks = defaultdict(list)
        next_alerts = {}
        m = self.map
        for j,p in enumerate(self.foes):
            route = Routes(self,p,enemy=True)
            old = previous[j] if j < len(previous) else p
            options = []
            for i,home in enumerate(m.homes):
                target = min(home.castles, key=lambda c:route.cost[c])
                eta = route.cost[target]
                near = min(m.dist(p,c) for c in home.castles)
                before = min(m.dist(old,c) for c in home.castles)
                advancing = near < before or (near == before and
                            m.dist(p,m.spawn[i]) < m.dist(old,m.spawn[i]))
                breach = any(q in home.rim and self.walls[q] for q in m.adj[p])
                linger = alerts.get(j,(-1,0))
                fresh = near <= 1 or breach or (advancing and eta <= 2+m.w//7)
                if fresh or (linger[0] == i and linger[1] and near <= before):
                    options.append((eta,near,i,target,2 if fresh else linger[1]-1))
            if options:
                eta,_,i,target,ttl = min(options)
                attacks[i].append((eta,p,route,target))
                next_alerts[j] = (i,ttl)
        return attacks,next_alerts

    def assign(self, attacks):
        """Chặn mỗi hướng trước, rồi mới lấy viện binh từ cánh an toàn."""
        guards, counter = {}, set()
        free = set(range(len(self.men)))
        lanes = sorted(attacks,key=lambda i:(min(a[0] for a in attacks[i]),-len(attacks[i])))
        for wave in range(len(self.men)):
            for i in lanes:
                if wave >= max(1,len(attacks[i])-1) or not free:
                    continue
                home = self.map.homes[i]
                deadline = min(self.left-1, min(a[0] for a in attacks[i])+3, 3+self.map.w//6)
                def arrival(k):
                    return min(self.routes[k].cost[q] for q in home.rim | home.inside)
                available = [k for k in free if arrival(k) <= deadline and
                             (k == i or k not in lanes or k in guards.values())]
                if available:
                    k = min(available,key=lambda k:(arrival(k), k!=i,k))
                    guards[k] = i
                    free.remove(k)
                else:
                    counter.update(free)
        # Thiếu người cứu kịp thì phản công. Các cánh đã xây xong cũng
        # có thể chuyển sang đánh vào vùng đối phương đang bỏ trống.
        for k in free:
            if all(self.land[q]&1 for q in self.map.homes[k].castles):
                counter.add(k)
        return guards,counter & free

    def defensive_jobs(self, i, attacks, route):
        m = self.map
        home = m.homes[i]
        jobs = defaultdict(float)
        for eta,p,incoming,target in attacks[i]:
            for q in incoming.path(target):
                if q in m.castles or self.units[q] < 0:
                    continue
                arrival = min(route.cost[r] for r in m.adj[q])
                if arrival < incoming.cost[q]:
                    # Cửa hẹp có ít lối lách chéo hơn. Ưu tiên chặn trước khi địch tới.
                    jobs[q] += 45 + 10*(8-len(m.walk[q])) + 35*(q in home.rim)
            for q in m.adj[p]:
                if self.walls[q] == 2:
                    jobs[q] += 65
                elif m.cells[q] != POND and q not in m.castles and q in home.rim:
                    jobs[q] += 45
        for q in home.rim:
            jobs[q] += 100 if q in self.enemy or self.land[q]&2 else 52
        if not jobs.keys()-self.mine:
            for q in home.rim:
                for r in m.adj[q]:
                    if r not in home.inside and r not in m.castles and not self.land[r]&1:
                        jobs[r] += 20
        return jobs

    def projects(self):
        """Ước lượng chênh lệch điểm sau khi khép vùng, chưa tính đường tới."""
        land,castle,wall = (self.bonus[k] for k in ("territory","castle","wall"))
        values = [(land+castle*(p in self.map.castles)) *
                  (1-(v&1)+int(bool(v&2))) if p not in self.mine else 0
                  for p,v in enumerate(self.land)]
        plans = {}
        for area in self.map.regions:
            missing = area.rim-self.mine
            capacity = self.left * (len(self.men) if len(area.inside)>25 else 1)
            if not missing or len(missing) > capacity:
                continue
            gain = sum(values[p] for p in area.inside)
            if not gain:
                continue
            breaks = len(missing & self.enemy)
            cost = len(missing)+breaks
            if cost > capacity:
                continue
            gain += wall*cost
            gain += land*sum(int(self.land[p]==2)-int(self.land[p]==1) for p in missing)
            # Một ô bị xây lại hoặc phá ngay sau mỗi lượt sẽ khiến cả vòng
            # không thể khép kín. Tránh cam kết nhiều thợ vào vòng như vậy.
            defended = sum(3*(self.units[q]<0) + (q in self.risk) + self.avoid.get(q,0)
                           for q in area.rim)
            contested = breaks or any(self.land[q]&2 for q in area.inside)
            plans[area] = (missing,gain,cost,defended,contested)
        return plans

    def choose_region(self, k, route, plans, last, counter, free):
        home = self.map.homes[k]
        best,goal = 0,None
        for area,(missing,gain,cost,defended,contested) in plans.items():
            if missing <= self.targets:
                continue
            # Phải đi được tới cạnh đặt tường, không chỉ tới tâm thành.
            steps = min(route.cost[p] for q in missing for p in self.map.adj[q])
            crew = max(1,free) if len(area.inside)>25 else 1
            if steps+cost/crew > self.left:
                continue
            expense = cost + .55*(len(missing)-1) + 1.6*steps + 4*defended
            value = gain / expense
            if area == home and not counter:
                value *= 8
            if area == last:
                value *= 1.65
            if contested:
                value *= 1.45 if counter else 1.15
            if value > best:
                best,goal = value,area
        return goal

    def opportunities(self, plans):
        # Một bức tường có thể khép nhiều ô cùng lúc. Chấm cả cơ hội
        # dọc đường, thay vì đi ngang một thành chỉ còn thiếu một cạnh.
        land,castle,wall = (self.bonus[k] for k in ("territory","castle","wall"))
        jobs = {}
        for q,v in enumerate(self.land):
            if q in self.mine or q in self.map.castles:
                continue
            jobs[q] = wall + land*((v==2)-(v==1))
            if q in self.enemy:
                jobs[q] += sum((land+castle*(p in self.map.castles))*.2
                               for p in self.map.adj[q] if self.land[p]&2)
        for area,(missing,gain,cost,defended,contested) in plans.items():
            if cost > 5:
                continue
            opportunity = (gain-wall*cost) / (cost**1.65)
            for q in missing:
                if q in jobs:
                    jobs[q] += opportunity if len(area.inside)==1 else opportunity*.35
        return jobs

    def sector(self, k, q):
        # Chia theo chiều kim đồng hồ để không bỏ trống một đầu sông.
        w = self.map.w
        x,y = q%w-w//2,q//w-w//2
        if abs(x)>abs(y):
            return k==(1 if x>0 else 2)
        return k==(0 if y<0 else 3)

    def river_opening(self,k,route):
        """A11 có bốn cửa sông. Đứng giữa cửa để xây được ba cạnh
        liên tiếp trước khi địch bịt đường chéo duy nhất bằng một bức tường.
        """
        m = self.map
        w = m.w
        if w != 11 or self.left < 4:
            return None
        mid = w*w//2
        home = m.homes[k]
        inner = {p for p in home.rim if abs(p%w-w//2)+abs(p//w-w//2)==5}
        if (inner-self.mine) & self.avoid.keys():
            return None
        if inner-self.mine:
            return self.action(route,{q:1 for q in inner})
        gate = mid + (-w,1,-1,w)[k]*4
        if route.cost[gate] >= INF or self.walls[gate] == 2:
            return None
        missing = [q for q in m.adj[gate] if m.cells[q]==POND and q not in self.mine]
        if not missing or any(q in self.avoid for q in missing):
            return None
        if self.men[k] == gate:
            return self.action(route,{q:1 for q in missing})
        kind,d,dest = route.first(gate)
        if dest not in self.work and dest not in self.moves:
            (self.moves if kind==MOVE else self.work).add(dest)
            return dict(type=kind,dir=d)

    def action(self, route, jobs):
        best = 0
        choice = None
        for q,weight in jobs.items():
            if q in self.mine or q in self.work or q in self.targets or q in self.map.castles:
                continue
            if self.units[q] < 0 and q not in self.enemy:
                continue
            for p in self.map.adj[q]:
                steps = route.cost[p]
                if steps >= self.left:
                    continue
                if steps:
                    order = route.first(p)
                    if order[0] == DESTROY and order[2] in self.work:
                        continue
                else:
                    dx,dy = q%self.map.w-p%self.map.w,q//self.map.w-p//self.map.w
                    order = (DESTROY if q in self.enemy else BUILD, DIRS.index((dx,dy)),q)
                shared = sum(jobs.get(r,0) >= weight*.8 and r not in self.mine for r in self.map.adj[p])
                score = weight*(1+.15*shared)/(1+steps)
                if self.left > 1:
                    score /= 1+4*self.avoid.get(order[2],0)
                if score > best:
                    best,choice = score,(order,q)
        if not choice:
            return None
        (kind,d,dest),q = choice
        self.targets.add(q)
        (self.moves if kind == MOVE else self.work).add(dest)
        return dict(type=kind,dir=d)

    def orders(self, attacks, guards, counter, last):
        plans = self.projects()
        local = self.opportunities(plans)
        goals = {}
        orders = [None]*len(self.men)
        for k in [*guards,*(i for i in range(len(orders)) if i not in guards)]:
            route = self.routes[k]
            if any(q in self.moves for q,d in self.map.walk[self.men[k]]):
                route = Routes(self,self.men[k],reserved=self.moves)
            if k not in guards and k not in counter and self.opening:
                gate_order = self.river_opening(k,route)
                if gate_order:
                    goals[k] = self.map.homes[k]
                    orders[k] = gate_order
                    continue
            defense = self.defensive_jobs(guards[k],attacks,route) if k in guards else {}
            # Gần địch thì giữ vị trí và kiếm điểm quanh cánh đang thủ.
            jobs = {q:v for q,v in local.items() if v>0 and self.map.dist(q,self.men[k])<=2}
            if any(q not in self.mine and q not in self.targets for q in defense):
                # Viện binh không dừng dọc đường xây lẻ khi đồng đội cần cứu.
                if k != guards[k]:
                    jobs.clear()
                for q,v in defense.items():
                    jobs[q] = jobs.get(q,0)+v
            else:
                area = self.choose_region(k,route,plans,last.get(k),k in counter,len(orders)-len(guards))
                if area:
                    goals[k] = area
                    missing = plans[area][0]
                    weight = 90 if area == self.map.homes[k] and k not in counter else 45
                    for q in missing:
                        split = self.map.w<=13 and len(area.inside)>25 and not guards
                        priority = 4 if split and self.sector(k,q) else 1
                        jobs[q] = max(0,local.get(q,0)) + weight*priority
            orders[k] = self.action(route,jobs)
            if not orders[k]:
                # Cuối ván hoặc bị chặn đường. Lấy điểm ngay, không tự phá đất.
                jobs = {q:2 if w==2 else 1 for q,w in enumerate(self.walls)
                        if w==2 or not self.land[q]&1}
                orders[k] = self.action(route,jobs) or dict(type=STAY,dir=0)
        return orders,goals


class AOuter:
    def __init__(self, initial):
        m = terrain(initial["width"])
        self.active = bool(m and m.cells == flat(initial["structures"]) and
                           set(positions(flat(initial["masons"]),1)) == set(m.spawn))
        self.map = m
        self.previous = m.foes if self.active else ()
        self.alerts = {}
        self.goals = {}
        self.expected = {}
        self.avoid = {}
        self.summary = "A ngoài" if self.active else "Không phải A ngoài → Cơ bản"
        self.turn = None
        self.sim = None

    def compare_raids(self, game, board, field, orders, guards, goals):
        """So điểm sau cả lượt đáp trả. Giữ nguyên quân thủ và thợ đang
        quây nhà đầu ván. Thợ rảnh được thử đường đánh khác nếu lời hơn.
        """
        turn = game.get("turn",0)
        fixed = set(guards)
        if turn < 2*self.map.w:
            fixed.update(i for i,area in goals.items() if area==self.map.homes[i])
        if len(fixed)==len(orders):
            return orders
        # Dùng chung bộ mô phỏng cục bộ với Boss, không đọc lệnh đối thủ.
        folder = MAPS.parent / "bot để test" / "boss_sieu_kho"
        if not (folder/"text"/"position.py").is_file():
            return orders
        if str(folder) not in sys.path:
            sys.path.append(str(folder))
        from text.position import Field as Simulator
        from text.tactics import attack, predict
        if self.sim is None:
            self.sim = Simulator(board,game["bonus"])
        sim = self.sim
        start = sim.read(board)
        left = game["turns"]-turn
        steps = min(field.left,8)
        original = tuple((a["type"],a["dir"]) for a in orders)
        best,choice = None,original
        for style in (None,0,1,2,4,5):
            first = list(original)
            if style is not None:
                other = attack(sim,start,style,field.left)
                used = {start.men[i]+sim.delta[d] for i,(kind,d) in enumerate(original)
                        if i in fixed and kind}
                for k,(kind,d) in enumerate(other):
                    if k in fixed:
                        continue
                    q = start.men[k]+sim.delta[d]
                    if (kind and q in used) or (kind==BUILD and sim.bit[q]&start.enemy):
                        first = None
                        break
                    if kind:
                        used.add(q)
                    first[k] = (kind,d)
                if first is None or tuple(first)==original:
                    continue
            state = start
            for i in range(steps):
                moves = first if not i else attack(sim,state,style or 0,field.left-i)
                after = sim.apply(state,moves)
                if 2*i+1 == left:
                    score = -sim.margin(after)
                    break
                state = sim.apply(after,predict(sim,after))
            else:
                score = sim.margin(state)
            if best is None or score > best:
                best,choice = score,first
        return [dict(type=t,dir=d) for t,d in choice]

    def decide(self, game, board, preview=False):
        if not self.active:
            from strategy import decide
            return decide(dict(game,style="basic"),board)
        turn = game.get("turn",0)
        if not preview and self.turn == turn:
            return self.orders
        field = Field(self.map,game,board)
        field.avoid = {q:n-1 for q,n in self.avoid.items() if n>1}
        for q,wall in self.expected.items():
            if field.walls[q] != wall:
                field.avoid[q] = 5
        attacks,alerts = field.threats(self.previous,self.alerts)
        guards,counter = field.assign(attacks)
        orders,goals = field.orders(attacks,guards,counter,self.goals)
        orders = self.compare_raids(game,board,field,orders,guards,goals)
        if not preview:
            self.turn,self.orders = turn,orders
            self.avoid = field.avoid
            self.expected = {}
            for p,a in zip(field.men,orders):
                if a["type"] in (BUILD,DESTROY):
                    dx,dy = DIRS[a["dir"]]
                    self.expected[p+dx+self.map.w*dy] = int(a["type"]==BUILD)
            self.previous,self.alerts,self.goals = field.foes,alerts,goals
            self.summary = (f"A{self.map.w} ngoài · {sum(map(len,attacks.values()))} địch áp sát"
                            f" · {len(guards)} thủ · {len(counter)} phản công")
        return orders
