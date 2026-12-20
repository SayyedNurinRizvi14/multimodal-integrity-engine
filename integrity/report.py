"""JSON + Markdown reports, plus a batch summary matrix."""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone
from typing import List

from .pipeline import DocResult, Passage, RunResult


def _passage_json(p: Passage) -> dict:
    d = {
        "matched_file": p.matched_file,
        "similarity_score": p.similarity_score,
        "sentence_similarity": p.sentence_similarity,
        "lexical_overlap": p.lexical_overlap,
        "match_type": p.match_type,
        "query_passage": p.query_passage,
        "matched_passage": p.matched_passage,
        "location": {**p.query_location, **p.matched_location},
    }
    if p.matched_title:
        d["source_title"] = p.matched_title
    if p.matched_url:
        d["source_url"] = p.matched_url
    return d


def to_json(res: DocResult, engine: dict) -> dict:
    ai = res.ai.to_dict() if res.ai else {"probability": None, "method": "not evaluated"}
    return {
        "document_id": res.doc.doc_id,
        "modality": res.doc.modality,
        "status": res.doc.status,
        "total_integrity_risk": res.risk,
        "scores": {
            "peer_similarity_percentage": res.peer_similarity,
            "external_similarity_percentage": res.external_similarity,
            "ai_generated_probability": ai["probability"],
        },
        "peer_matches": [_passage_json(p) for p in res.peer_passages],
        "multimodal_matches": [_passage_json(p) for p in res.multimodal_passages],
        "external_matches": [_passage_json(p) for p in res.external_passages],
        "similarity_by_document": res.per_doc_share,
        "boilerplate_excluded_percentage": round(res.boilerplate_share * 100, 1),
        "ai_detection": ai,
        "word_count": res.doc.n_words,
        "warnings": res.doc.warnings,
        "explanations": res.explanation,
        "engine": engine,
    }


def _loc_str(loc: dict, prefix: str) -> str:
    out = []
    for key, label in (("page", "p."), ("paragraph", "para."), ("timestamp", "")):
        v = loc.get(f"{prefix}_{key}")
        if v is not None:
            out.append(f"{label} {v}".strip())
    return ", ".join(out) or "-"


def _md_passages(title: str, passages: List[Passage]) -> List[str]:
    if not passages:
        return []
    lines = [f"## {title}", ""]
    for i, p in enumerate(passages, 1):
        src = p.matched_title + f" ({p.matched_file})" if p.matched_title else p.matched_file
        lines += [
            f"### {i}. {src} - {p.match_type}, similarity {p.similarity_score:.2f}",
            "",
            f"| | Location | Text |",
            f"|---|---|---|",
            f"| **This submission** | {_loc_str(p.query_location, 'query')} | {_md_cell(p.query_passage)} |",
            f"| **Matched source** | {_loc_str(p.matched_location, 'matched')} | {_md_cell(p.matched_passage)} |",
            "",
            f"Sentence similarity {p.sentence_similarity:.2f} · word-trigram overlap "
            f"{p.lexical_overlap:.2f}" + (f" · source: {p.matched_url}" if p.matched_url else ""),
            "",
        ]
    return lines


def _md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def to_markdown(res: DocResult, engine: dict) -> str:
    ai = res.ai.probability if res.ai and res.ai.probability is not None else None
    badge = {"HIGH": "🔴 HIGH", "MEDIUM": "🟠 MEDIUM", "LOW": "🟢 LOW"}.get(res.risk, "⚪ " + res.risk)
    lines = [
        f"# Integrity report: {res.doc.doc_id}",
        "",
        f"**Overall risk: {badge}**",
        "",
        res.explanation,
        "",
        "| Signal | Score |",
        "|---|---|",
        f"| Internal peer similarity | {res.peer_similarity:.1f}% |",
        f"| External source similarity | {res.external_similarity:.1f}% |",
        f"| AI-generated likelihood | {('%.1f%%' % ai) if ai is not None else 'n/a'} |",
        f"| Shared template text excluded | {res.boilerplate_share * 100:.1f}% |",
        "",
        f"Format: {res.doc.modality.upper()} · status: {res.doc.status} · {res.doc.n_words} words",
        "",
    ]
    if res.doc.warnings:
        lines += ["**Warnings**", ""] + [f"- {w}" for w in res.doc.warnings] + [""]
    if res.per_doc_share:
        lines += ["**Overlap by submission**", ""]
        for k, v in sorted(res.per_doc_share.items(), key=lambda kv: -kv[1]):
            lines.append(f"- {k}: {v:.1f}% of this document")
        lines.append("")
    lines += _md_passages("Cross-format matches (video ↔ document)", res.multimodal_passages)
    lines += _md_passages("Matches with other submissions", res.peer_passages)
    lines += _md_passages("Matches with external sources", res.external_passages)
    if res.ai and res.ai.features:
        lines += ["## AI-generation signals", "", f"Method: {res.ai.method}", ""]
        lines += [f"- {k}: {v:.3f}" for k, v in res.ai.features.items()] + [""]
    lines += ["---", f"Engine: " + ", ".join(f"{k}={v}" for k, v in engine.items())]
    return "\n".join(lines) + "\n"


