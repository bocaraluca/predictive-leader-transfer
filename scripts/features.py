"""Functions used by both controller.py and train_logistic.py
(so the model is trained on the same values the controller sees)"""
import math
import statistics

FEATURES = ["level", "trend", "noise", "vs_followers"]


def slope(values):
    """Slope of the line that best fits the values (least squares), one value per second"""
    n = len(values)
    mean_x = (n - 1) / 2
    mean_y = sum(values) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in enumerate(values))
    den = sum((x - mean_x) ** 2 for x in range(n))
    return num / den


def smooth(history):
    """Each value is replaced by the median of it and the 2 values before it"""
    return [statistics.median(history[max(0, i - 2):i + 1]) for i in range(len(history))]


def threshold(learned, factor, min_margin, mode):
    """Returns (normal latency, threshold) from the leader times in the learning phase
    median: max(factor * normal, normal + margin), like in the case study
    noise: also at least margin above the 95th percentile of the normal times"""
    normal = statistics.median(smooth(learned))
    value = max(factor * normal, normal + min_margin)
    if mode == "noise":
        p95 = sorted(learned)[int(0.95 * (len(learned) - 1))]
        value = max(value, p95 + min_margin)
    return normal, value


def leader_features(leader_history, follower_histories, normal, window=10, horizon=10):
    """The 4 inputs of the logistic model (None if there are not enough values yet)
    level: current leader latency / normal
    trend: how much it would grow in the next horizon seconds / normal
    noise: how much the latency jumps around / normal
    vs_followers: leader latency / latency of the fastest follower"""
    if len(leader_history) < window:
        return None
    s = smooth(leader_history)[-window:]
    level = statistics.mean(s[-3:])
    trend = slope(s) * horizon
    noise = statistics.pstdev(leader_history[-window:])
    others = [statistics.median(h[-5:]) for h in follower_histories if h]
    fastest = min(others) if others else normal
    return [level / normal, trend / normal, noise / normal, level / max(fastest, 0.1)]


def probability(model, x):
    """Probability that the leader becomes slow, using the model saved by train_logistic.py"""
    z = model["intercept"]
    for value, mean, std, coef in zip(x, model["mean"], model["std"], model["coef"]):
        z += coef * (value - mean) / std
    return 1 / (1 + math.exp(-z))