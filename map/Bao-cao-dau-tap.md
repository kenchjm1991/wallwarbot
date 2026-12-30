# Đấu tập trên 18 sân · Bot Python gặp Boss siêu khó V2

**72 ván ngoại tuyến** · 18 sân × 2 chiến thuật × 2 thứ tự đi. Mỗi ván có 100 lượt chung để so trên cùng thang thời gian. Hệ số tường, đất, lâu đài lần lượt là 10, 30, 100. Thời lượng thi thực tế có thể khác. Không đổi code hai bot.

## Kết quả chung

| Chiến thuật | Thắng | Hòa | Thua | Thắng khi đi trước | Thắng khi đi sau | Chênh lệch TB/ván |
|---|---:|---:|---:|---:|---:|---:|
| Cơ bản | 6 | 0 | 30 | 4/18 | 2/18 | -1150 |
| Bắt cá lớn | 0 | 0 | 36 | 0/18 | 0/18 | -2328 |

## Ghi chú trước khi thi

- **A17** · Cơ bản thắng cả hai ván dù bị dẫn ở lượt 60. Khi đi sau, bot giữ 16 lâu đài so với 8 của boss ở cuối ván. Tránh đổi chiến thuật chỉ vì đang kém điểm giữa ván.
- **A21** · Cơ bản đã kém 1.350 và 1.440 điểm ngay lượt 20. Nên thử tách nhóm giành nhiều lâu đài ngay lúc mở màn.
- **B21** · Cơ bản giữ nhiều hơn 2 lâu đài ở cả hai ván nhưng thua 57 và 48 ô đất. Cần thử ưu tiên diện tích sau khi đã giữ được cụm thành.
- **C11** · Cơ bản dẫn ở lượt 20 nhưng kết thúc chỉ giữ 1 hoặc 0 lâu đài so với 8 của boss. Nên thử phòng thủ sớm hơn, theo dõi xem thời điểm mất thành có trùng lúc thợ rời đi không.
- **C21, C25** · Cơ bản dẫn sau 20 lượt ở cả bốn ván nhưng thua cuối trận. Thử chuyển sang giữ vùng đã chiếm sau khai cuộc.
- Đây là kết quả đối đầu một boss cụ thể. Mỗi cặp điều kiện chỉ chạy một lần. Các cách đổi chiến thuật giữa trận ở trên là đề xuất chưa thử.

## So sánh từng sân

Số dương là bot của bạn thắng, số âm là thua. Mỗi ô ghi chênh lệch điểm khi **đi trước / đi sau**. Cột cuối chọn theo tổng hai ván, có thể chỉ là phương án thua ít hơn.

| Sân | Thợ | Thành | Ao | Cơ bản | Bắt cá lớn | Ưu tiên trong hai cách |
|---|---:|---:|---:|---:|---:|---|
| [A11](A11.json) | 4 | 9 | 24 | -1110 / -1090 | -2300 / -1770 | Cơ bản |
| [A13](A13.json) | 4 | 9 | 36 | -860 / -980 | -1940 / -2170 | Cơ bản |
| [A15](A15.json) | 4 | 17 | 44 | -420 / -2220 | -1880 / -3230 | Cơ bản |
| [A17](A17.json) | 4 | 25 | 52 | +100 / +250 | -2130 / -1380 | Cơ bản |
| [A21](A21.json) | 6 | 39 | 82 | -2420 / -3110 | -1260 / -1540 | Bắt cá lớn |
| [A25](A25.json) | 6 | 73 | 90 | -2560 / -1980 | -1650 / -3710 | Cơ bản |
| [B11](B11.json) | 2 | 8 | 21 | -370 / +50 | -530 / -1180 | Cơ bản |
| [B13](B13.json) | 4 | 12 | 33 | +240 / -1060 | -1240 / -2080 | Cơ bản |
| [B15](B15.json) | 4 | 20 | 45 | -930 / -1980 | -870 / -1740 | Bắt cá lớn |
| [B17](B17.json) | 4 | 24 | 53 | +20 / -490 | -2670 / -2500 | Cơ bản |
| [B21](B21.json) | 6 | 28 | 65 | -1890 / -1450 | -2460 / -1940 | Cơ bản |
| [B25](B25.json) | 6 | 40 | 137 | -1590 / -1560 | -1010 / -3610 | Cơ bản |
| [C11](C11.json) | 3 | 13 | 28 | -1280 / -1420 | -610 / -1050 | Bắt cá lớn |
| [C13](C13.json) | 3 | 21 | 36 | -1210 / -1210 | -1510 / -1410 | Cơ bản |
| [C15](C15.json) | 3 | 29 | 66 | -360 / -910 | -5010 / -600 | Cơ bản |
| [C17](C17.json) | 4 | 29 | 80 | +70 / -160 | -2150 / -5050 | Cơ bản |
| [C21](C21.json) | 6 | 59 | 106 | -2680 / -1510 | -6510 / -4200 | Cơ bản |
| [C25](C25.json) | 6 | 73 | 162 | -890 / -2440 | -3820 / -5080 | Cơ bản |

## Nguồn, kiểm tra và chạy lại

[Danh mục](danh-sach.json) lấy từ API đội WallWar. A11 và A13 lấy từ bản phát lại của đội (#191 và #193), trùng từng ô với [PROCON 2023](https://procon2023.kasahara.dev/). 16 sân còn lại lấy từ bộ PROCON trên, khớp tên, kích thước, số thợ, ao và thành với WallWar. Chưa đối chiếu từng vị trí của 16 sân này với server thi.

Mỗi file JSON chứa board với structures và masons. Tham số ván web nếu có được giữ nguyên trong file, sân tập dùng mốc chung 100 lượt. Trong [kết quả](ket-qua/), points là điểm mỗi lượt và stats là số tường, ô đất, lâu đài cuối ván. Thứ tự luôn là bạn rồi boss.

Chạy lại từ thư mục wallwarbot bằng lệnh dưới đây. Kết quả JSON sẽ được ghi lại, báo cáo này là ảnh chụp kết quả đợt đầu.

```powershell
python -B map/dau_thu.py basic cluster
```
