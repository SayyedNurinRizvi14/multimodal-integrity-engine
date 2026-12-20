#!/usr/bin/env python
"""Build the synthetic evaluation dataset in ./sample_submissions.

    python scripts/build_sample_data.py            # PDFs, DOCX and MP4s
    python scripts/build_sample_data.py --no_video # documents only

PDFs are made with ReportLab (with a running header and footer so the
header/footer stripping is exercised), DOCX with python-docx, and MP4s by
synthesising speech with the operating system's text-to-speech voice
(pyttsx3: SAPI5 on Windows, NSSpeech on macOS, eSpeak on Linux) and muxing
it with a title slide using the ffmpeg binary bundled in imageio-ffmpeg.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import sample_texts as T  # noqa: E402

OUT = os.path.join(ROOT, "sample_submissions")


# ----------------------------------------------------------------- writers
def write_pdf(path: str, pages, header: str) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

    styles = getSampleStyleSheet()

    def decorate(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawString(2 * cm, A4[1] - 1.2 * cm, header)
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
        canvas.restoreState()

    story = []
    for i, paragraphs in enumerate(pages):
        if i:
            story.append(PageBreak())
        for j, para in enumerate(paragraphs):
            style = styles["Heading2"] if (i == 0 and j == 0) else styles["BodyText"]
            story.append(Paragraph(para, style))
            story.append(Spacer(1, 6))
    SimpleDocTemplate(path, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm
                      ).build(story, onFirstPage=decorate, onLaterPages=decorate)


def write_docx(path: str, paragraphs, title_first: bool = True) -> None:
    import docx

    d = docx.Document()
    for i, p in enumerate(paragraphs):
        if i == 0 and title_first:
            d.add_heading(p, level=1)
        else:
            d.add_paragraph(p)
    d.save(path)


def _ffmpeg() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _slide(path: str, title: str) -> None:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1280, 720), (24, 48, 96))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 54)
    except OSError:
        font = ImageFont.load_default()
    draw.text((80, 320), title, fill=(255, 255, 255), font=font)
    img.save(path)


def write_speech_mp4(path: str, sentences, title: str) -> None:
    import pyttsx3

    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "speech.wav")
        png = os.path.join(tmp, "slide.png")
        engine = pyttsx3.init()
        engine.setProperty("rate", 165)
        engine.save_to_file(" ".join(sentences), wav)
        engine.runAndWait()
        _slide(png, title)
        subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-loop", "1", "-i", png,
                        "-i", wav, "-shortest", "-c:v", "libx264", "-tune", "stillimage",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", path], check=True)


def write_silent_mp4(path: str, title: str, seconds: int = 12) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "slide.png")
        _slide(png, title)
        # Video stream only: the file has no audio track at all.
        subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-loop", "1", "-i", png,
                        "-t", str(seconds), "-c:v", "libx264", "-tune", "stillimage",
                        "-pix_fmt", "yuv420p", "-an", path], check=True)


# ---------------------------------------------------------------- dataset
def build(no_video: bool) -> None:
    os.makedirs(OUT, exist_ok=True)
    header = "Campus Case Challenge 2026 - Confidential submission"
    P = T.CASE_PROMPT

    write_pdf(os.path.join(OUT, "p01_bharatbasket_answer_aarav.pdf"),
              [P + T.P01_PAGE1, T.P01_PAGE2], header)
    write_pdf(os.path.join(OUT, "p02_bharatbasket_answer_kabir.pdf"),
              [P + T.P02_OWN, T.P01_PAGE2[:3]], header)
    write_pdf(os.path.join(OUT, "p03_ev_charging_market_note.pdf"), [T.P03], "Market note")
    write_pdf(os.path.join(OUT, "p04_solar_microgrids_term_paper.pdf"), [T.P04], "Term paper")
    write_pdf(os.path.join(OUT, "p05_bharatbasket_answer_meher.pdf"), [P + T.P05], header)
    open(os.path.join(OUT, "p06_corrupted_empty.pdf"), "wb").close()  # zero-byte upload

    write_docx(os.path.join(OUT, "d07_tulsi_mart_loyalty.docx"), T.D07)
    write_docx(os.path.join(OUT, "d08_tulsi_mart_rewards_rewritten.docx"), T.D08)
    write_docx(os.path.join(OUT, "d09_bharatbasket_answer_ishita.docx"), P + T.D09, title_first=False)
    write_docx(os.path.join(OUT, "d10_bharatbasket_answer_rohan.docx"), P + T.D10, title_first=False)
    write_docx(os.path.join(OUT, "d11_bharatbasket_answer_llm.docx"), P + T.D11, title_first=False)
    write_docx(os.path.join(OUT, "d12_canteen_food_waste_study.docx"), T.D12)

    if not no_video:
        write_speech_mp4(os.path.join(OUT, "v13_ev_swapping_pitch.mp4"), T.V13, "EV Swapping Pitch")
        write_speech_mp4(os.path.join(OUT, "v14_edtech_planner_pitch.mp4"), T.V14, "Team Nova")
        write_silent_mp4(os.path.join(OUT, "v15_silent_pitch.mp4"), "Pitch (no audio)")

    with open(os.path.join(OUT, "dataset_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(MANIFEST, fh, indent=2)
    print(f"Dataset written to {OUT}")


TEMPLATE_DOCS = [
    "p01_bharatbasket_answer_aarav.pdf", "p02_bharatbasket_answer_kabir.pdf",
    "p05_bharatbasket_answer_meher.pdf", "d09_bharatbasket_answer_ishita.docx",
    "d10_bharatbasket_answer_rohan.docx", "d11_bharatbasket_answer_llm.docx",
]

MANIFEST = {
    "description": "Synthetic evaluation set (fictional companies and figures). Each file's "
                   "relationship to the others is listed below and is the ground truth used "
                   "by scripts/evaluate.py.",
    "files": {
        "p01_bharatbasket_answer_aarav.pdf": {"type": "pdf", "origin": "original",
            "notes": "Case prompt + original answer over 2 pages; page 2 is copied by p02."},
        "p02_bharatbasket_answer_kabir.pdf": {"type": "pdf", "origin": "copied",
            "notes": "Case prompt + short own intro + three paragraphs copied verbatim from p01 page 2."},
        "p03_ev_charging_market_note.pdf": {"type": "pdf", "origin": "original",
            "notes": "Source of the two sentences read aloud in v13."},
        "p04_solar_microgrids_term_paper.pdf": {"type": "pdf", "origin": "external_copy",
            "notes": "Four of six sentences copied from reference_corpus/solar_microgrids.md."},
        "p05_bharatbasket_answer_meher.pdf": {"type": "pdf", "origin": "original",
            "notes": "Case prompt + original answer (pricing angle)."},
        "p06_corrupted_empty.pdf": {"type": "pdf", "origin": "degraded",
            "notes": "Zero-byte file; must be skipped with a warning."},
        "d07_tulsi_mart_loyalty.docx": {"type": "docx", "origin": "original",
            "notes": "Source of the paraphrase in d08."},
        "d08_tulsi_mart_rewards_rewritten.docx": {"type": "docx", "origin": "paraphrase",
            "notes": "Every sentence of d07 reworded with synonyms and new structure."},
        "d09_bharatbasket_answer_ishita.docx": {"type": "docx", "origin": "original",
            "notes": "Case prompt + original answer (rider angle)."},
        "d10_bharatbasket_answer_rohan.docx": {"type": "docx", "origin": "original",
            "notes": "Case prompt + original answer (wastage angle)."},
        "d11_bharatbasket_answer_llm.docx": {"type": "docx", "origin": "ai_generated",
            "notes": "Case prompt + answer generated by a large language model in default style."},
        "d12_canteen_food_waste_study.docx": {"type": "docx", "origin": "original",
            "notes": "Fully independent original work (false-positive control)."},
        "v13_ev_swapping_pitch.mp4": {"type": "mp4", "origin": "cross_modal_copy",
            "notes": "~25 s speech; reads two sentences of p03 word for word."},
        "v14_edtech_planner_pitch.mp4": {"type": "mp4", "origin": "original",
            "notes": "~20 s original speech (false-positive control)."},
        "v15_silent_pitch.mp4": {"type": "mp4", "origin": "degraded",
            "notes": "Video stream only, no audio track; must be flagged, not crash."},
    },
    "positive_pairs": [
        {"query": "p02_bharatbasket_answer_kabir.pdf", "source": "p01_bharatbasket_answer_aarav.pdf",
         "kind": "exact_copy", "scenario": "cross-document exact copy"},
        {"query": "v13_ev_swapping_pitch.mp4", "source": "p03_ev_charging_market_note.pdf",
         "kind": "cross_modal", "scenario": "1 - cross-modal duplication"},
        {"query": "d08_tulsi_mart_rewards_rewritten.docx", "source": "d07_tulsi_mart_loyalty.docx",
         "kind": "paraphrase", "scenario": "2 - paraphrased content"},
    ],
    "external_positives": [
        {"query": "p04_solar_microgrids_term_paper.pdf", "source": "solar_microgrids.md"},
    ],
    "ai_generated": ["d11_bharatbasket_answer_llm.docx"],
    "degraded": ["p06_corrupted_empty.pdf", "v15_silent_pitch.mp4"],
    "template_docs": TEMPLATE_DOCS,
    "template_text": " ".join(T.CASE_PROMPT),
}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no_video", action="store_true")
    build(ap.parse_args().no_video)
