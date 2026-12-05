"""Trains the logistic regression model used by controller.py --mode logistic

Uses the probes.csv files from older runs (by default the case study runs)
For every second after the learning phase, for the node that was leader at that second:
  x = the 4 inputs from features.py, computed only from the past
  y = 1 if that node went above the threshold in the next 10 seconds, otherwise 0

Usage:
  python scripts/train_logistic.py --runs "results/net-gradual/*_rep*" --out models/logistic.json
"""
import argparse
import glob
import json
import os

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score

from features import FEATURES, smooth, threshold, leader_features


def samples_from_run(folder, args):
    """Reads one run and returns its inputs X and labels y"""
    probes = pd.read_csv(os.path.join(folder, "probes.csv"))

    # one entry per second: (response time of every node, name of the leader)
    ticks = []
    for _, group in probes.groupby("timestamp", sort=True):
        rtts = dict(zip(group["node"], group["rtt_ms"]))
        leaders = group[group["is_leader"] == 1]["node"].tolist()
        ticks.append((rtts, leaders[0] if leaders else None))

    # same threshold as the controller, from the first seconds of the run
    learned = [rtts[leader] for rtts, leader in ticks[:args.calibration] if leader]
    normal, limit = threshold(learned, args.factor, args.min_margin, "noise")

    nodes = sorted(ticks[0][0])
    series = {n: [rtts.get(n, 2000.0) for rtts, _ in ticks] for n in nodes}
    smoothed = {n: smooth(series[n]) for n in nodes}

    X, y = [], []
    for t in range(args.calibration, len(ticks) - args.horizon):
        leader = ticks[t][1]
        if leader is None:
            continue
        # only the last 60 seconds, like the history kept by the controller
        past = {n: series[n][max(0, t - 59):t + 1] for n in nodes}
        x = leader_features(past[leader], [past[n] for n in nodes if n != leader],
                            normal, args.window, args.horizon)
        if x is None:
            continue
        # label: did this node become slow in the next seconds?
        future = smoothed[leader][t + 1:t + args.horizon + 1]
        X.append(x)
        y.append(int(max(future) > limit))
    return X, y


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", default="results/net-gradual/*_rep*", help="folders of the runs used for training")
    p.add_argument("--out", default="models/logistic.json")
    p.add_argument("--calibration", type=int, default=15)
    p.add_argument("--factor", type=float, default=3.0)
    p.add_argument("--min-margin", type=float, default=20.0)
    p.add_argument("--window", type=int, default=10)
    p.add_argument("--horizon", type=int, default=10)
    args = p.parse_args()

    X, y = [], []
    folders = sorted(f for f in glob.glob(args.runs) if os.path.exists(os.path.join(f, "probes.csv")))
    for folder in folders:
        xs, ys = samples_from_run(folder, args)
        X += xs
        y += ys
    print(f"{len(folders)} runs, {len(y)} samples, {sum(y)} with label 1 (leader becomes slow)")

    # inputs are scaled (mean 0, std 1); balanced because there are fewer 1s than 0s
    df = pd.DataFrame(X, columns=FEATURES)
    mean, std = df.mean(), df.std().replace(0, 1)
    clf = LogisticRegression(class_weight="balanced")
    clf.fit((df - mean) / std, y)

    pred = clf.predict((df - mean) / std)
    print(f"on the training data: precision={precision_score(y, pred):.2f} recall={recall_score(y, pred):.2f}")
    for name, coef in zip(FEATURES, clf.coef_[0]):
        print(f"  weight of {name:13s} {coef:+.2f}")

    # saved as plain numbers, so the controller does not need scikit-learn
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    model = {"features": FEATURES, "mean": mean.tolist(), "std": std.tolist(),
             "coef": clf.coef_[0].tolist(), "intercept": float(clf.intercept_[0]),
             "trained_on": folders}
    with open(args.out, "w") as f:
        json.dump(model, f, indent=2)
    print(f"model saved to {args.out}")


if __name__ == "__main__":
    main()