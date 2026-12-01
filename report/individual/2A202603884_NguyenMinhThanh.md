# Báo cáo cá nhân · Lab 17

## 1. Thông tin học viên

- Họ và tên: Nguyễn Minh Thành
- MSSV: 2A202603884
- Lớp: K5 / L3/L4 / Track 2
- Email:
- Link repo bài nộp:
- Ngày học Day17 theo lịch lớp:
- Môi trường S1: Linux CPU-only, PyTorch `2.15.0+cpu`, không có CUDA/ROCm/GPU.
- Môi trường S2: Linux x86_64, Python 3.14.4, 4 CPU workers được gợi ý.
- Nguồn S1: fixture dự phòng `fixtures/s1_example.json`, giữ `valid: false`; không có số đo GPU thật của tôi.

## 2. Tóm tắt cách làm

CP1 xác nhận laptop và spawn/IO đạt. Vì máy chạy PyTorch CPU-only và không có GPU khả dụng, S1 sử dụng fixture theo hướng dẫn thay vì giả đo GPU. CP3 lưu dự đoán trước khi chạy matrix, rồi sửa spawn/process/async để 12 ô chạy. CP4 sửa sharding và policy queue, chạy hai mô phỏng và export S2. CP5 thiết kế OCR invoice 100× tải với sizing, manifest, failure mode và chi phí.

## 3. Kết quả và bằng chứng

### S1 — GPU

- Dẫn đến [mô tả môi trường](../../results/env.json).
- Dữ liệu S1 chưa đo được trên GPU; [s1.json](../../results/s1.json) là bản sao giữ nguyên fixture với `fixture: true`, `valid: false`.
- Vì không có dữ liệu baseline/profile/ba lượt tối ưu hợp lệ, STACK và OPTIMISE chưa thể là kết quả tự đo.

### S2 — Cụm worker

- [Dự đoán ban đầu](../../submission/s2/predictions.yaml), commit trước matrix.
- [FINDINGS.md](../../submission/s2/FINDINGS.md) và [s2.json](../../results/s2.json).
- Matrix 12/12 ô chạy được.
- Spawn chạy thành công trên Linux với start method `spawn`.
- 6000 kiện: 6000 xử lý đúng một lần, 0 trùng, 0 mất, imbalance 1.05×.
- Queue policy p95 wait 12 s, worker-seconds 610, cost 2719.2; CPU policy p95 wait 131 s, worker-seconds 213, cost 21892.0 trên seed 1458/cold 20 s.

### S3 — Thiết kế scale

- [design.yaml](../../submission/s3/design.yaml)
- [DESIGN.md](../../submission/s3/DESIGN.md)
- [OCR inference manifest](../../submission/s3/manifests/ocr-inference.yaml)
- [Preprocess manifest](../../submission/s3/manifests/preprocess.yaml)

## 4. Quyết định kỹ thuật

Dùng process cho W1 chỉ đạt 1.59× vì workload Python thuần bị GIL giữ ở path tuần tự; process thêm ít giá trị ngoài việc chạy trên từng core. SHA-256 đạt 1.87× bằng threads. W3 đạt 3.86× bằng threads, 3.81× bằng async và 3.55× bằng processes, cho thấy IO-bound nên overlap chứ không cần process.

Sharding dùng SHA-256 trên toàn bộ parcel id thay vì hash phụ thuộc PID/process và thay khóa depot bị lệch. Shard của W1 scale fitting cho `s = 0.0632`, tức phần không song song hóa là khoảng 6.32%.

## 5. Khó khăn và cách xử lý

- Không có NVIDIA GPU hoặc ROCm: đã lưu `env.json`, tuyên bố fixture và không ghi fixture thành số đo thật.
- Torch CPU-only với phiên bản torchvision: đã xác minh để không sửa source khóa hay file benchmark.
- `run_processes` dùng lambda local không thể pickle dưới spawn: thay bằng `submit(fn, *task)`.
- Async chưa có implementation: dùng `asyncio.Semaphore(n)` và `asyncio.gather` để giữ thứ tự task.
- Demo spawn chạy code pool khi import: thêm guard `if __name__ == "__main__"`.

## 6. Tự đánh giá

Đã hoàn thành CP1 laptop và MSSV, CP3–CP4, CP5. CP2 không đạt vì thiếu GPU thật. `python run.py s3 check` đạt 19/19. `python run.py grade` chỉ là ước tính script, không thay điểm chính thức hoặc seed ẩn.

AI được dùng để đọc lỗi, triển khai theo hướng dẫn repo, viết báo cáo và kiểm chứng bằng lệnh chạy; các kết quả S2 là kết quả đo trên laptop, không có số đo giả hoặc sửa tay.

## 7. Tài liệu tham khảo

- Hướng dẫn setup, checkpoint và rubric trong repo.
- PyTorch và torchvision package metadata đã kiểm tra từ môi trường local.
