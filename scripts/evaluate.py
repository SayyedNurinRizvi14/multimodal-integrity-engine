#!/usr/bin/env python
"""Score the engine against the ground truth in dataset_manifest.json.

    python scripts/evaluate.py                       # evaluate ./reports
    python scripts/evaluate.py --sweep               # also sweep thresholds

Writes evaluation/results.json and evaluation/results.md.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from typing import Dict, List, Set, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

MIN_SHARE = 10.0   # % of a document that must match another to call the pair "copied"


def load_reports(report_dir: str) -> Dict[str, dict]:
    out = {}
    for f in os.listdir(report_dir):
        if f.endswith(".json"):
            with open(os.path.join(report_dir, f), encoding="utf-8") as fh:
                r = json.load(fh)
            out[r["document_id"]] = r
    return out


def prf(tp: int, fp: int, fn: int) -> Tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 3), round(r, 3), round(f, 3)


def pair_metrics(reports: Dict[str, dict], manifest: dict) -> dict:
    evaluated = sorted(d for d, r in reports.items() if r["status"] == "ok")
    truth: Set[frozenset] = {frozenset((p["query"], p["source"])) for p in manifest["positive_pairs"]}
    predicted: Set[frozenset] = set()
    for d in evaluated:
        for other, share in reports[d].get("similarity_by_document", {}).items():
            if share >= MIN_SHARE:
                predicted.add(frozenset((d, other)))
    all_pairs = {frozenset(p) for p in itertools.combinations(evaluated, 2)}
    tp = len(truth & predicted)
    fp = len(predicted - truth)
    fn = len((truth & all_pairs) - predicted)
    tn = len(all_pairs - truth - predicted)
    p, r, f = prf(tp, fp, fn)
    return {"pairs_considered": len(all_pairs), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": p, "recall": r, "f1": f,
            "false_positive_pairs": sorted(sorted(x) for x in predicted - truth),
            "missed_pairs": sorted(sorted(x) for x in (truth & all_pairs) - predicted)}


def external_metrics(reports, manifest, medium=15.0) -> dict:
    truth = {e["query"] for e in manifest["external_positives"]}
    evaluated = [d for d, r in reports.items() if r["status"] == "ok"]
    pred = {d for d in evaluated if reports[d]["scores"]["external_similarity_percentage"] >= medium}
    tp, fp, fn = len(truth & pred), len(pred - truth), len(truth - pred)
    p, r, f = prf(tp, fp, fn)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": len(evaluated) - tp - fp - fn,
            "precision": p, "recall": r, "f1": f, "false_positives": sorted(pred - truth)}


def ai_metrics(reports, manifest, threshold=50.0) -> dict:
    truth = set(manifest["ai_generated"])
    rows = []
    tp = fp = fn = tn = 0
    for d, r in sorted(reports.items()):
        prob = r["scores"]["ai_generated_probability"]
        if prob is None:
            continue
        pred = prob >= threshold
        actual = d in truth
        tp += pred and actual
        fp += pred and not actual
        fn += (not pred) and actual
        tn += (not pred) and (not actual)
        rows.append((d, prob, actual))
    p, r, f = prf(tp, fp, fn)
    return {"threshold": threshold, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": p, "recall": r, "f1": f,
            "scores": [{"document": d, "ai_probability": prob, "is_ai": a} for d, prob, a in rows]}


def scenario_checks(reports, manifest) -> List[dict]:
    files = manifest["files"]
    checks = []

    def find(name):
        return reports.get(name)

    # 1. Cross-modal duplication
    v = find("v13_ev_swapping_pitch.mp4")
    ok, detail = False, "v13 report missing or video not transcribed"
    if v and v["status"] == "ok":
        mm = [m for m in v["multimodal_matches"] if m["matched_file"] == "p03_ev_charging_market_note.pdf"]
        if mm:
            loc = mm[0]["location"]
            ok = "query_timestamp" in loc and "matched_page" in loc
            detail = (f"matched p03 (cosine {mm[0]['similarity_score']}) at video "
                      f"{loc.get('query_timestamp')} -> PDF page {loc.get('matched_page')}")
        else:
            detail = "no multimodal match to p03 found"
    checks.append({"scenario": "1. Cross-modal duplication", "passed": ok, "detail": detail})

    # 2. Paraphrase
    d = find("d08_tulsi_mart_rewards_rewritten.docx")
    ok, detail = False, "no match to d07"
    if d:
        pm = [m for m in d["peer_matches"] if m["matched_file"] == "d07_tulsi_mart_loyalty.docx"]
        if pm:
            best = max(pm, key=lambda m: m["similarity_score"])
            ok = best["similarity_score"] >= 0.80 and best["lexical_overlap"] < 0.25
            detail = (f"cosine {best['similarity_score']} vs word-trigram Jaccard "
                      f"{best['lexical_overlap']} ({best['match_type']}); "
                      f"{d['similarity_by_document'].get('d07_tulsi_mart_loyalty.docx', 0)}% of d08 matched")
    checks.append({"scenario": "2. Paraphrased content", "passed": ok, "detail": detail})

    # 3. Corrupted / empty
    deg = manifest["degraded"]
    statuses = {x: (reports[x]["status"] if x in reports else "missing") for x in deg}
    ok = all(s not in ("ok", "missing") for s in statuses.values())
    others_ok = all(reports[x]["status"] == "ok" for x in files if x not in deg and x in reports)
    checks.append({"scenario": "3. Corrupted / empty submissions", "passed": ok and others_ok,
                   "detail": ", ".join(f"{k}: {v}" for k, v in statuses.items())
                   + ("; all other files processed" if others_ok else "; other files failed")})

    # 4. Template boilerplate
    template_only = [x for x in manifest["template_docs"]
                     if x not in {"p01_bharatbasket_answer_aarav.pdf", "p02_bharatbasket_answer_kabir.pdf"}]
    rows = []
    ok = True
    for x in template_only:
        r = reports.get(x)
        if not r:
            ok = False
            continue
        peer = r["scores"]["peer_similarity_percentage"]
        bp = r["boilerplate_excluded_percentage"]
        rows.append(f"{x.split('_')[0]}: peer {peer}%, template excluded {bp}%")
        ok &= peer < 15 and bp > 0
    checks.append({"scenario": "4. Benign common formatting", "passed": ok, "detail": "; ".join(rows)})

    # 5. Batch
    expected = set(files)
    missing = expected - set(reports)
    checks.append({"scenario": "5. Multi-document batch", "passed": not missing,
                   "detail": f"{len(reports)}/{len(expected)} files have JSON+MD reports"
                   + (f"; missing {sorted(missing)}" if missing else "")})
    return checks


def to_markdown(res: dict) -> str:
    pm, em, am = res["pairs"], res["external"], res["ai"]
    lines = [
        "## Results on the synthetic dataset",
        "",
        f"Engine: " + ", ".join(f"{k}={v}" for k, v in res["engine"].items()),
        "",
        "### Scenario checks",
        "",
        "| Scenario | Result | Evidence |",
        "|---|---|---|",
    ]
    for c in res["scenarios"]:
        lines.append(f"| {c['scenario']} | {'✅ pass' if c['passed'] else '❌ fail'} | {c['detail']} |")
    lines += [
        "",
        f"### Peer copying (document pairs, a pair is flagged when ≥{MIN_SHARE:.0f}% of one "
        f"document matches the other)",
        "",
        "| | Predicted copy | Predicted clean |",
        "|---|---|---|",
        f"| **Actually copied** | TP = {pm['tp']} | FN = {pm['fn']} |",
        f"| **Actually independent** | FP = {pm['fp']} | TN = {pm['tn']} |",
        "",
        f"Precision **{pm['precision']}**, recall **{pm['recall']}**, F1 **{pm['f1']}** over "
        f"{pm['pairs_considered']} document pairs.",
    ]
    if pm["false_positive_pairs"]:
        lines.append("False-positive pairs: " + "; ".join(" + ".join(p) for p in pm["false_positive_pairs"]))
    if pm["missed_pairs"]:
        lines.append("Missed pairs: " + "; ".join(" + ".join(p) for p in pm["missed_pairs"]))
    lines += [
        "",
        "### External (reference corpus) matching",
        "",
        f"TP {em['tp']} · FP {em['fp']} · FN {em['fn']} · TN {em['tn']} → precision "
        f"**{em['precision']}**, recall **{em['recall']}**",
        "",
        f"### AI-generated text (threshold {am['threshold']:.0f}%)",
        "",
        "| | Predicted AI | Predicted human |",
        "|---|---|---|",
        f"| **AI-generated** | TP = {am['tp']} | FN = {am['fn']} |",
        f"| **Human-style** | FP = {am['fp']} | TN = {am['tn']} |",
        "",
        "| Document | AI probability | Ground truth |",
        "|---|---|---|",
    ]
    for s in am["scores"]:
        lines.append(f"| {s['document']} | {s['ai_probability']:.1f}% | {'AI' if s['is_ai'] else 'human-style'} |")
    if res.get("sweep"):
        lines += ["", "### Threshold sweep (chunk cosine threshold)", "",
                  "| Threshold | Precision | Recall | F1 | Paraphrase caught | Cross-modal caught |",
                  "|---|---|---|---|---|---|"]
        for row in res["sweep"]:
            lines.append(f"| {row['threshold']:.2f} | {row['precision']} | {row['recall']} | "
                         f"{row['f1']} | {'yes' if row['paraphrase'] else 'no'} | "
                         f"{'yes' if row['cross_modal'] else 'no'} |")
    return "\n".join(lines) + "\n"


def sweep(input_dir: str, ref_dir: str, manifest: dict, offline: bool) -> List[dict]:
    from integrity.config import Config
    from integrity.pipeline import IntegrityEngine
    from integrity.report import to_json

    cfg = Config()
    engine = IntegrityEngine(cfg, offline=offline)
    docs = engine.ingest(input_dir)
    refs = engine.load_references(ref_dir)
    rows = []
    for thr in (0.70, 0.75, 0.80, 0.85, 0.90):
        cfg.match_threshold = thr
        run = engine.analyze(docs, refs)
        reports = {r.doc.doc_id: to_json(r, run.engine) for r in run.results}
        pm = pair_metrics(reports, manifest)
        sc = {c["scenario"][0]: c["passed"] for c in scenario_checks(reports, manifest)}
        rows.append({"threshold": thr, "precision": pm["precision"], "recall": pm["recall"],
                     "f1": pm["f1"], "paraphrase": sc["2"], "cross_modal": sc["1"]})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report_dir", default=os.path.join(ROOT, "reports"))
    ap.add_argument("--input_dir", default=os.path.join(ROOT, "sample_submissions"))
    ap.add_argument("--reference_dir", default=os.path.join(ROOT, "reference_corpus"))
    ap.add_argument("--out_dir", default=os.path.join(ROOT, "evaluation"))
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()

    with open(os.path.join(args.input_dir, "dataset_manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    reports = load_reports(args.report_dir)
    engine = next(iter(reports.values()))["engine"] if reports else {}
    res = {
        "engine": engine,
        "pairs": pair_metrics(reports, manifest),
        "external": external_metrics(reports, manifest),
        "ai": ai_metrics(reports, manifest),
        "scenarios": scenario_checks(reports, manifest),
    }
    if args.sweep:
        res["sweep"] = sweep(args.input_dir, args.reference_dir, manifest, args.offline)
    os.makedirs(args.out_dir, exist_ok=True)
    with open(os.path.join(args.out_dir, "results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    md = to_markdown(res)
    with open(os.path.join(args.out_dir, "results.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    try:
        print(md)
    except UnicodeEncodeError:  # Windows consoles without UTF-8
        print(md.encode("ascii", "replace").decode("ascii"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
