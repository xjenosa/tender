import math

PER_THOUSAND = 1000
P95 = 0.95
CALIBRATION_BANDS = 5


def _share(part, whole):
    return part / whole if whole else None


def confusion(pairs):
    counts = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for relevant, predicted in pairs:
        if relevant and not predicted:
            key = "fn"
        elif predicted and not relevant:
            key = "fp"
        elif predicted:
            key = "tp"
        else:
            key = "tn"
        counts[key] += 1
    return counts


def metrics(pairs):
    c = confusion(pairs)
    return {**c, "recall": _share(c["tp"], c["tp"] + c["fn"]),
            "precision": _share(c["tp"], c["tp"] + c["fp"])}


def percentile(values, share):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(share * len(ordered)) - 1)]


def call_summary(results):
    n = len(results)
    latencies = [r["latency_s"] for r in results]
    costs = [r["cost"] for r in results if r["cost"] is not None]
    total_cost = sum(costs) if costs else None
    speeds = [r["tokens_per_second"] for r in results if r.get("tokens_per_second")]
    return {
        "calls": n,
        "errors": sum(1 for r in results if r["error"]),
        "malformed": sum(1 for r in results if r["malformed"]),
        "latency_mean": sum(latencies) / n if n else None,
        "latency_p95": percentile(latencies, P95),
        "cost": total_cost,
        "cost_per_thousand": total_cost / n * PER_THOUSAND if total_cost is not None and n else None,
        "tokens_per_second": sum(speeds) / len(speeds) if speeds else None,
        "input_tokens": sum(r["input_tokens"] or 0 for r in results),
        "output_tokens": sum(r["output_tokens"] or 0 for r in results),
    }


def calibration(items, bands=CALIBRATION_BANDS):
    scored = [(i["probability"], bool(i["relevant"])) for i in items if i["probability"] is not None]
    if not scored:
        return None
    groups = {}
    for p, relevant in scored:
        groups.setdefault(min(int(p * bands), bands - 1), []).append((p, relevant))
    return {
        "count": len(scored),
        "brier": sum((p - relevant) ** 2 for p, relevant in scored) / len(scored),
        "bands": [{"low": k / bands, "high": (k + 1) / bands, "count": len(g),
                   "mean_probability": sum(p for p, _r in g) / len(g),
                   "relevant_share": sum(1 for _p, r in g if r) / len(g)}
                  for k, g in sorted(groups.items())],
    }


def sweep(items, thresholds):
    rows = []
    for t in thresholds:
        alone = [(i["relevant"], i["probability"] is not None and i["probability"] >= t) for i in items]
        hybrid = [(i["relevant"], i["gate"] or (i["probability"] is not None and i["probability"] >= t))
                  for i in items]
        rows.append({"threshold": t, "alone": metrics(alone), "hybrid": metrics(hybrid)})
    return rows


def cohen_kappa(pairs):
    n = len(pairs)
    if not n:
        return None
    agreed = sum(1 for a, b in pairs if a == b) / n
    chance = sum((sum(1 for a, _b in pairs if a == c) / n) * (sum(1 for _a, b in pairs if b == c) / n)
                 for c in {x for pair in pairs for x in pair})
    return None if chance == 1 else (agreed - chance) / (1 - chance)


def fleiss_kappa(rows):
    if not rows or any(len(r) != len(rows[0]) or len(r) < 2 for r in rows):
        return None
    raters = len(rows[0])
    categories = {x for r in rows for x in r}
    agreed = sum((sum(r.count(c) ** 2 for c in categories) - raters) / (raters * (raters - 1))
                 for r in rows) / len(rows)
    chance = sum((sum(r.count(c) for r in rows) / (len(rows) * raters)) ** 2 for c in categories)
    return None if chance == 1 else (agreed - chance) / (1 - chance)
