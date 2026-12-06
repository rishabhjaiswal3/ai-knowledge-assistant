"""Generate PDFs for checking the upload limits (Feature 3).

Run from backend/:  uv run python ../test-data/make_test_files.py
Creates test-data/limits/ (git-ignored).
"""
from pathlib import Path

import pymupdf

OUT = Path(__file__).parent / "limits"
OUT.mkdir(exist_ok=True)


def make_pdf(path: Path, pages: int) -> None:
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Test page {i + 1} of {pages}")
    doc.save(path)
    doc.close()


make_pdf(OUT / "valid_3_pages.pdf", 3)
make_pdf(OUT / "too_many_pages_21.pdf", 21)
(OUT / "too_large_11mb.pdf").write_bytes(b"%PDF-1.4\n" + b"\0" * (11 * 1024 * 1024))
(OUT / "fake_text_file.pdf").write_text("I am a text file pretending to be a PDF.\n")

for f in sorted(OUT.iterdir()):
    print(f"{f.name:28} {f.stat().st_size:>10,} bytes")
