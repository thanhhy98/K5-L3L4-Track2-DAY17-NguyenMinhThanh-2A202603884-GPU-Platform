# Invoice OCR at 100x scale

## 1. Application and load

Store staff upload invoices for automatic extraction. A request is resized and normalized on CPU, sent to OCR inference on GPU, validated, then returned or sent to human review. The base assumption is 300 stores with 2,000 active staff: during a 10-minute close, about 50 peak requests/s and average traffic is 10 requests/s (`peak_to_avg: 5`). This is a scenario assumption rather than a measured production trace. p95 SLO is 800 ms.

## 2. Bottleneck

CPU preprocessing is modest, with 200 requests/s per replica. OCR is the GPU bottleneck. The local S1 result is a fixture, not a real GPU measurement: `X_gpu_img_s = 2500` and `T_cold_s = 20 s` are placeholder evidence and must not be treated as actual throughput. The S2 run shows that queue-driven scaling is important: with a 20 s cold start, queue policy p95 wait was 12 s versus 131 s for CPU policy. Pure-Python scaling was limited, reinforcing that process count alone does not help CPU-bound application logic.

## 3. Sizing

The CPU tier uses 50 × 1.0 / (200 × 0.70) = 0.357, rounded to 1 replica. It has Little's Law `L = 50 × 0.05 = 2.5` in-flight requests. The GPU tier uses 50 / (20 × 0.70) = 3.57, rounded to 4 replicas. It has `L = 50 × 0.20 = 10` in-flight requests.

At peak arrival, cold-start headroom is `λ × T_cold = 50 × 20 = 1,000` request-seconds; the 20 s warm pool and queue are therefore deliberate spare capacity. If requests must complete below 800 ms, 4 replicas is an initial sizing target, not a substitute for a real GPU benchmark.

## 4. Architecture

An API Deployment performs preprocessing and enqueues work. An `InferenceService` serves the OCR model on dedicated T4 GPUs and scales from queue depth. A review `Job` receives low-confidence images. This is better than CPU scaling because observed CPU utilization did not track IO/queue backlog.

## 5. GPU choice and sharing

T4 dedicated replicas use 1 GPU per pod. The model is small enough that one GPU and 8 GB VRAM are sufficient for the initial batch; MIG is reserved for separate teams or lower-SLO batch work. Kueue quotas hold 4 GPU replicas for this service and allow up to 2 overflow replicas. MIG or multi-team sharing is not enabled in the serving hot pool because single-request tail latency would become less predictable.

## 6. Failure modes

1. **Skewed or damaged invoice:** detect confidence below 0.80 or parse errors; retry preprocessing and send unresolved fields to review.
2. **Inference queue burst:** detect queue depth above 100 or p95 wait above 2 s; scale by queue depth and defer batch exports.
3. **CUDA OOM or model-load failure:** readinessProbe rejects pods until weights and KV/runtime state are loaded; detect OOM events, drain the pod, restart it, and fail over to another replica.
4. **Storage/object outage:** detect elevated 4xx/5xx and object-storage latency; return a retriable 503 and preserve upload ids instead of silently accepting loss.

## 7. Cost and tradeoffs

Minimum cost is 1 GPU continuously: 24 GPU-hours/day. Peak sizing uses 4 GPUs continuously: 96 GPU-hours/day. At `$0.35/GPU-hour`, this is `$8.40/day` minimum and `$33.60/day` peak. Each 1,000 requests is estimated at `$0.06`, assuming no storage or review charges.

A serverless CPU/GPU mix could reduce idle cost, but the 20 s cold start would violate burst response and add queue wait. MIG would reduce GPU cost for two tenant classes, with lower throughput and more isolation overhead. The break-even is when sustained average load stays below roughly one GPU for a full day or when off-peak traffic can tolerate 20 s cold starts.
