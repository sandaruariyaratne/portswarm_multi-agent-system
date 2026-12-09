"""Render PortSwarm_Viva_Study_Notes.md into a crisp, printable PDF (PortSwarm_Viva_Study_Notes.pdf)."""

from __future__ import annotations

import html
import re
import subprocess
import tempfile
from pathlib import Path

CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SRC_MD = Path("PortSwarm_Viva_Study_Notes.md")
OUT_PDF = Path("PortSwarm_Viva_Study_Notes.pdf")


def _inline_fmt(text: str) -> str:
    # Protect inline code spans first so asterisks inside backticks aren't parsed as bold/italic
    code_spans: list[str] = []

    def _save_code(m: re.Match[str]) -> str:
        code_spans.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{len(code_spans) - 1}\x00"

    protected = re.sub(r"`([^`]+)`", _save_code, text)
    escaped = html.escape(protected)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)
    for idx, span in enumerate(code_spans):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", span)
    return escaped


def md_to_html(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    in_ul = False
    in_ol = False
    in_table = False
    table_rows: list[list[str]] = []

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def flush_table() -> None:
        nonlocal in_table, table_rows
        if not in_table:
            return
        out.append("<table>")
        for idx, row in enumerate(table_rows):
            if idx == 1 and all(set(c.strip()) <= {"-", ":"} for c in row):
                continue
            tag = "th" if idx == 0 else "td"
            out.append("<tr>" + "".join(f"<{tag}>{_inline_fmt(c.strip())}</{tag}>" for c in row) + "</tr>")
        out.append("</table>")
        in_table = False
        table_rows = []

    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            close_lists()
            flush_table()
            continue
        if line.strip() == "---":
            close_lists()
            flush_table()
            out.append("<hr/>")
            continue
        if line.startswith("|") and "|" in line[1:]:
            close_lists()
            in_table = True
            cells = [c for c in line.strip().strip("|").split("|")]
            table_rows.append(cells)
            continue
        flush_table()

        if line.startswith("# "):
            close_lists()
            out.append(f'<div class="hero"><h1>{_inline_fmt(line[2:])}</h1>')
            continue
        if line.startswith("**Student:**"):
            out.append(f'<p class="hero-sub">{_inline_fmt(line)}</p></div>')
            continue
        if line.startswith("## "):
            close_lists()
            out.append(f"<h2>{_inline_fmt(line[3:])}</h2>")
            continue
        if line.startswith("#### "):
            close_lists()
            out.append(f"<h4>{_inline_fmt(line[5:])}</h4>")
            continue
        if line.startswith("### "):
            close_lists()
            out.append(f"<h3>{_inline_fmt(line[4:])}</h3>")
            continue
        m_num = re.match(r"^(\d+)\.\s+(.*)$", line)
        if m_num:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            num_val = int(m_num.group(1))
            if not in_ol:
                out.append(f'<ol start="{num_val}">')
                in_ol = True
            out.append(f"<li>{_inline_fmt(m_num.group(2))}</li>")
            continue
        if line.startswith("- ") or line.startswith("  - "):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            item = line.lstrip()[2:]
            out.append(f"<li>{_inline_fmt(item)}</li>")
            continue

        close_lists()
        out.append(f"<p>{_inline_fmt(line)}</p>")

    close_lists()
    flush_table()

    body = "\n".join(out)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>PortSwarm — Viva Study Notes</title>
<style>
  @page {{ size: A4; margin: 12mm 13mm 13mm 13mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
    color: #0f172a;
    font-size: 9.2pt;
    line-height: 1.38;
    margin: 0;
  }}
  .hero {{
    background: #0f172a;
    color: #ffffff;
    padding: 13px 18px;
    border-radius: 8px;
    border-left: 5px solid #0284c7;
    margin-bottom: 10px;
  }}
  .hero h1 {{ margin: 0 0 4px 0; font-size: 16pt; }}
  .hero-sub {{ margin: 0; font-size: 9pt; color: #cbd5e1; }}
  h2 {{
    font-size: 12pt;
    color: #0f172a;
    border-bottom: 2px solid #0284c7;
    padding-bottom: 3px;
    margin: 12px 0 6px 0;
    page-break-after: avoid;
  }}
  h3 {{
    font-size: 10.2pt;
    color: #0284c7;
    margin: 8px 0 4px 0;
    page-break-after: avoid;
  }}
  h4 {{
    font-size: 9.5pt;
    color: #0d9488;
    margin: 7px 0 3px 0;
    page-break-after: avoid;
  }}
  p {{ margin: 4px 0; color: #1e293b; }}
  ul, ol {{ margin: 3px 0 6px 0; padding-left: 18px; }}
  li {{ margin-bottom: 3px; color: #1e293b; }}
  hr {{ border: none; border-top: 1px solid #cbd5e1; margin: 8px 0; }}
  code {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 8.3pt;
    background: #f1f5f9;
    padding: 1px 4px;
    border-radius: 3px;
    color: #0f172a;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 6px 0 8px 0;
    font-size: 8.6pt;
    page-break-inside: avoid;
  }}
  th {{
    background: #f1f5f9;
    color: #0f172a;
    text-align: left;
    padding: 5px 7px;
    border-bottom: 2px solid #0284c7;
    font-weight: 700;
  }}
  td {{
    padding: 4px 7px;
    border-bottom: 1px solid #e2e8f0;
    vertical-align: top;
    color: #1e293b;
  }}
</style>
</head>
<body>
{body}
</body>
</html>"""


def build_study_pdf() -> Path:
    md_text = SRC_MD.read_text(encoding="utf-8")
    html_text = md_to_html(md_text)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        html_path = Path(tmp) / "study.html"
        html_path.write_text(html_text, encoding="utf-8")
        subprocess.run(
            [
                CHROME_PATH,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--no-pdf-header-footer",
                f"--print-to-pdf={OUT_PDF.resolve()}",
                html_path.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return OUT_PDF


if __name__ == "__main__":
    out = build_study_pdf()
    print(f"Saved {out} ({out.stat().st_size // 1024} KB)")
