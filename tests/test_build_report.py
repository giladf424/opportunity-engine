"""The HTML step of the report build. The PDF step needs a browser and is not tested."""

from build_report import render_html

REPORT = """# The title

Some text with `code`.

| Measure | Result |
| --- | --- |
| Recall | 10 of 11 |

```mermaid
flowchart LR
    a[Search] --> b[Extract]
```

![A chart](figures/funnel.png)

## Appendix A: Cards

## Appendix B: Config
"""


def test_render_html_builds_a_page_from_the_report_markdown() -> None:
    page = render_html(REPORT)

    assert page.startswith("<!doctype html>")
    assert "<title>The title</title>" in page
    assert "<td>10 of 11</td>" in page
    assert '<img src="figures/funnel.png" alt="A chart"' in page


def test_render_html_turns_a_mermaid_block_into_a_diagram_element() -> None:
    page = render_html(REPORT)

    assert '<pre class="mermaid">flowchart LR' in page
    assert "language-mermaid" not in page
    assert "mermaid.initialize" in page


def test_render_html_starts_a_new_page_only_at_the_first_appendix() -> None:
    page = render_html(REPORT)

    assert '<h2 class="appendix">Appendix A: Cards</h2>' in page
    assert "<h2>Appendix B: Config</h2>" in page
