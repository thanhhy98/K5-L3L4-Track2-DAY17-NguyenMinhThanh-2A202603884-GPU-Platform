# Báo cáo cá nhân · Lab 17

## 1. Thông tin học viên

- Họ và tên: Nguyễn Minh Thành
- MSSV: 2A202603884
- Lớp: K5 / L3/L4 / Track 2
- Email: thanhhy98@gmail.com
- Link repo bài nộp: https://github.com/thanhhy98/K5-L3L4-Track2-DAY17-NguyenMinhThanh-2A202603884-GPU-Platform
- Ngày học Day17 theo lịch lớp:
- Môi trường S1: Colab Linux 6.6.159+ x86_64, Python 3.13.16, Tesla T4 (15,360 MiB, SM 7.5), NVIDIA driver 580.82.07, PyTorch `2.14.1+cu130`, CUDA 13.0, cuDNN 9.2.8.
- Môi trường S2: Linux x86_64, Python 3.14.4, 4 CPU workers được gợi ý.
- Nguồn S1: số đo GPU thật trên Colab T4; kết quả chọn `amp` có `valid: true`.

## 2. Tóm tắt cách làm

CP1 xác nhận laptop và spawn/IO đạt. S1 được đo trên Colab T4 vì laptop là môi trường CPU-only. CP2 gồm baseline/profile trước khi sửa và ba cấu hình thay đổi được benchmark trên GPU. CP3 lưu dự đoán trước khi chạy matrix, rồi sửa spawn/process/async để 12 ô chạy. CP4 sửa sharding và policy queue, chạy hai mô phỏng và export S2. CP5 thiết kế OCR invoice 100× tải với sizing, manifest, failure mode và chi phí.

## 3. Kết quả và bằng chứng

### S1 — GPU

- [Môi trường](../../results/env.json), [kết quả S1 đã export](../../results/s1.json), [profile baseline](../../results/s1/profile_baseline_summary.json), và các benchmark: [baseline](../../results/s1/bench_baseline.json), [amp](../../results/s1/bench_amp.json), [workers2_real](../../results/s1/bench_workers2_real.json), [workers4_real](../../results/s1/bench_workers4_real.json).
- Baseline: train 738 img/s; inference 1,847 img/s; p95 3.60 ms; cold start 0.2 s. Baseline profile: 8.524 ms data wait and 21.864 ms move-plus-compute per step.
- Selected `amp` run: 770 train img/s; 1,858 inference img/s; p95 3.617 ms; cold start 0.207 s; agreement 1.000; benchmark `valid: true`.
- `workers2_real` used 2 workers and is valid: 784 train img/s, 1,796 inference img/s, p95 8.324 ms, cold start 0.251 s, agreement 1.000.
- `workers4_real` used 4 workers and is valid: 778 train img/s, 1,015 inference img/s, p95 14.652 ms, cold start 0.308 s, agreement 1.000. The earlier `workers2` and `workers4` tags used `NUM_WORKERS = 0`; they are not treated as worker-count experiments.
- The S2 autoscale simulations were rerun using the measured model-only `cold_s = 0.207 s`: queue policy p95 wait 3 s, 255 worker-seconds, cost 332.2; CPU policy p95 wait 131 s, 213 worker-seconds, cost 21892.0 (seed 1458). This is a trace simulation, not an end-to-end service test.

### S2 — Cụm worker

- [Dự đoán ban đầu](../../submission/s2/predictions.yaml), commit trước matrix.
- [FINDINGS.md](../../submission/s2/FINDINGS.md) và [s2.json](../../results/s2.json).
- Matrix 12/12 ô chạy được.
- Spawn chạy thành công trên Linux với start method `spawn`.
- 6000 kiện: 6000 xử lý đúng một lần, 0 trùng, 0 mất, imbalance 1.05×.
- Queue policy p95 wait 3 s, worker-seconds 255, cost 332.2; CPU policy p95 wait 131 s, worker-seconds 213, cost 21892.0 trên seed 1458/cold 0.207 s.

### S3 — Thiết kế scale

- [design.yaml](../../submission/s3/design.yaml)
- [DESIGN.md](../../submission/s3/DESIGN.md)
- [OCR inference manifest](../../submission/s3/manifests/ocr-inference.yaml)
- [Preprocess manifest](../../submission/s3/manifests/preprocess.yaml)

## 4. Quyết định kỹ thuật

Dùng AMP làm cấu hình S1 được export: train throughput tăng nhẹ so với baseline trong khi inference throughput gần như giữ nguyên. Với AMP vẫn bật, 2 workers tăng train throughput nhưng p95 inference tăng lên 8.324 ms; 4 workers làm inference chậm hơn rõ rệt. Các số này cho thấy cần cân nhắc tail latency, không chỉ train throughput.

Dùng process cho W1 chỉ đạt 1.59× vì workload Python thuần bị GIL giữ ở path tuần tự; process thêm ít giá trị ngoài việc chạy trên từng core. SHA-256 đạt 1.87× bằng threads. W3 đạt 3.86× bằng threads, 3.81× bằng async và 3.55× bằng processes, cho thấy IO-bound nên overlap chứ không cần process.

Sharding dùng SHA-256 trên toàn bộ parcel id thay vì hash phụ thuộc PID/process và thay khóa depot bị lệch. Shard của W1 scale fitting cho `s = 0.0632`, tức phần không song song hóa là khoảng 6.32%.

## 5. Khó khăn và cách xử lý

- Laptop ban đầu chỉ có PyTorch CPU-only và không thấy GPU; chuyển S1 sang Colab T4 và giữ `env.json` cùng benchmark/profile làm bằng chứng.
- Dữ liệu CIFAR-10 được tải trong Colab trước khi chạy baseline.
- `run_processes` dùng lambda local không thể pickle dưới spawn: thay bằng `submit(fn, *task)`.
- Async chưa có implementation: dùng `asyncio.Semaphore(n)` và `asyncio.gather` để giữ thứ tự task.
- Demo spawn chạy code pool khi import: thêm guard `if __name__ == "__main__"`.

## 6. Tự đánh giá

Đã hoàn thành CP1–CP5 theo trạng thái `python run.py status` (14/14). `python run.py s3 check` đạt 19/19. `python run.py grade` chỉ là ước tính script, không thay điểm chính thức hoặc seed ẩn; rubric lưu ý các ngưỡng speed-up GPU vẫn tạm thời/chưa hiệu chuẩn.

AI được dùng để giải thích lỗi và gợi ý AMP; các thay đổi và phép đo được chạy, kiểm chứng trên môi trường của tôi. AI cũng hỗ trợ cập nhật văn bản báo cáo/design; tôi cần tự rà soát và có thể giải thích các số liệu, giả định và quyết định kỹ thuật trong vấn đáp.

## 7. Tài liệu tham khảo

- Hướng dẫn setup, checkpoint và rubric trong repo.
- PyTorch và torchvision package metadata đã kiểm tra từ môi trường local.
