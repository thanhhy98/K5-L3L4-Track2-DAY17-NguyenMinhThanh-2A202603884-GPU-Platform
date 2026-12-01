# Mở rộng hệ thống OCR hóa đơn lên 100 lần

## 1. Ứng dụng và tải

Nhân viên cửa hàng tải hóa đơn lên để hệ thống tự trích xuất thông tin. Mỗi request được resize và chuẩn hóa trên CPU, gửi đến OCR inference trên GPU, kiểm tra kết quả rồi trả về hoặc chuyển cho người duyệt. Giả định ban đầu là 300 cửa hàng với 2,000 nhân viên hoạt động: trong đợt cao điểm chốt sổ 10 phút, tải đạt khoảng 50 request/s; lưu lượng trung bình là 10 request/s (`peak_to_avg: 5`). Đây là giả định tình huống, không phải trace production đã đo. SLO p95 là 800 ms.

## 2. Nút thắt

Tiền xử lý CPU được xem là nhẹ, với 200 request/s mỗi replica là giả định thiết kế. OCR là bước cần nhiều GPU. Lượt S1 thật chạy trên Tesla T4: benchmark `amp` được chọn (`valid: true`, batch 16) đo được 1,857.98 ảnh/s, p50 3.346 ms, p95 3.617 ms và cold start chỉ riêng model là 0.207 s. Profile baseline đo được 8.524 ms chờ dữ liệu và 21.864 ms chuyển dữ liệu cộng tính toán mỗi bước. Đây là kết quả benchmark pipeline, không phải kiểm thử tải end-to-end của dịch vụ hóa đơn.

Các mô phỏng autoscale S2 được chạy lại với `cold_s = 0.207 s` từ kết quả S1 thật: p95 thời gian chờ của queue policy là 3 s, so với 131 s của CPU policy. Đây là mô phỏng chính sách dựa trên trace, không phải kiểm thử tải end-to-end của dịch vụ. Giả định cold start pod 20 s ở phần sizing bên dưới là cho toàn bộ quá trình khởi động triển khai, khác với cold start chỉ tải model được đo trong S1. Khả năng scale của Python thuần bị giới hạn, cho thấy chỉ tăng số process không giúp được logic ứng dụng CPU-bound.

## 3. Ước lượng quy mô

Tầng CPU cần `50 × 1.0 / (200 × 0.70) = 0.357`, làm tròn lên 1 replica. Theo định luật Little, số request đang xử lý là `L = 50 × 0.05 = 2.5`. Tầng GPU giả định một replica xử lý bền vững 20 request hóa đơn/s ở mức utilization mục tiêu; đây là giả định sizing cho ứng dụng, không phải số đo thông lượng ảnh S1. Tầng này cần `50 / (20 × 0.70) = 3.57`, làm tròn lên 4 replica, và có `L = 50 × 0.20 = 10` request đang xử lý.

Để sizing triển khai, tôi giả định pod cold start mất 20 s, bao gồm container và thời gian model sẵn sàng; con số này khác với phép đo 0.207 s chỉ tải model trong S1. Ở tải đỉnh, headroom cho cold start là `λ × T_cold = 50 × 20 = 1,000` request-giây; do đó warm pool và queue 20 s là phần dự phòng có chủ đích. Nếu request cần hoàn tất dưới 800 ms, 4 replica chỉ là sizing ban đầu, không thay thế được benchmark dịch vụ GPU end-to-end.

## 4. Kiến trúc

Một API Deployment tiền xử lý request rồi đưa công việc vào queue. `InferenceService` phục vụ model OCR trên các GPU T4 riêng và scale theo độ sâu queue. Một `Job` chuyển ảnh có độ tin cậy thấp sang khâu duyệt. Scale theo CPU không phù hợp vì trong phép đo, CPU utilization không phản ánh đúng lượng việc IO/queue đang chờ.

## 5. Chọn GPU và chia sẻ

Các replica T4 dùng riêng 1 GPU mỗi pod. Model được giả định đủ nhỏ để một GPU và 8 GB VRAM đáp ứng batch ban đầu; MIG dành cho các team khác hoặc workload batch có SLO thấp hơn. Kueue quota dành 4 GPU replica cho dịch vụ này và cho phép tối đa 2 replica vượt mức khi cần. Không bật MIG hoặc chia sẻ nhiều team trong pool phục vụ nóng vì tail latency của từng request sẽ khó dự đoán hơn.

## 6. Các tình huống lỗi

1. **Hóa đơn bị lệch hoặc hỏng:** phát hiện confidence dưới 0.80 hoặc lỗi parse; thử lại bước tiền xử lý và chuyển các trường chưa xử lý được sang hàng chờ duyệt.
2. **Queue inference tăng đột biến:** phát hiện queue depth vượt 100 hoặc p95 wait vượt 2 s; scale theo queue depth và trì hoãn các lượt xuất batch.
3. **CUDA OOM hoặc lỗi tải model:** readinessProbe không cho pod nhận traffic cho đến khi weights và trạng thái runtime đã sẵn sàng; phát hiện sự kiện OOM, rút pod khỏi phục vụ, khởi động lại và chuyển tải sang replica khác.
4. **Storage/object bị gián đoạn:** phát hiện 4xx/5xx tăng hoặc object-storage latency cao; trả 503 có thể retry và giữ lại upload id thay vì âm thầm mất yêu cầu.

## 7. Chi phí và đánh đổi

Chi phí tối thiểu là chạy liên tục 1 GPU: 24 GPU-giờ/ngày. Sizing tải đỉnh dùng liên tục 4 GPU: 96 GPU-giờ/ngày. Với giá `$0.35/GPU-hour`, chi phí là `$8.40/ngày` ở mức tối thiểu và `$33.60/ngày` ở tải đỉnh. Ước tính mỗi 1,000 request tốn `$0.06`, chưa tính lưu trữ hoặc phí duyệt thủ công.

Kết hợp serverless CPU/GPU có thể giảm chi phí nhàn rỗi, nhưng cold start 20 s sẽ làm phản hồi lúc burst chậm hơn và tăng thời gian chờ queue. MIG có thể giảm chi phí GPU cho hai nhóm tenant, đổi lại throughput thấp hơn và thêm overhead cách ly. Phương án này có lợi khi tải trung bình duy trì thấp hơn khoảng một GPU suốt ngày hoặc khi traffic ngoài giờ cao điểm chấp nhận được cold start 20 s.
