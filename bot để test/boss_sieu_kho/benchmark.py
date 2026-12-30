"""Chạy python benchmark.py all để thử cả 48 ván hoặc dùng một số để đổi nhóm."""
import sys
from arena import Match

CASES = [(1,11,2,60),(2,15,4,80),(3,17,4,80),(4,21,6,100),(5,25,6,100),(6,15,2,60)]
EXTRA = [(37,11,3,60),(48,13,5,80),(59,15,3,100),(70,19,5,120),(81,21,4,160),(92,17,2,200)]


def run(offset, cases=CASES):
    wins = ties = losses = 0
    print("Seed Size Masons Turns First Player Boss")
    for seed,size,count,turns in cases:
        for first in (True,False):
            match = Match(seed+offset,size,count,turns,first)
            for _ in range(turns):
                match.step()
            a,b = match.result()
            wins += b>a
            ties += b==a
            losses += b<a
            print(seed+offset,size,count,turns,"Player" if first else "Boss",a,b,flush=True)
    print("Boss W/D/L:",wins,ties,losses)


if __name__ == "__main__":
    group = sys.argv[1] if len(sys.argv)>1 else "0"
    if group == "all":
        standard = [(seed+n,size,count,turns) for n in (0,10,20)
                    for seed,size,count,turns in CASES]
        run(0,standard+EXTRA)
    elif group == "extra":
        run(0,EXTRA)
    else:
        run(int(group))
