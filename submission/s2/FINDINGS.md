# Section 2 findings

## Predictions vs measured matrix

Ma trận thử nghiệm: 4 workers, hoàn thành 12/12 lượt thực thi.

| Workload | Mode | Predicted speed-up | Measured speed-up | Result |
|---|---|---:|---:|---|
| W1 route cost | Threads | 1.0x | 0.81x | Chậm hơn do vòng lặp thuần Python bị giới hạn bởi GIL. |
| W1 route cost | Processes | 3.5x | 1.59x | Chi phí khởi tạo tiến trình và giới hạn CPU làm giảm khả năng mở rộng. |
| W1 route cost | Async | 1.0x | 1.00x | Đúng dự đoán: Async không làm tăng khả năng tính toán CPU. |
| W2 checksum | Threads | 3.5x | 1.87x | SHA-256 giải phóng GIL, nhưng tài nguyên CPU bị giới hạn. |
| W2 checksum | Processes | 3.5x | 1.66x | Các tiến trình sử dụng trình thông dịch riêng, nhưng phát sinh chi phí khởi tạo, bộ nhớ và IPC. |
| W2 checksum | Async | 1.0x | 0.94x | Đúng dự đoán: Async không thể song song hóa các tác vụ CPU đồng bộ. |
| W3 remote call | Threads | 4.0x | 3.86x | Gần với dự đoán; các thread có thể xử lý đồng thời trong thời gian chờ socket 60 ms. |
| W3 remote call | Processes | 3.5x | 3.55x | Gần với dự đoán; chi phí tiến trình tương đối nhỏ đối với tác vụ I/O-bound. |
| W3 remote call | Async | 4.0x | 3.81x | Gần với dự đoán; semaphore giới hạn số lượng lời gọi socket đồng thời. |

Sai lệch lớn nhất giữa dự đoán và thực tế là W1 Processes, với speed-up dự đoán 3.5x nhưng thực tế chỉ đạt 1.59x. Mặc dù đây là tác vụ CPU-bound sử dụng Python, chi phí khởi tạo tiến trình và giới hạn 4 nhân CPU có ảnh hưởng lớn hơn so với dự đoán lý tưởng khi sử dụng 4 workers. W2 Processes cũng đạt kết quả thấp hơn dự đoán do chi phí tiến trình, bộ nhớ và IPC cao hơn so với Threads.

## Amdahl fit

Áp dụng định luật Amdahl để khớp với kết quả đo của W1 Processes theo công thức `S(n) = 1 / (s + (1-s)/n)`:

- `s = 0.0632`
- Speed-up đo được: 1.00x, 2.40x, 5.06x, 4.98x tương ứng với 1, 2, 4, 8 tiến trình.

Theo kết quả ước lượng, khoảng 6.32% khối lượng công việc của W1 được thực hiện tuần tự. Hiệu năng đo được tăng khi sử dụng 4 tiến trình và gần như không tăng thêm khi sử dụng 8 tiến trình. Chi phí khởi tạo tiến trình và giới hạn số nhân CPU có thể giải thích kết quả tại 8 tiến trình.

## Autoscaling policies

Với thời gian cold start đo được của mô hình là 0.207 giây, seed 1458:

- CPU policy: p95 wait 131 giây, worker-seconds 213, chi phí 21892.0.
- Queue policy: p95 wait 3 giây, worker-seconds 255, chi phí 332.2.
- Chi phí của Queue policy thấp hơn khoảng 65.9 lần so với CPU policy trong lần thử nghiệm này.

CPU policy duy trì một worker vì mức sử dụng CPU của worker đang sẵn sàng vẫn thấp đối với hàng đợi chứa các tác vụ I/O-bound. Queue policy phát hiện các tác vụ đang chờ trong hàng đợi và chủ động tăng số lượng worker, từ đó giảm đáng kể thời gian chờ p95. Mặc dù sử dụng nhiều tài nguyên worker hơn, chi phí phát sinh vẫn thấp hơn đáng kể so với chi phí do thời gian chờ kéo dài, dựa trên công thức tính chi phí đã được xác định.

## Sharding

Sử dụng hàm băm SHA-256 ổn định trên toàn bộ parcel ID, kết quả cho thấy 6000 kiện hàng được xử lý đúng một lần: 0 kiện hàng trùng lặp, 0 kiện hàng bị bỏ sót và hệ số mất cân bằng tải là 1.05x giữa 4 tiến trình.
