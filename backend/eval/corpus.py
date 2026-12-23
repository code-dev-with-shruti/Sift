"""Turns eval/corpus into a folder of real files for Sift to index.

PDF, Word and PowerPoint files are stored as text (for example notes.pdf.txt) so that changes
can be reviewed in Git. They are written out in their real format here, so the evaluation goes
through Sift's own extractors. In .pptx.txt files, --- starts a new slide.
"""

import shutil
from pathlib import Path

CORPUS_DIR = Path(__file__).parent / "corpus"


def _write_pdf(text: str, target: Path) -> None:
    import fitz

    with fitz.open() as document:
        page = document.new_page()
        if page.insert_textbox(fitz.Rect(50, 50, 545, 790), text, fontsize=11) < 0:
            raise ValueError(f"{target.name} does not fit on one PDF page")
        document.save(str(target))


def _write_docx(text: str, target: Path) -> None:
    import docx

    document = docx.Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    document.save(str(target))


def _write_pptx(text: str, target: Path) -> None:
    from pptx import Presentation

    presentation = Presentation()
    title_and_content = presentation.slide_layouts[1]
    for slide_text in text.split("\n---\n"):
        title, _, body = slide_text.strip().partition("\n")
        slide = presentation.slides.add_slide(title_and_content)
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
    presentation.save(str(target))


_WRITERS = {".pdf": _write_pdf, ".docx": _write_docx, ".pptx": _write_pptx}


def build_corpus(target_dir: Path) -> list[str]:
    """Write every file under target_dir and return their paths relative to it."""
    paths = []
    for source in sorted(CORPUS_DIR.rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(CORPUS_DIR)
        writer = _WRITERS.get(Path(relative.stem).suffix) if relative.suffix == ".txt" else None
        if writer:
            relative = relative.with_suffix("")  # notes.pdf.txt becomes notes.pdf
        target = target_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if writer:
            writer(source.read_text(encoding="utf-8"), target)
        else:
            shutil.copyfile(source, target)
        paths.append(relative.as_posix())
    return paths
