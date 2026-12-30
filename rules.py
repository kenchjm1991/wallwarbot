"""Luật cho từng thợ. Việc phối hợp nhiều thợ nằm trong strategy.py."""

import random

from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, POND, STAY


def valid_actions(board, x, y):
    """Các hành động hữu ích hoặc hợp lệ cho một thợ trên bàn hiện tại.

    Luôn có STAY. Cho phép phá tường mình nhưng bỏ qua xây lại tường mình.
    Không giả định có thợ khác phá tường trước khi thợ này hành động.
    """
    w, h = board["width"], board["height"]
    st, walls, masons = board["structures"], board["walls"], board["masons"]
    acts = [{"type": STAY, "dir": 0}]
    for d in range(1, 9):
        nx, ny = x + DIRS[d][0], y + DIRS[d][1]
        if not (0 <= nx < w and 0 <= ny < h):
            continue  # ra ngoài sân
        # Di chuyển: không vào ao, tường đối thủ, ô có thợ
        if st[ny][nx] != POND and walls[ny][nx] != 2 and masons[ny][nx] == 0:
            acts.append({"type": MOVE, "dir": d})
        if d % 2 == 0:  # chỉ 4 hướng kề cạnh (2, 4, 6, 8) mới xây/phá được
            # Xây được trên ao và dưới chân đồng minh (+k). Chỉ thợ địch (-k)
            # cản xây. Riêng MOVE phía trên vẫn yêu cầu ô không có thợ.
            if st[ny][nx] != CASTLE and walls[ny][nx] == 0 and masons[ny][nx] >= 0:
                acts.append({"type": BUILD, "dir": d})
            # Phá: ô phải đang có tường
            if walls[ny][nx] != 0:
                acts.append({"type": DESTROY, "dir": d})
    return acts


def random_action(board, x, y, reserved=frozenset()):
    """Chọn ngẫu nhiên 1 hành động hợp lệ cho thợ ở (x, y).

    Bỏ qua: Đứng yên (chỉ dùng khi không còn gì khác), phá tường của chính mình,
    và đi vào ô trong `reserved` (ô thợ khác của mình đã chọn đi vào lượt này).
    """
    walls = board["walls"]
    cands = []
    for a in valid_actions(board, x, y):
        nx, ny = x + DIRS[a["dir"]][0], y + DIRS[a["dir"]][1]
        if a["type"] == STAY:
            continue
        if a["type"] == DESTROY and walls[ny][nx] == 1:
            continue
        if a["type"] == MOVE and (nx, ny) in reserved:
            continue
        cands.append(a)
    return random.choice(cands) if cands else {"type": STAY, "dir": 0}
