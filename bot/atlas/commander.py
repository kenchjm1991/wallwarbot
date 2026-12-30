"""Chia việc cho từng thợ. Phương án phối hợp này phải cạnh tranh với
các phương án khác trong tìm kiếm, không ép cả đội tuân theo một tỉ lệ."""
from model import BUILD, DESTROY, MOVE, STAY
from .core import pop


def command(plans, s, left, broken):
    f = plans.f
    bits = f.bit
    occupied = sum(bits[p] for p in s.foes)
    blocked = f.ponds | s.enemy | occupied | sum(bits[p] for p in s.men)
    todo = f.build & ~s.walls & ~(occupied & ~s.enemy)
    predicted = s.walls
    moves = set()
    orders = []
    roles = []
    danger = {q for p in s.foes for q,_ in f.side[p]}
    for start in s.men:
        wave = [(start,0)]
        visited = {start}
        checked = set()
        best,job,action,role = 0,None,(STAY,0),"chờ"
        for steps in range(min(left,6)):
            following = []
            for p,first in wave:
                for q,d in f.side[p]:
                    t = bits[q]
                    if not t&todo or q in checked:
                        continue
                    checked.add(q)
                    hit = bool(t&s.enemy)
                    value = f.wall
                    task = "phá" if hit else "xây"
                    if not hit:
                        value += f.land*(bool(s.theirs&t)-bool(s.land&t))
                    if t&plans.main:
                        value += .45*f.wall
                    for c,rim,points in f.rings[q]:
                        if not c & (predicted|s.land):
                            effort = 4-pop(rim&predicted)+pop(rim&s.enemy)
                            value += points*(1+bool(c&s.theirs))/(effort**1.55)
                            if c&s.theirs:
                                task = "chiếm"
                        if c&s.land and (hit or t&broken or q in danger):
                            value += points/(5-pop(rim&predicted))
                            task = "thủ"
                        if not c&(s.theirs|s.enemy) and pop(rim&s.enemy)>=2 and not hit:
                            value += points*.6/(4-pop(rim&s.enemy))
                            task = "chặn"
                    if not hit and q in danger and task=="xây":
                        value *= .55
                    if hit and q in danger and task=="phá":
                        value *= .65
                    score = value/(1+1.2*steps)
                    if score>best:
                        action = (MOVE,first) if steps else (DESTROY if hit else BUILD,d)
                        best,job,role = score,t,task
                for q,d in f.walk[p]:
                    if q in visited or blocked&bits[q] or (not steps and q in moves):
                        continue
                    visited.add(q)
                    following.append((q,first or d))
            wave = following
            if not wave:
                break
        orders.append(action)
        roles.append(role)
        if job:
            todo &= ~job
            if action[0]==BUILD:
                predicted |= job
            if action[0]==MOVE:
                moves.add(start+f.delta[action[1]])
    return tuple(orders),roles
