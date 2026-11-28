"""Builds the HTML page that the PDF of the report is printed from.

Step 1, offline:

    uv run python scripts/build_report.py

It reads `docs/report.md` and writes `docs/report.html` (git-ignored) next to it, so the
relative image paths of the report still resolve.

Step 2, by hand: a Chromium browser prints the page to `docs/report.pdf`. The page loads
Mermaid from a CDN to draw the pipeline diagram, so this step needs a network. From WSL,
with Chrome installed on Windows:

    "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe" --headless=new \
        --disable-gpu --no-pdf-header-footer --disable-pdf-tagging \
        --virtual-time-budget=20000 \
        --print-to-pdf="$(wslpath -aw docs/report.pdf)" "$(wslpath -aw docs/report.html)"

`--disable-pdf-tagging` leaves out the accessibility tags, which keeps the file under the
500 kB limit of the pre-commit size check.
"""

import html
import re
from pathlib import Path

from markdown_it import MarkdownIt

DOCS = Path(__file__).resolve().parent.parent / "docs"
SOURCE = DOCS / "report.md"
OUTPUT = DOCS / "report.html"

MERMAID_URL = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs"

CSS = """
@page { size: A4; margin: 18mm 17mm; }
body { font-family: Georgia, 'Times New Roman', serif; font-size: 10pt; line-height: 1.35;
       color: #111; }
h1 { font-size: 19pt; }
h2 { font-size: 14pt; margin-top: 1.4em; }
h3 { font-size: 11.5pt; }
h1, h2, h3 { font-family: Arial, Helvetica, sans-serif; break-after: avoid; }
h2.appendix { break-before: page; }
table { border-collapse: collapse; width: 100%; font-size: 9pt; margin: 0.8em 0; }
th, td { border: 1px solid #bbb; padding: 3px 6px; text-align: left; vertical-align: top; }
th { background: #f0f0f0; }
tr { break-inside: avoid; }
code { font-size: 9pt; }
img { max-width: 88%; display: block; margin: 0 auto; }
pre.mermaid { text-align: center; }
pre.mermaid svg { max-height: 92mm; }
blockquote { margin-left: 1em; color: #333; }
"""

_MERMAID_BLOCK = re.compile(r'<pre><code class="language-mermaid">(.*?)</code></pre>', re.S)
_TITLE = re.compile(r"<h1>(.*?)</h1>", re.S)
_FIRST_APPENDIX = re.compile(r"<h2>(?=Appendix )")


def render_html(markdown_text: str) -> str:
    """Returns a full HTML page for the Markdown text of the report.

    A `mermaid` code block becomes an element that Mermaid draws in the browser, and the
    first appendix heading starts a new page. The page title is the first heading.
    """
    body = MarkdownIt("commonmark").enable("table").render(markdown_text)
    body = _MERMAID_BLOCK.sub(lambda match: f'<pre class="mermaid">{match.group(1)}</pre>', body)
    body = _FIRST_APPENDIX.sub('<h2 class="appendix">', body, count=1)
    heading = _TITLE.search(body)
    title = re.sub(r"<[^>]+>", "", heading.group(1)) if heading else html.escape(SOURCE.stem)
    return (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{title}</title>\n<style>{CSS}</style>\n</head>\n<body>\n{body}"
        '<script type="module">\n'
        f"import mermaid from '{MERMAID_URL}';\n"
        "mermaid.initialize({ startOnLoad: true });\n"
        "</script>\n</body>\n</html>\n"
    )


def main() -> None:
    OUTPUT.write_text(render_html(SOURCE.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"wrote {OUTPUT}")


if __name__ == "__main__":
    main()
