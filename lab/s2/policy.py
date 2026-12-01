"""Section 2 · autoscaling policies.  YOU EDIT THIS FILE (policy_queue).

A policy is called every DECIDE_EVERY seconds with an observation and a dict it may use
as memory. It returns the number of workers it wants (the controller clamps to [MIN, MAX]).

    Obs fields:
      t            seconds since start
      waiting      tasks in the queue, not started
      running      tasks being served right now
      ready        workers that finished cold start and take work
      starting     workers still in cold start (they cost money, serve nothing)
      cpu          mean CPU utilisation of ready workers, 0..1
      cold_s       cold start of one worker, seconds (from your Section 1 result)
      capacity     tasks/s one ready worker can serve
"""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_WORKERS, MAX_WORKERS = 1, 16
DECIDE_EVERY = 5


@dataclass
class Obs:
    t: float
    waiting: int
    running: int
    ready: int
    starting: int
    cpu: float
    cold_s: float
    capacity: float


def policy_cpu(obs: Obs, mem: dict) -> int:
    """Baseline, shaped like the Kubernetes HPA: desired = ceil(current * metric / target),
    tolerance 10 %, scale-down only after the recommendation has stayed lower for 30 s."""
    target, tol, window = 0.60, 0.10, 30
    current = obs.ready + obs.starting
    ratio = obs.cpu / target
    desired = current if abs(ratio - 1) <= tol else math.ceil(current * ratio)
    hist = mem.setdefault("recs", [])
    hist.append((obs.t, desired))
    mem["recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= window]
    if desired < current:
        desired = max(d for _, d in hist)
    return desired


def policy_queue(obs: Obs, mem: dict) -> int:
    """Scale to the work waiting/running that must be cleared by the next decision."""
    work = obs.waiting + obs.running
    clearance = max(obs.capacity * DECIDE_EVERY, 1.0)
    desired = max(MIN_WORKERS, math.ceil(work / clearance))

    current = obs.ready + obs.starting
    if obs.waiting > 0:
        desired = max(desired, obs.ready + math.ceil(obs.waiting / clearance))
        desired = max(desired, current + (1 if current < desired else 0))

    desired = min(MAX_WORKERS, desired)
    if desired >= current:
        mem.pop("scale_down_recs", None)
        return desired

    hist = mem.setdefault("scale_down_recs", [])
    hist.append((obs.t, desired))
    mem["scale_down_recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= 30]
    if obs.waiting == 0:
        return max(d for _, d in hist) if hist else desired
    return current


POLICIES = {"cpu": policy_cpu, "queue": policy_queue}
