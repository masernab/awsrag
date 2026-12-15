"""Clean the AWS markdown files before chunking.

Usage:
    uv run python -m my_aws_rag.cleaning               # aws_docs -> aws_docs_clean
    uv run python -m my_aws_rag.cleaning IN_DIR OUT_DIR
"""

import re
import sys
import unicodedata
from pathlib import Path

from tqdm import tqdm

# --- Patterns -----------------------------------------------------------------

# <a name="amazon-athena"></a>
ANCHOR_RE = re.compile(r'<a\s+name="[^"]*"\s*>\s*</a>\s*\n?', re.IGNORECASE)

# "**Topics**" block followed by the list of internal links: + [Text](#anchor)
TOPICS_RE = re.compile(
    r"^\*\*Topics\*\*[ \t]*\n(?:[ \t]*\n)*(?:[ \t]*[+*-][ \t]+\[[^\]]*\]\(#[^)]*\)[ \t]*\n?)+",
    re.MULTILINE,
)

# Return to [AWS services](amazon-web-services-cloud-platform.md).
RETURN_TO_RE = re.compile(r"^[ \t]*Return to \[[^\]]*\]\([^)]*\)\.?[ \t]*\n?", re.MULTILINE)

# ![alt](url) -> also covers images inside headings and tables
IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")

# [text](url) -> text
LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\([^)]*\)")  # empty [](url) -> removed

# <br />, <sup>th</sup>, etc.
BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")

QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})


# --- Functions ----------------------------------------------------------------

def clean_markdown(text: str, keep_links: bool = False) -> str:
    """Clean a markdown document while preserving its heading structure."""
    # 1. Unicode: ligatures (ﬁ -> fi, ﬂ -> fl, ﬃ -> ffi) and non-breaking spaces
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(QUOTES)

    # 2. Structural noise (before stripping links, since Topics is detected by "(#...)")
    text = ANCHOR_RE.sub("", text)
    text = TOPICS_RE.sub("", text)
    text = RETURN_TO_RE.sub("", text)

    # 3. Images (including those in headings: "# ![icon](...)Analytics" -> "# Analytics")
    text = IMAGE_RE.sub("", text)

    # 4. Links -> text only
    if not keep_links:
        text = LINK_RE.sub(r"\1", text)

    # 5. Leftover HTML: <br /> inside tables -> space; drop any other tag
    text = BR_RE.sub(" ", text)
    text = HTML_TAG_RE.sub("", text)

    # 6. Whitespace: clean headings, no trailing spaces, at most one blank line
    text = re.sub(r"^(#{1,6})[ \t]+", r"\1 ", text, flags=re.MULTILINE)
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip() + "\n"


def clean_directory(input_dir: Path, output_dir: Path, keep_links: bool = False) -> list[Path]:
    """Clean every .md file in input_dir and write it to output_dir with the same layout."""
    files = sorted(input_dir.rglob("*.md"))
    written = []
    for src in tqdm(files, desc="Cleaning markdown"):
        dst = output_dir / src.relative_to(input_dir)
        dst.parent.mkdir(parents=True, exist_ok=True)
        cleaned = clean_markdown(src.read_text(encoding="utf-8"), keep_links=keep_links)
        dst.write_text(cleaned, encoding="utf-8")
        written.append(dst)
    return written


if __name__ == "__main__":
    in_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("aws_docs")
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("aws_docs_clean")
    out = clean_directory(in_dir, out_dir)
    print(f"{len(out)} cleaned files written to {out_dir}/")
