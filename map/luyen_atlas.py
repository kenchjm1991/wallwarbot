"""Luyện khai cuộc offline. Chạy từ thư mục gốc với python -B map/luyen_atlas.py."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"bot-wallwar-templates"/"python"/"bot"))
from atlas.profiles import PROFILES, original, BOOK, read_book
from atlas.core import Plans, reply, LABELS

BONUS = dict(wall=10,territory=30,castle=100)


def setup(key):
    board = dict(original(key.split("_")[0]))
    if key.endswith("_in"):
        board["masons"] = [[-v for v in row] for row in board["masons"]]
    for name in ("walls","territories"):
        board[name] = [[0]*board["width"] for _ in range(board["height"])]
    return board


def trial(plans,s,first,model,policy,depth):
    f = plans.f
    if not first:
        other = s._replace(walls=s.enemy,enemy=s.walls,land=s.theirs,theirs=s.land,
                           men=s.foes,foes=s.men)
        s = f.apply(other,reply(f,other,model,50))
    for step in range(depth):
        other = f.apply(s,plans.moves(s,policy,50-step,step))
        if first or step+1<depth:
            s = f.apply(other,reply(f,other,model,50-step-int(not first)))
        else:
            return -f.margin(other)
    return f.margin(s)


def train(args):
    key,models = args
    board = setup(key)
    profile = PROFILES[key]
    plans = Plans(board,BONUS,profile)
    state = plans.f.read(board)
    depth = profile.opening+4
    result = {}
    for first in (True,False):
        ranking = []
        for policy in range(len(LABELS)):
            scores = [trial(plans,state,first,m,policy,depth) for m in models]
            avg = sum(scores)/len(scores)
            grade = avg-profile.risk*(avg-min(scores))
            ranking.append(dict(plan=policy,grade=round(grade,2),margins=scores))
        ranking.sort(key=lambda r:-r["grade"])
        result[key+("/first" if first else "/second")] = dict(
            depth=depth,models=models,ranking=ranking)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",choices=PROFILES,nargs="+")
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--full",action="store_true",help="Thử cả 9 kiểu đối thủ")
    args = parser.parse_args()
    models = [-1,*range(8)] if args.full else [-1,1,2]
    entries = read_book() if args.profile else {}
    start = time.monotonic()
    tasks = [(key,models) for key in args.profile or PROFILES]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for batch in pool.map(train,tasks):
            entries.update(batch)
            print(*[(key,r["ranking"][0]["plan"]) for key,r in batch.items()],flush=True)
    temp = BOOK.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(version=1,entries=entries),ensure_ascii=False,
                               separators=(",",":"))+"\n",encoding="utf8")
    temp.replace(BOOK)
    print(len(tasks)*2*len(LABELS)*len(models),"trials",round(time.monotonic()-start,2),"s")


if __name__=="__main__":
    main()
