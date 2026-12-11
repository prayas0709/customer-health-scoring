#!/usr/bin/env python3
"""Score every account, evaluate the score against the churn label, write data/.

Risk score = 100 * sum(weight * factor), every factor in [0, 1]. The evaluation
asks the only question that matters for a health score: does the ranking put
the accounts that actually churned at the top?
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scoring"))

from factors import FACTORS, LABELS, WEIGHTS      # noqa: E402


def quantile(values, q):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def score_account(account):
    parts = {}
    for name, fn in FACTORS.items():
        risk, why = fn(account)
        parts[name] = {"risk": round(risk, 4), "why": why, "weight": WEIGHTS[name], "label": LABELS[name]}
    score = round(100 * sum(WEIGHTS[n] * parts[n]["risk"] for n in WEIGHTS), 1)
    drivers = sorted(parts.items(), key=lambda kv: -kv[1]["weight"] * kv[1]["risk"])[:3]
    return {
        "id": account["id"],
        "name": account["name"],
        "plan": account["plan"],
        "arr": account["arr"],
        "seats": account["seats"],
        "seats_active": account["seats_active"],
        "score": score,
        "band": None,  # set once the whole book is scored, from the distribution
        "churned": account["churned"],
        "factors": parts,
        "drivers": [{"factor": n, "label": p["label"], "contribution": round(p["weight"] * p["risk"] * 100, 1)} for n, p in drivers],
        "usage_30d": account["daily_usage"][-30:],
        "usage_change": parts["usage_trend"]["why"],
    }


def auc(scored):
    """Rank-based AUC (Mann-Whitney U), no dependencies."""
    pos = [s["score"] for s in scored if s["churned"]]
    neg = [s["score"] for s in scored if not s["churned"]]
    if not pos or not neg:
        return 0.0
    wins = 0.0
    for p in pos:
        for n in neg:
            wins += 1.0 if p > n else 0.5 if p == n else 0.0
    return wins / (len(pos) * len(neg))


def precision_at(scored, k):
    top = sorted(scored, key=lambda s: -s["score"])[:k]
    return sum(1 for s in top if s["churned"]) / k


def calibration(scored, buckets=5):
    ordered = sorted(scored, key=lambda s: -s["score"])
    size = max(1, len(ordered) // buckets)
    out = []
    for i in range(buckets):
        chunk = ordered[i * size:(i + 1) * size] if i < buckets - 1 else ordered[i * size:]
        if not chunk:
            continue
        out.append({
            "band": f"{i * size + 1}-{i * size + len(chunk)}",
            "score_range": f"{chunk[-1]['score']:.0f}-{chunk[0]['score']:.0f}",
            "accounts": len(chunk),
            "churned": sum(1 for s in chunk if s["churned"]),
            "rate": round(100 * sum(1 for s in chunk if s["churned"]) / len(chunk), 1),
        })
    return out


def main():
    accounts = json.loads((ROOT / "data" / "accounts.json").read_text())
    scored = [score_account(a) for a in accounts]
    scored.sort(key=lambda s: -s["score"])
    # Bands come from the book itself: the top decile is high risk, the next
    # 25% is watch. A fixed cut-off would mean nothing across different books.
    high_cut = quantile([s["score"] for s in scored], 0.90)
    watch_cut = quantile([s["score"] for s in scored], 0.65)
    for s in scored:
        s["band"] = "high" if s["score"] >= high_cut else "watch" if s["score"] >= watch_cut else "healthy"

    churned = sum(1 for s in scored if s["churned"])
    top20 = precision_at(scored, 20)
    base_rate = churned / len(scored)
    summary = {
        "accounts": len(scored),
        "churned": churned,
        "churn_rate": round(100 * base_rate, 1),
        "auc": round(auc(scored), 3),
        "precision_at_20": round(100 * top20, 1),
        "lift_at_20": round(top20 / base_rate, 2) if base_rate else 0,
        "high_band": sum(1 for s in scored if s["band"] == "high"),
        "watch_band": sum(1 for s in scored if s["band"] == "watch"),
        "arr_at_risk": sum(s["arr"] for s in scored if s["band"] == "high"),
        "weights": WEIGHTS,
        "high_cut": high_cut,
        "watch_cut": watch_cut,
    }
    (ROOT / "data" / "scores.json").write_text(json.dumps(scored, indent=0))
    (ROOT / "data" / "summary.json").write_text(json.dumps({
        "summary": summary,
        "calibration": calibration(scored),
        "bands": ["high", "watch", "healthy"],
    }, indent=1))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
