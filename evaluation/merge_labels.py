import os
import sys
import csv
import argparse
import itertools

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import scoring

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BASE = os.path.join(REPO_ROOT, "evaluation", "labels.csv")
ALLOWED = {"0", "1", "?"}
BINARY = {"0", "1"}
COLUMNS = ("ref", "title", "jenis", "label", "note")


def read_copy(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not {"ref", "label"} <= set(reader.fieldnames or ()):
            sys.exit(f"{path}: needs a ref and a label column")
        votes, bad = {}, []
        for line, r in enumerate(reader, start=2):
            value = (r["label"] or "").strip()
            if value and value not in ALLOWED:
                bad.append(f"line {line} says {value!r}")
            votes[r["ref"].strip()] = value
    if bad:
        sys.exit(f"{path}: a label must be 0, 1 or ?, but " + "; ".join(bad[:10]))
    return votes


def read_base(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _majority(answers):
    counts = {v: answers.count(v) for v in set(answers)}
    top = max(counts.values())
    winners = [v for v, c in counts.items() if c == top]
    return f"most say {winners[0]}, {top} of {len(answers)}" if len(winners) == 1 else "tied"


def merge(base, copies):
    names = list(copies)
    merged, unanimous, disagreements, incomplete = [], {"0": 0, "1": 0, "?": 0}, [], []
    for row in base:
        votes = {n: copies[n].get(row["ref"], "") for n in names}
        answers = [v for v in votes.values() if v]
        shown = " ".join(f"{n}={votes[n] or 'blank'}" for n in names)
        out = dict(row)
        if len(answers) < len(names):
            out["label"] = ""
            out["note"] = f"incomplete: {shown}"
            incomplete.append((row, votes))
        elif len(set(answers)) == 1:
            out["label"] = answers[0]
            unanimous[answers[0]] += 1
        else:
            out["label"] = ""
            out["note"] = f"labellers disagree: {shown} ({_majority(answers)})"
            disagreements.append((row, votes, _majority(answers)))
        merged.append(out)
    return merged, {"unanimous": unanimous, "disagreements": disagreements, "incomplete": incomplete}


def agreement(base, copies):
    refs = [r["ref"] for r in base]
    pairs = {}
    for a, b in itertools.combinations(copies, 2):
        both = [(copies[a].get(ref, ""), copies[b].get(ref, "")) for ref in refs]
        both = [p for p in both if p[0] in BINARY and p[1] in BINARY]
        agreed = sum(1 for x, y in both if x == y)
        pairs[(a, b)] = {"kappa": scoring.cohen_kappa(both), "agreed": agreed, "rows": len(both)}
    full = [[copies[n].get(ref, "") for n in copies] for ref in refs]
    full = [r for r in full if all(v in BINARY for v in r)]
    return pairs, scoring.fleiss_kappa(full), len(full)


def _num(value):
    return "n/a" if value is None else format(value, ".2f")


def report(base, copies, summary, pairs, fleiss, fleiss_rows):
    u = summary["unanimous"]
    lines = [f"{len(copies)} labellers ({', '.join(copies)}) over {len(base)} listings",
             f"  unanimous: relevant {u['1']}, not relevant {u['0']}, unsure {u['?']}",
             f"  disagreements: {len(summary['disagreements'])}, left unlabelled for the people involved to settle",
             f"  incomplete: {len(summary['incomplete'])}, at least one labeller left the row blank",
             "agreement, on rows both labellers scored 0 or 1"]
    for (a, b), p in pairs.items():
        share = f"{p['agreed'] / p['rows']:.1%}" if p["rows"] else "n/a"
        lines.append(f"  {a} and {b}: kappa {_num(p['kappa'])}, agreed on {p['agreed']} of {p['rows']} ({share})")
    lines.append(f"  Fleiss kappa {_num(fleiss)} over {fleiss_rows} listings every labeller scored 0 or 1")
    if summary["disagreements"]:
        lines.append("disagreements")
        for row, votes, lean in summary["disagreements"]:
            shown = " ".join(f"{n}={v or 'blank'}" for n, v in votes.items())
            lines.append(f"  {row['title'][:70]}  {shown}  ({lean})")
    return "\n".join(lines)


def write_rows(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description="Merge each labeller's copy of labels.csv and report how well they agree.")
    ap.add_argument("copies", nargs="+", help="one CSV per labeller, named after them, for example vansh.csv")
    ap.add_argument("--base", default=DEFAULT_BASE, help="the labels.csv the copies were made from")
    ap.add_argument("--out", help="write the merged labels here")
    args = ap.parse_args()
    names = [os.path.splitext(os.path.basename(p))[0].lower() for p in args.copies]
    if len(set(names)) != len(names):
        sys.exit("two copies share a name, so rename them after the labeller")
    base = read_base(args.base)
    copies = {n: read_copy(p) for n, p in zip(names, args.copies)}
    merged, summary = merge(base, copies)
    pairs, fleiss, fleiss_rows = agreement(base, copies)
    print(report(base, copies, summary, pairs, fleiss, fleiss_rows))
    if args.out:
        write_rows(args.out, merged)
        print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
