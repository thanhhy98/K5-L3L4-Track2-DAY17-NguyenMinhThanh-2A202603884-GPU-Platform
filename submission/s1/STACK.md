# Stack phần cứng và phần mềm S1

## Môi trường đo

Lượt chạy S1 dùng Tesla T4 với 15,360 MiB bộ nhớ và compute capability 7.5 (SM 7.5). Máy chủ báo Linux 6.6.159+ trên x86_64 với Python 3.13.16. NVIDIA driver là 580.82.07. PyTorch là 2.14.1+cu130, dùng CUDA 13.0 và cuDNN 9.2.8.

Chuỗi stack:

```text
Tesla T4 (SM 7.5)
  -> NVIDIA driver 580.82.07
  -> PyTorch 2.14.1+cu130 / CUDA runtime 13.0
  -> cuDNN 9.2.8
  -> pipeline train và inference ResNet-18 của S1
```

## Câu hỏi về tính tương thích

1. Nếu PyTorch CUDA wheel yêu cầu runtime mới hơn mức NVIDIA driver đã cài hỗ trợ, bước khởi tạo CUDA hoặc một phép toán CUDA có thể lỗi tại ranh giới tương thích driver/runtime. Một lỗi thường gặp là phiên bản CUDA driver không đủ cho CUDA runtime. Lỗi nằm ở tầng thấp hơn mã model, không phải do kiến trúc ResNet.
2. Binary chỉ chứa kernel cho SM 9.0 không được biên dịch cho SM 7.5 của T4. Nếu không có PTX fallback tương thích, chạy kernel đó trên T4 sẽ lỗi; thông báo thường gặp là “no kernel image is available for execution on the device.”
