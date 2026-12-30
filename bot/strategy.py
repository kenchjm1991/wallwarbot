"""Bot WallWar cơ bản. Đọc từ decide() ở cuối file để hiểu luồng một lượt.

Chạy trong thư mục python
    python main.py --token TOKEN_CUA_DOI
    python -m unittest -v test_strategy     (thử ngoại tuyến, không cần token)

main.py mở giao diện, runner.py lấy sân và gửi lệnh qua api.py. File này chỉ
chọn hành động. Mỗi lần runner gọi lại, ta tính lại từ bàn mới vì đối thủ
có thể vừa phá tường hoặc chặn đường.

Quy ước của server
    Vị trí viết (x, y) nhưng truy cập mảng bằng [y][x], hàng trước, cột sau.
    structures   0 đất, 1 ao, 2 lâu đài
    walls        0 trống, 1 tường ta, 2 tường địch
    masons       0 trống, +k thợ ta, -k thợ địch
    territories  0 chưa thuộc ai, 1 của ta, 2 của địch, 3 của cả hai

Mỗi thợ nhận một lệnh {"type": loại, "dir": hướng}.
    STAY = 0 đứng yên, MOVE = 1 đi, BUILD = 2 xây, DESTROY = 3 phá.
    Hướng 0 là đứng yên. Đi được cả 8 hướng, xây/phá chỉ theo 2, 4, 6, 8.
        1  2  3
        8  0  4
        7  6  5
"""

from collections import deque

from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, STAY, my_masons
from rules import valid_actions

STYLES = {"basic": "Cơ bản", "attack": "Tấn công",
          "land": "Bao đất", "castle": "Lâu đài", "a_outer": "A ngoài",
          "atlas":"Atlas 24"}

NOTES = {
    "atlas": ("Tự nhận sân và phe. 12 cấu hình A trong/ngoài, 6 sân B, 6 sân C. "
              "Chọn khai cuộc theo thứ tự đi, dự đoán đối thủ rồi so điểm sau phản công. "
              "Khi còn tối đa 3 lượt của mình, thử thay lệnh từng thợ. "
              "Sân lạ dùng chế độ chung. Xem CHIEN-THUAT-ATLAS-24.txt trong thư mục bot."),
    "a_outer": (
        "Dành cho phe xuất phát ngoài trên A11, A13, A15, A17, A21 và A25. "
        "Quây cụm lâu đài gần nhà. Mỗi cánh bị áp sát cử ít nhất một thợ chặn đường qua sông, "
        "gặp n địch thì cố giữ n−1 thợ. Viện binh gần nhất sang cứu nếu kịp. "
        "Thợ ở xa phản công, so điểm chiếm thành và đất với số lượt đi, phá và xây. "
        "Bot có thể mô phỏng tới 8 lượt của mình cùng nước đáp trả dự kiến trước khi đổi mục tiêu. "
        "Phe trong hoặc map khác sẽ dùng Cơ bản."
    ),
    "boss": "Mô phỏng nhiều cách đánh, dự đoán đối thủ và phối hợp thợ để tối đa hóa chênh lệch điểm. Tính lâu hơn các chiến thuật khác.",
    "basic": "Cân bằng điểm tường, đất và lâu đài với số bước di chuyển. Mỗi thợ chọn một việc riêng.",
    "attack": "Ưu tiên phá tường và xây trên đất đối thủ. Mọi thợ vẫn có thể chuyển sang xây khi có lợi.",
    "land": "Ưu tiên đoạn tường có thể khép nhiều vùng cùng lúc. Bot coi lâu đài như đất thường khi chọn nước.",
    "castle": "Tăng trọng số lâu đài khi chọn nước để ưu tiên khép vòng quanh từng lâu đài.",
}


def neighbor(pos, direction):
    """Cộng độ lệch trong model.py. Ví dụ đi phải từ (3, 5) sẽ tới (4, 5)."""
    x, y = pos
    dx, dy = DIRS[direction]
    return x + dx, y + dy


def find_rings(board, bonus):
    """Bước 1. Tìm những ô tường có thể giúp bao kín một ô ở giữa.

    Ví dụ T là tường, C là lâu đài. Các tường nối chéo nên chỉ cần 4 ô.
        . T .
        T C T
        . T .

    Trả về bảng tra theo vị trí cần xây. Một ô tường có thể giúp nhiều vòng,
    bản cơ bản chỉ chấm theo vòng tốt nhất để tránh cộng điểm quá tay.
    """
    rings = {}
    # Tâm nằm sát biên sẽ thiếu một phía, không tạo được vòng kiểu này.
    for y in range(1, board["height"] - 1):
        for x in range(1, board["width"] - 1):
            # Bit thấp nhất bằng 1 nếu ô thuộc ta (giá trị 1 hoặc 3).
            if board["territories"][y][x] & 1 or board["walls"][y][x] == 1:
                continue

            value = bonus["territory"]
            if board["structures"][y][x] == CASTLE:
                value += bonus["castle"]

            sides = [neighbor((x, y), d) for d in (2, 4, 6, 8)]
            # Không thể đặt tường lên lâu đài. Thợ địch chỉ chặn tạm thời,
            # nên ta vẫn có thể làm các cạnh khác trong lúc chờ nó đi.
            if any(board["structures"][sy][sx] == CASTLE for sx, sy in sides):
                continue

            missing = [(sx, sy) for sx, sy in sides if board["walls"][sy][sx] != 1]
            # Một ô trống cần 1 lần xây. Tường địch cần thêm 1 lần phá.
            work = len(missing) + sum(board["walls"][sy][sx] == 2 for sx, sy in missing)
            for side in missing:
                rings.setdefault(side, []).append((value, work))
    return rings


