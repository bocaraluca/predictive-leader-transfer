"""Small made-up example that shows second by second how the reactive and the
predictive rules decide (no cluster needed)

  seconds 0-14: normal latency around 15 ms (learning phase)
  seconds 15-24: still normal
  seconds 25-44: the leader gets 3 ms slower every second

Usage:
  python scripts/toy_example.py
"""
import statistics

from features import slope, smooth, threshold

NORMAL = [15, 14, 16, 15, 13, 17, 15, 14, 16, 15, 14, 16, 15, 15, 14]
latency = NORMAL + [15, 16, 14, 15, 15, 16, 14, 15, 16, 15] + [15 + 3 * i for i in range(1, 21)]

LEARN, WINDOW, HORIZON, K = 15, 10, 10, 5
normal, limit = threshold(latency[:LEARN], 3.0, 20.0, "median")
print(f"learning phase: normal latency = {normal:.1f} ms, threshold = {limit:.1f} ms\n")
print(" t   r(t)   s(t)   slope  predicted  reactive  predictive")

slow_count = alarm_count = 0
reactive_at = predictive_at = None
for t in range(LEARN, len(latency)):
    s = smooth(latency[:t + 1])
    recent = s[-WINDOW:]
    beta = slope(recent)
    predicted = statistics.mean(recent[-3:]) + beta * HORIZON

    slow_count = slow_count + 1 if s[-1] > limit else 0
    alarm_count = alarm_count + 1 if predicted > limit else 0
    if reactive_at is None and slow_count >= K:
        reactive_at = t
    if predictive_at is None and alarm_count >= 2:
        predictive_at = t

    r_mark = "MOVE" if t == reactive_at else f"{slow_count}/{K}"
    p_mark = "MOVE" if t == predictive_at else f"{alarm_count}/2"
    if t >= 22:
        print(f"{t:2d} {latency[t]:6.0f} {s[-1]:6.1f} {beta:7.2f} {predicted:10.1f} {r_mark:>9s} {p_mark:>11s}")
    if reactive_at is not None:
        break

print(f"\nreactive moves the leader at t={reactive_at}, predictive at t={predictive_at}: "
      f"{reactive_at - predictive_at} seconds earlier")
