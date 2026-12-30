"""Đấu đủ ván trong sân tập, kiểm tra lệnh và lưu thống kê. Không gửi API."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from time import perf_counter

from phong_dau import Duel, MAPS, BOTS
from model import BUILD, DESTROY, DIRS, my_masons
from rules import valid_actions
from arena import perspective


def validate(board, actions):
    men = my_masons(board)
    if len(men)!=len(actions):
        raise ValueError("Sai số lệnh")
    targets = [(x+DIRS[a["dir"]][0],y+DIRS[a["dir"]][1]) for (x,y),a in zip(men,actions)]
    hits = {q for q,a in zip(targets,actions) if a["type"]==DESTROY}
    used = set()
    for (x,y),a,q in zip(men,actions,targets):
        t = a["type"]
        # Bộ xử lý sân tập thực hiện phá trước xây.
        if a not in valid_actions(board,x,y):
            u,v = q
            if not (t==BUILD and a["dir"] in (2,4,6,8) and q in hits and
                    board["masons"][v][u]>=0 and board["structures"][v][u]!=2):
                raise ValueError((x,y,a))
        if t and (t,q) in used:
            raise ValueError(("Trùng đích",t,q))
        used.add((t,q))


def run(task):
    name,side,first,opponent,turns = task
    styles = [opponent,opponent]
    styles[side-1] = "atlas"
    game = Duel(name,styles,side if first else 3-side,turns)
    bot = game.bots[side-1]
    peak = elapsed = 0
    while not game.done:
        start = perf_counter()
        actions = game.think()
        duration = perf_counter()-start
        if game.side==side:
            peak = max(peak,duration)
            elapsed += duration
            validate(perspective(game.board,side),actions)
        game.apply(actions)
    scores = [p[::1 if side==1 else -1] for p in game.points]
    return dict(map=name,side=side,profile=bot.key,first=first,opponent=opponent,
                turns=turns,score=scores[-1],points=scores,
                max_ms=round(1000*peak,1),total_s=round(elapsed,3))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--maps",nargs="+",choices=MAPS,default=list(MAPS))
    p.add_argument("--opponent",choices=BOTS,default="basic")
    p.add_argument("--side",type=int,choices=(1,2),nargs="+",default=[1,2])
    p.add_argument("--turns",type=int,default=100)
    p.add_argument("--workers",type=int,default=3)
    args = p.parse_args()
    folder = Path(__file__).parent/"ket-qua"/"atlas"/args.opponent/str(args.turns)
    folder.mkdir(parents=True,exist_ok=True)
    tasks = [(name,side,first,args.opponent,args.turns) for name in args.maps
             for side in args.side for first in (True,False)]
    wins = draws = 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(run,tasks):
            tag = "{}-{}-{}".format(result["map"],result["side"],"first" if result["first"] else "second")
            (folder/(tag+".json")).write_text(json.dumps(result),encoding="utf8")
            a,b = result["score"]
            wins += a>b
            draws += a==b
            print(tag,a,b,result["max_ms"],flush=True)
    print("W/D/L",wins,draws,len(tasks)-wins-draws)


if __name__=="__main__":
    main()