def reachable_positions(board, start, reserved_moves):
    """Bước 2. Tìm đường ngắn nhất bằng BFS (duyệt theo chiều rộng).

    Hàng đợi lần lượt xét các vị trí cách thợ 0, 1, 2... bước. Mỗi ô chỉ cần
    xét một lần vì mỗi bước đi đều tốn một lượt. Chỉ cần nhớ hướng đầu tiên
    của đường đi vì lượt này thợ chỉ được thực hiện một hành động.
    """
    queue = deque([(start, 0, 0)])  # (vị trí, số bước, hướng đi đầu tiên)
    seen = {start}
    while queue:
        pos, steps, first_dir = queue.popleft()
        actions = valid_actions(board, *pos)
        # yield đưa từng vị trí và lệnh khả dụng cho choose_action chấm điểm.
        yield pos, steps, first_dir, actions
        for action in actions:
            if action["type"] != MOVE:
                continue
            dest = neighbor(pos, action["dir"])
            if dest in seen:
                continue
            # Chỉ bước đầu xảy ra ngay lượt này. Các lượt sau sẽ tính lại.
            if steps == 0 and dest in reserved_moves:
                continue
            seen.add(dest)
            direction = action["dir"] if steps == 0 else first_dir
            queue.append((dest, steps + 1, direction))


def choose_action(board, bonus, rings, start, reserved_moves, reserved_jobs, style="basic"):
    """Bước 3. Chọn việc cho một thợ và trả về (lệnh lượt này, ô cần xây/phá).

    Điểm ưu tiên là ước lượng để so sánh các việc, không phải điểm thật.
    Điểm thật do server tính và model.scores() hiển thị trên giao diện.
    """
    best_score = 0
    best_action = {"type": STAY, "dir": 0}
    best_job = None

    for pos, steps, first_dir, actions in reachable_positions(board, start, reserved_moves):
        for action in actions:
            if action["type"] not in (BUILD, DESTROY):
                continue
            target = neighbor(pos, action["dir"])
            tx, ty = target
            if target in reserved_jobs or board["walls"][ty][tx] == 1:
                continue  # không làm trùng việc, không tự phá tường

            # Xây thêm hoặc phá tường địch đều giúp tăng chênh lệch điểm.
            # Xây lên đất của ta có thể mất điểm lãnh thổ tại ô đó.
            gain = bonus["wall"]
            if action["type"] == BUILD and board["territories"][ty][tx] & 1:
                gain -= bonus["territory"]

            # Càng xa càng tốn lượt. Nếu việc này còn giúp khép vòng, cộng
            # phần thưởng dự kiến, ưu tiên vòng còn ít việc và có lâu đài.
            ring_score = 0
            for value, work in rings.get(target, []):
                ring_score = max(ring_score, value / (steps + work))
            score = gain / (steps + 1) + ring_score
            if style == "attack":
                # Phá tường địch, nhất là cạnh lãnh thổ của họ.
                if action["type"] == DESTROY:
                    score += (2 * bonus["wall"] + bonus["territory"]) / (steps + 1)
                elif board["territories"][ty][tx] & 2:
                    score += bonus["territory"] / (steps + 1)
            elif style == "land" and action["type"] == BUILD:
                # Ưu tiên cạnh dùng chung của nhiều vòng và vòng sắp khép.
                score += sum(value / (steps + work) for value, work in rings.get(target, ()))

            if score > best_score:
                best_score = score
                best_job = target
                # Đứng cạnh thì làm ngay. Ở xa thì tiến tới chỗ có thể làm.
                best_action = action if steps == 0 else {"type": MOVE, "dir": first_dir}

    return best_action, best_job


def decide(game, board):
    """Bước 4. Hàm runner.py gọi để lấy danh sách lệnh theo thứ tự thợ 1..n.

    game["bonus"] chứa hệ số điểm của ván. board là ảnh chụp sân hiện tại.
    Ví dụ [{"type": 2, "dir": 4}, {"type": 1, "dir": 2}] nghĩa là thợ 1
    xây bên phải, thợ 2 đi lên. Không sửa trực tiếp bàn do server gửi về.
    """
    style = game.get("style", "basic")
    if style == "atlas":
        from atlas.player import Atlas
        return Atlas(game.get("board",board)).decide(game,board)
    if style == "a_outer":
        from strategy_a_outer import AOuter
        return AOuter(game.get("board",board)).decide(game,board)
    bonus = game["bonus"]
    if style == "castle":
        # Chỉ tăng trọng số khi chọn nước. Điểm thật vẫn dùng hệ số server.
        bonus = dict(bonus, castle=4 * bonus["castle"] + bonus["territory"])
    elif style == "land":
        bonus = dict(bonus, castle=0)
    rings = find_rings(board, bonus)  # tính một lần, dùng chung cho cả đội
    reserved_moves = set()
    reserved_jobs = set()
    actions = []

    # my_masons sắp theo số hiệu, không theo vị trí trên sân. Thợ chọn trước
    # được ưu tiên. Tách ô di chuyển và ô công việc vì thợ có thể đứng trên
    # tường đồng minh, kể cả tường vừa được xây trong lượt này.
    for start in my_masons(board):
        action, job = choose_action(board, bonus, rings, start, reserved_moves, reserved_jobs, style)
        if job is not None:
            reserved_jobs.add(job)
        if action["type"] == MOVE:
            reserved_moves.add(neighbor(start, action["dir"]))
        actions.append(action)

    return actions

