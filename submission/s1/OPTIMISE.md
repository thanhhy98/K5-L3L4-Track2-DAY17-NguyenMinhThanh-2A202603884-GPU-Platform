# Ghi chú tối ưu S1

## Baseline
- Nút thắt ghi nhận từ profile trước khi thay đổi: mỗi bước chờ dữ liệu 8.5 ms, chuyển dữ liệu và tính toán 21.9 ms.
- Thông lượng train baseline: 738 img/s.
- Thông lượng inference baseline: 1,847 img/s.
- p95 / cold start baseline: 3.60 ms / 0.2 s.

## Lượt thử: amp
- **Lý do dựa trên profile:** Di chuyển dữ liệu và tính toán chiếm phần lớn thời gian mỗi bước. Thử mixed precision để giảm chi phí tính toán.
- **Thay đổi duy nhất:** Bật Automatic Mixed Precision (AMP).
- **Kết quả so với baseline:** train 770 img/s (+4.3%); inference 1,858 img/s (+0.6%); p95 3.62 ms; cold start 0.2 s.
- **Kiểm tra đúng đắn/loss:** JSON ghi `valid: true`, agreement 1.000, `loss_tail_mean` 1.8274 (baseline 1.8658).
- **Quyết định:** Tạm giữ. Thông lượng train tăng, còn thông lượng inference và cold start gần như không đổi.

## Lượt thử: workers2_real
- **Lý do dựa trên profile:** Baseline chờ dữ liệu 8.5 ms mỗi bước. Thử hai worker để chồng lấp việc nạp dữ liệu với tính toán.
- **Thay đổi duy nhất:** Đặt `NUM_WORKERS` thành 2, giữ AMP bật như cấu hình trước.
- **Kết quả so với baseline:** train 784 img/s (+6.2%); inference 1,796 img/s (-2.8%); p95 8.32 ms; cold start 0.3 s.
- **Kiểm tra đúng đắn/loss:** JSON ghi `valid: true`, agreement 1.000, `loss_tail_mean` 1.8923 (baseline 1.8658).
- **Quyết định:** Không chọn cho workload train và inference kết hợp. Lượt này có thông lượng train cao nhất, nhưng p95 tăng đáng kể và thông lượng inference giảm.

## Lượt thử: workers4_real
- **Lý do dựa trên profile:** Thử bốn worker để xem tăng mức song song khi nạp dữ liệu có cải thiện thêm thông lượng train không.
- **Thay đổi duy nhất:** Tăng `NUM_WORKERS` lên 4, giữ các thiết lập khác như cũ.
- **Kết quả so với baseline:** train 778 img/s (+5.4%); inference 1,015 img/s (-45.0%); p95 14.65 ms; cold start 0.3 s.
- **Kiểm tra đúng đắn/loss:** JSON ghi `valid: true`, agreement 1.000, `loss_tail_mean` 1.8956 (baseline 1.8658).
- **Quyết định:** Không chọn. Thông lượng train thấp hơn cấu hình hai worker, còn inference giảm mạnh. Cạnh tranh tài nguyên và overhead multiprocessing có thể là nguyên nhân, nhưng chưa được xác minh.

## Tóm tắt

| Lượt chạy | Train (img/s) | Inference (img/s) | p95 (ms) | Cold start (s) | Quyết định |
|---|---:|---:|---:|---:|---|
| Baseline | 738 | 1847 | 3.60 | 0.2 | Mốc tham chiếu |
| amp | 770 | 1858 | 3.62 | 0.2 | Tạm giữ |
| workers2_real | 784 | 1796 | 8.32 | 0.3 | Không chọn |
| workers4_real | 778 | 1015 | 14.65 | 0.3 | Không chọn |

## Kết luận

AMP đơn lẻ cho cân bằng tổng thể tốt nhất giữa thông lượng train, thông lượng inference, độ trễ và cold start. Hai worker đạt thông lượng train cao nhất, nhưng mức tăng so với AMP đơn lẻ nhỏ hơn nhiều so với mức tăng độ trễ inference. Bốn worker làm hiệu năng inference giảm thêm.

Các lượt worker trước đó bị loại khỏi phân tích vì `NUM_WORKERS` trong JSON ghi là 0. Lượt `workers2_real` đã đo cấu hình kết hợp AMP và hai worker. Khuyến nghị cuối cùng là dùng AMP đơn lẻ; các JSON benchmark tương ứng ghi `valid: true` và có các giá trị loss nêu trên.
