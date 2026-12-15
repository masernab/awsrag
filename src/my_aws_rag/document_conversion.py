import pymupdf4llm
from tqdm import tqdm
from pathlib import Path

pymupdf4llm.use_layout(False)

ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = ROOT / "aws_docs"
OUTPUT_DIR = ROOT / "markdown"


def output_path(pdf: Path) -> Path:
    return OUTPUT_DIR / pdf.relative_to(INPUT_DIR).with_suffix(".md")


def is_converted(pdf: Path) -> bool:
    # Converted if the .md exists and is newer than the PDF
    out = output_path(pdf)
    return out.exists() and out.stat().st_mtime >= pdf.stat().st_mtime


def convert_document(pdf: Path) -> None:
    out = output_path(pdf)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(pymupdf4llm.to_markdown(str(pdf)), encoding="utf-8")


def convert_all_documents() -> None:
    pdfs = sorted(INPUT_DIR.rglob("*.pdf"))
    pending = [pdf for pdf in pdfs if not is_converted(pdf)]
    print(
        f"{len(pdfs)} documentos, {len(pdfs) - len(pending)} ya convertidos, {len(pending)} por convertir"
    )

    for pdf in tqdm(pending):
        convert_document(pdf)


def main() -> None:
    convert_all_documents()


if __name__ == "__main__":
    main()