def write_reports(run: RunResult, output_dir: str) -> List[str]:
    os.makedirs(output_dir, exist_ok=True)
    written = []
    for res in run.results:
        stem = os.path.splitext(res.doc.doc_id)[0]
        jpath = os.path.join(output_dir, f"{stem}.json")
        with open(jpath, "w", encoding="utf-8") as fh:
            json.dump(to_json(res, run.engine), fh, indent=2, ensure_ascii=False)
        mpath = os.path.join(output_dir, f"{stem}.md")
        with open(mpath, "w", encoding="utf-8") as fh:
            fh.write(to_markdown(res, run.engine))
        written += [jpath, mpath]
    written += write_summary(run, output_dir)
    return written


def write_summary(run: RunResult, output_dir: str) -> List[str]:
    results = run.results
    names = [r.doc.doc_id for r in results]
    # Matrix cell (row, col) = % of the ROW document's original text that
    # matches the COLUMN document. It is not symmetric on purpose: a short
    # file copied entirely from a long one is 100% in one direction only.
    csv_path = os.path.join(output_dir, "summary_matrix.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["document"] + names)
        for r in results:
            w.writerow([r.doc.doc_id] + [r.per_doc_share.get(n, 0.0) if n != r.doc.doc_id else ""
                                         for n in names])

    scores_path = os.path.join(output_dir, "summary_scores.csv")
    with open(scores_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["document", "format", "status", "risk", "peer_similarity_pct",
                    "external_similarity_pct", "ai_generated_pct", "boilerplate_pct"])
        for r in results:
            ai = r.ai.probability if r.ai and r.ai.probability is not None else ""
            w.writerow([r.doc.doc_id, r.doc.modality, r.doc.status, r.risk, r.peer_similarity,
                        r.external_similarity, ai, round(r.boilerplate_share * 100, 1)])

    short = [os.path.splitext(n)[0].split("_")[0] for n in names]
    lines = [
        "# Batch integrity summary",
        "",
        f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} · "
        f"{len(results)} files · {run.elapsed_s:.1f}s",
        "",
        "Engine: " + ", ".join(f"{k}={v}" for k, v in run.engine.items()),
        "",
        "## Scores",
        "",
        "| File | Format | Risk | Peer % | External % | AI % | Template excluded % | Status |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        ai = f"{r.ai.probability:.0f}" if r.ai and r.ai.probability is not None else "n/a"
        lines.append(f"| [{r.doc.doc_id}]({os.path.splitext(r.doc.doc_id)[0]}.md) | "
                     f"{r.doc.modality} | {r.risk} | {r.peer_similarity:.0f} | "
                     f"{r.external_similarity:.0f} | {ai} | {r.boilerplate_share * 100:.0f} | "
                     f"{r.doc.status} |")
    lines += [
        "",
        "## Peer similarity matrix",
        "",
        "Cell = % of the row file's original text that matches the column file "
        "(template text excluded).",
        "",
        "| | " + " | ".join(short) + " |",
        "|---|" + "---|" * len(short),
    ]
    for r, s in zip(results, short):
        cells = []
        for n in names:
            if n == r.doc.doc_id:
                cells.append("·")
            else:
                v = r.per_doc_share.get(n, 0.0)
                cells.append(f"**{v:.0f}**" if v >= 15 else (f"{v:.0f}" if v else ""))
        lines.append(f"| {s} | " + " | ".join(cells) + " |")
    if run.boilerplate:
        lines += ["", "## Shared template sentences (excluded from scoring)", ""]
        for fp, n in sorted(run.boilerplate.items(), key=lambda kv: -kv[1])[:15]:
            lines.append(f"- ({n} files) {fp[:140]}{'…' if len(fp) > 140 else ''}")
    md_path = os.path.join(output_dir, "SUMMARY.md")
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return [csv_path, scores_path, md_path]
