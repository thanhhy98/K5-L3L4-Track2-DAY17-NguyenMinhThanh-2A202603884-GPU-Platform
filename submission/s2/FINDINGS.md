# Section 2 findings

## Predictions vs measured matrix

Matrix: 4 workers, 12/12 executions completed.

| Workload | Mode | Predicted speed-up | Measured speed-up | Result |
|---|---|---:|---:|---|
| W1 route cost | Threads | 1.0x | 0.81x | Slower because the pure-Python loop stays under the GIL. |
| W1 route cost | Processes | 3.5x | 1.59x | Spawn/process overhead and the CPU limit reduce scaling. |
| W1 route cost | Async | 1.0x | 1.00x | Correct: async overlap does not add CPU computation. |
| W2 checksum | Threads | 3.5x | 1.87x | SHA-256 releases the GIL, but only 4 CPU workers are available. |
| W2 checksum | Processes | 3.5x | 1.66x | Separate interpreters scale, but spawn and memory/IPC overhead matter. |
| W2 checksum | Async | 1.0x | 0.94x | Correct: async cannot parallelize blocking C/CPU work. |
| W3 remote call | Threads | 4.0x | 3.86x | Close to prediction; threads overlap the 60 ms socket waits. |
| W3 remote call | Processes | 3.5x | 3.55x | Close to prediction; process overhead is modest for this IO workload. |
| W3 remote call | Async | 4.0x | 3.81x | Close to prediction; the semaphore bounded overlapping socket calls. |

The largest missed prediction was W1 processes, which I predicted at 3.5x but measured at 1.59x. This workload is CPU-bound Python, yet process spawn and the 4-core host limit are more significant than the idealized 4-worker estimate. W2 processes was also lower than predicted because hashing has more process and memory overhead than the thread path.

## Amdahl fit

Fitting the W1 process measurements to `S(n) = 1 / (s + (1-s)/n)` gives:

- `s = 0.0632`
- Speed-up: 1.00x, 2.40x, 5.06x, 4.98x at 1, 2, 4, 8 processes

About 6.32% of the effective W1 work is serial, so scaling rises through 4 processes and nearly flattens at 8. Spawn overhead and the host CPU count explain the 8-process result.

## Autoscaling policies

With the measured model cold start of 0.207 s, seed 1458:

- CPU policy: p95 wait 131 s, worker-seconds 213, cost 21892.0
- Queue policy: p95 wait 3 s, worker-seconds 255, cost 332.2
- Queue-policy cost is about 65.9x lower for this run.

The CPU policy stayed on one worker because ready-worker CPU stayed low for an IO-bound queue. The queue policy saw waiting work, scaled capacity ahead, and cut p95 wait. It also paid for more workers, but that tradeoff was much cheaper than late waiting under the stated cost formula.

## Sharding

Stable SHA-256 hashing over the full parcel id produced 6000 processed exactly once: 0 duplicates, 0 missing, and 1.05x imbalance across 4 processes.
