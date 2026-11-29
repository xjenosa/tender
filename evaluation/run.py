import os
import sys
import csv
import argparse

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ai_relevance
import db
import tender_filter
import scoring

DEFAULT_LABELS = os.path.join(REPO_ROOT, "evaluation", "labels.csv")
DEFAULT_OUT = os.path.join(REPO_ROOT, "data", "evaluation")
DEFAULT_MODELS = ("google/gemini-3.5-flash-lite", "typesafe/jev-1.13", "typesafe/jev-1.14")
THRESHOLDS = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
SCORED = {"0": False, "1": True}
LOCAL_PREFIX = "ollama:"
LOCAL_TIMEOUT_S = 120
WARMUP_TITLE = "Pengadaan Pompa"
BYTES_PER_GB = 1024 ** 3
RESULT_COLUMNS = ("ref", "title", "label", "model", "served_model", "predicted", "probability", "why", "malformed",
                  "error", "latency_s", "tokens_per_second", "input_tokens", "output_tokens", "cost")


def load_labels(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [{"ref": r["ref"], "title": r["title"], "jenis": r["jenis"], "relevant": SCORED[r["label"].strip()]}
                for r in csv.DictReader(f) if r["label"].strip() in SCORED]


def judge_text(row):
    return f"{row['title']} (Jenis Pengadaan: {row['jenis']})" if row["jenis"] else row["title"]


def is_local(spec):
    return spec.startswith(LOCAL_PREFIX)


def local_name(spec):
    return spec[len(LOCAL_PREFIX):]


def build_asker(spec, key, endpoint):
    if is_local(spec):
        return lambda text, profile: ai_relevance.ask_ollama(text, profile, local_name(spec), endpoint,
                                                              LOCAL_TIMEOUT_S)
    ask = ai_relevance.ask_function(spec)
    return lambda text, profile: ask(text, profile, key, spec)


def run_model(spec, rows, key, profile, gate, endpoint=ai_relevance.DEFAULT_ENDPOINT):
    ask = build_asker(spec, key, endpoint)
    if is_local(spec):
        ask(WARMUP_TITLE, profile)
    out = []
    for row in rows:
        result = ask(judge_text(row), profile)
        out.append({**result, "row": row, "gate": gate[row["ref"]], "model": spec})
    return out


def local_memory_bytes(spec, endpoint=ai_relevance.DEFAULT_ENDPOINT):
    return ai_relevance.ollama_memory_bytes(local_name(spec), endpoint) if is_local(spec) else None


def release(spec, endpoint=ai_relevance.DEFAULT_ENDPOINT):
    if is_local(spec):
        ai_relevance.ollama_unload(local_name(spec), endpoint)


def write_results(path, results):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(RESULT_COLUMNS)
        for r in results:
            w.writerow([r["row"]["ref"], r["row"]["title"], int(r["row"]["relevant"]), r["model"],
                        r.get("served_model") or "", int(r["relevant"]), "" if r["probability"] is None else r["probability"], r["why"],
                        int(r["malformed"]), r["error"], f"{r['latency_s']:.3f}",
                        "" if r.get("tokens_per_second") is None else f"{r['tokens_per_second']:.2f}",
                        r["input_tokens"] if r["input_tokens"] is not None else "",
                        r["output_tokens"] if r["output_tokens"] is not None else "",
                        "" if r["cost"] is None else r["cost"]])


def _num(value, spec):
    return "n/a" if value is None else format(value, spec)


def _metric_line(name, m):
    return (f"  {name:<8} recall {_num(m['recall'], '.2f')}  precision {_num(m['precision'], '.2f')}"
            f"  (caught {m['tp']}, missed {m['fn']}, let through {m['fp']}, held back {m['tn']})")


def report(model, results, memory_bytes=None):
    alone = scoring.metrics([(r["row"]["relevant"], r["relevant"]) for r in results])
    hybrid = scoring.metrics([(r["row"]["relevant"], r["gate"] or r["relevant"]) for r in results])
    s = scoring.call_summary(results)
    lines = [model, _metric_line("alone", alone), _metric_line("hybrid", hybrid),
             f"  calls {s['calls']}, errors {s['errors']}, malformed {s['malformed']}, "
             f"latency mean {_num(s['latency_mean'], '.2f')}s p95 {_num(s['latency_p95'], '.2f')}s, "
             f"tokens {s['input_tokens']} in / {s['output_tokens']} out, "
             f"cost ${_num(s['cost'], '.5f')} (${_num(s['cost_per_thousand'], '.4f')} per 1,000)"]
    served = sorted({r["served_model"] for r in results if r.get("served_model")})
    lines.append("  answered by " + (", ".join(served) if served else "n/a"))
    if is_local(model):
        lines.append(f"  local    tokens/s mean {_num(s['tokens_per_second'], '.1f')}, memory "
                     + ("n/a" if memory_bytes is None else f"{memory_bytes / BYTES_PER_GB:.2f} GB"))
    if any(r["probability"] is not None for r in results):
        items = [{"relevant": r["row"]["relevant"], "probability": r["probability"], "gate": r["gate"]}
                 for r in results]
        lines.append("  promote at   alone recall/precision    hybrid recall/precision")
        for row in scoring.sweep(items, THRESHOLDS):
            a, h = row["alone"], row["hybrid"]
            lines.append(f"     {row['threshold']:.1f}        {_num(a['recall'], '.2f')} / {_num(a['precision'], '.2f')}"
                         f"                 {_num(h['recall'], '.2f')} / {_num(h['precision'], '.2f')}")
        cal = scoring.calibration(items)
        lines.append(f"  calibration  Brier {cal['brier']:.3f} over {cal['count']} listings (0 is perfect)")
        for band in cal["bands"]:
            noun = "listing" if band["count"] == 1 else "listings"
            lines.append(f"     {band['low']:.1f} to {band['high']:.1f}   {band['count']} {noun}, said "
                         f"{band['mean_probability']:.2f} on average, {band['relevant_share']:.2f} were relevant")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Score the keyword gate and each model on the labelled listings.")
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--models", default=",".join(DEFAULT_MODELS),
                    help=f"comma separated OpenRouter model ids, or {LOCAL_PREFIX}<tag> for a local Ollama model")
    ap.add_argument("--endpoint", default=ai_relevance.DEFAULT_ENDPOINT, help="the Ollama server")
    args = ap.parse_args()
    specs = [m.strip() for m in args.models.split(",") if m.strip()]
    key = (os.environ.get(ai_relevance.KEY_VARIABLE) or "").strip()
    if not key and not all(is_local(m) for m in specs):
        sys.exit(f"set {ai_relevance.KEY_VARIABLE} in this shell first")
    rows = load_labels(args.labels)
    if not rows:
        sys.exit(f"no row in {args.labels} has a label of 0 or 1")
    terms = db.DEFAULT_INCLUDE_TERMS
    gate = {r["ref"]: tender_filter.keyword_gate(r["title"], terms)[0] for r in rows}
    baseline = scoring.metrics([(r["relevant"], gate[r["ref"]]) for r in rows])
    positives = sum(1 for r in rows if r["relevant"])
    print(f"{len(rows)} labelled listings, {positives} relevant\n")
    print("keyword gate alone\n" + _metric_line("alone", baseline) + "\n")
    os.makedirs(args.out, exist_ok=True)
    profile = ai_relevance.build_profile(terms)
    for spec in specs:
        results = run_model(spec, rows, key, profile, gate, args.endpoint)
        memory = local_memory_bytes(spec, args.endpoint)
        release(spec, args.endpoint)
        name = spec.replace("/", "_").replace(":", "_").replace("~", "")
        write_results(os.path.join(args.out, name + ".csv"), results)
        print(report(spec, results, memory) + "\n")


if __name__ == "__main__":
    main()
