# Boss siêu khó

Nhấp đúp **Luyen-tap.bat** rồi bấm **Tự đấu**. Bot của bạn màu xanh, boss màu đỏ. Bên trái bảng điểm là điểm của bạn. Cả hai dùng cùng luật và hệ số. Sân tập mô phỏng cục bộ, không gửi lệnh lên server.

- **Đi 1 lượt** cho một đội hành động rồi dừng.
- **Tạo lại sân** khởi động lại ván theo các thông số đang chọn. Giữ nguyên mã sân, kích thước và số thợ để đấu lại cùng bản đồ.
- Bỏ chọn **Bạn đi trước** rồi tạo lại sân để chơi lượt về.
- Sau khi sửa `bot-wallwar-templates/python/bot/strategy.py`, đóng và mở lại phòng tập để tải code mới. Sân tập dùng chung model và giao diện trong thư mục `bot`.

## Thử thách

| Mã sân | Kích thước | Thợ mỗi đội | Lượt | Điểm bạn / boss khi bạn đi trước |
|---|---|---|---|---|
| 13 | 17×17 | 4 | 80 | 2050 / 3050 |
| 15 | 25×25 | 6 | 100 | 4440 / 6200 |
| 26 | 15×15 | 2 | 60 | 820 / 1450 |
| 70 | 19×19 | 5 | 120 | 1910 / 4030 |

Các mốc trên đo với bot Python ban đầu. Thử cả hai thứ tự đi trước rồi so tổng điểm hai ván.

## Đo tự động

Chạy `python benchmark.py all` trong thư mục này để so với mốc **boss thắng 48/48 ván** trước bot Python cơ bản. Mỗi sân được chơi hai lần, đổi thứ tự đi trước. Kết quả này chỉ áp dụng cho bộ thử và phiên bản bot đã đo.

Để chạy nhanh 12 ván, dùng `python benchmark.py`, `python benchmark.py 10`, `python benchmark.py 20` hoặc `python benchmark.py extra`. Nhóm cuối có thêm sân 3 và 5 thợ cùng các ván dài tới 200 lượt. Cột Player là bạn, Boss là đối thủ. Dùng `python -m unittest test_arena test_boss` để kiểm tra.

Phần chiến thuật nằm riêng trong `text/`. Không cần mở thư mục này khi luyện tập. Mã nguồn không được mã hóa. Kết quả mô phỏng có thể khác server, đặc biệt khi xảy ra nhiều lệnh tương tác cùng ô. Sân tập báo bằng điểm khi tổng điểm bằng nhau.
