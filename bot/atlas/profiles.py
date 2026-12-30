"""Nhận dạng đúng địa hình và phía xuất phát. Không suy phe từ lượt đi."""
import json
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[4]
MAPS = ROOT / "map"
BOOK = Path(__file__).with_name("openings.json")


class Profile(NamedTuple):
    focus: str          # vùng chiến lược ưu tiên
    radius: int         # bán kính tìm vùng quanh điểm mốc
    opening: int        # số lượt riêng thử khai cuộc
    policy: int         # kiểu triển khai khi chưa có dữ liệu luyện
    risk: float         # mức phạt nếu bị phản công
    horizon: int        # số lượt riêng khi cần đổi kế hoạch


PROFILES = {
    "A11_out": Profile("gate",  2,  6, 1, .27, 12),
    "A11_in":  Profile("core",  3,  6, 4, .18, 12),
    "A13_out": Profile("home",  2,  7, 4, .31, 12),
    "A13_in":  Profile("core",  3,  7, 2, .21, 13),
    "A15_out": Profile("home",  3,  9, 2, .28, 14),
    "A15_in":  Profile("gate",  3,  8, 1, .21, 13),
    "A17_out": Profile("wing",  3, 10, 4, .23, 14),
    "A17_in":  Profile("core",  4,  9, 4, .22, 14),
    "A21_out": Profile("home",  4, 11, 2, .26, 13),
    "A21_in":  Profile("wing",  4, 11, 4, .24, 13),
    "A25_out": Profile("wing",  4, 13, 2, .26, 12),
    "A25_in":  Profile("core",  5, 12, 2, .25, 12),
    "B11": Profile("wing",  2,  6, 4, .35, 16),
    "B13": Profile("gate",  2,  6, 1, .29, 14),
    "B15": Profile("core",  3,  8, 4, .24, 14),
    "B17": Profile("wing",  3,  9, 1, .26, 14),
    "B21": Profile("wide",  4, 11, 2, .28, 13),
    "B25": Profile("gate",  4, 12, 1, .29, 12),
    "C11": Profile("core",  3,  7, 4, .33, 15),
    "C13": Profile("gate",  3,  8, 1, .31, 15),
    "C15": Profile("wing",  3,  9, 4, .28, 14),
    "C17": Profile("wide",  4, 10, 2, .29, 14),
    "C21": Profile("home",  4, 12, 4, .32, 12),
    "C25": Profile("wing",  5, 13, 2, .34, 12),
}
GENERIC = Profile("home", 3, 7, 0, .25, 12)


def starts(rows, sign):
    return frozenset((x,y) for y,row in enumerate(rows) for x,v in enumerate(row) if v*sign>0)


@lru_cache(maxsize=18)
def original(name):
    return json.loads((MAPS/(name+".json")).read_bytes())["board"]


def identify(board):
    w = board["width"]
    if w != board["height"] or w not in (11,13,15,17,21,25):
        return "other",0
    for family in "ABC":
        name = family+str(w)
        try:
            b = original(name)
        except (OSError,ValueError,KeyError):
            continue
        if b["structures"] != board["structures"]:
            continue
        own = starts(board["masons"],1)
        if family=="A":
            if own==starts(b["masons"],1):
                return name+"_out",0
            if own==starts(b["masons"],-1):
                return name+"_in",0
            return "other",0
        if own==starts(b["masons"],-1):
            return name,1 if family=="B" else 2
        if own==starts(b["masons"],1):
            return name,0
    return "other",0


def rotate(board, quarter):
    if not quarter:
        return board
    result = board.copy()
    for key in ("walls","territories","structures","masons"):
        rows = board[key]
        for _ in range(quarter):
            rows = list(zip(*rows[::-1]))
        result[key] = rows
    return result


def real_orders(orders, quarter):
    return [dict(type=t,dir=(d-1-2*quarter)%8+1 if d else 0) for t,d in orders]


def read_book():
    try:
        data = json.loads(BOOK.read_bytes())
        if data["version"]==1 and isinstance(data["entries"],dict):
            return data["entries"]
    except (OSError,ValueError,TypeError,KeyError):
        pass
    return {}
