"""Minimal, safe Markdown subset renderer for docs/research.md.

Supports headings, paragraphs, bold/italic, inline code, links, bullet
and numbered lists, blockquotes, horizontal rules, and pipe tables.
Everything is HTML-escaped first, so the research page can never inject
markup. External links open in a new tab (site-wide rule). This exists
instead of a Markdown dependency, which would need its own approval.
"""

from __future__ import annotations

import html
import re

from .research_visuals import render_visual

_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)")
_CODE_RE = re.compile(r"`([^`]+)`")
_HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")
_TABLE_SEP_RE = re.compile(r"^\|[\s:|-]+\|$")
_VISUAL_RE = re.compile(r"^<!--\s*visual:([a-z0-9-]+)\s*-->$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def _inline(text: str) -> str:
    escaped = html.escape(text, quote=False)

    def link(match: re.Match) -> str:
        label, url = match.group(1), match.group(2)
        if url.startswith(("http://", "https://")):
            return (
                f'<a href="{html.escape(url, quote=True)}" '
                f'target="_blank" rel="noopener noreferrer">{label}</a>'
            )
        return f'<a href="{html.escape(url, quote=True)}">{label}</a>'

    escaped = _LINK_RE.sub(link, escaped)
    escaped = _BOLD_RE.sub(r"<strong>\1</strong>", escaped)
    escaped = _ITALIC_RE.sub(r"<em>\1</em>", escaped)
    escaped = _CODE_RE.sub(r"<code>\1</code>", escaped)
    return escaped


def _table(rows: list[str]) -> str:
    def cells(row: str) -> list[str]:
        return [cell.strip() for cell in row.strip().strip("|").split("|")]

    head = "".join(f"<th>{_inline(cell)}</th>" for cell in cells(rows[0]))
    body = ""
    for row in rows[2:]:
        rendered = ""
        for cell in cells(row):
            cls = ' class="nowrap"' if _DATE_RE.match(cell) else ""
            mark = ""
            if re.match(r"Yes($|[, (/])", cell):
                mark = '<span class="mark mark-yes" aria-hidden="true">\u2713</span> '
            elif re.match(r"No($|[, (/])", cell):
                mark = '<span class="mark mark-no" aria-hidden="true">\u2715</span> '
            elif re.match(r"Partial($|[, (/])", cell):
                mark = '<span class="mark mark-partial" aria-hidden="true">\u25d0</span> '
            rendered += f"<td{cls}>{mark}{_inline(cell)}</td>"
        body += f"<tr>{rendered}</tr>"
    return (
        '<div class="table-wrap"><table>'
        f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody>"
        "</table></div>"
    )


def render_markdown(text: str) -> str:
    lines = text.splitlines()
    out: list[str] = []
    paragraph: list[str] = []
    list_items: list[str] = []
    list_tag = "ul"

    def flush_paragraph() -> None:
        if paragraph:
            out.append(f"<p>{_inline(' '.join(paragraph))}</p>")
            paragraph.clear()

    def flush_list() -> None:
        if list_items:
            items = "".join(f"<li>{_inline(item)}</li>" for item in list_items)
            out.append(f"<{list_tag}>{items}</{list_tag}>")
            list_items.clear()

    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        stripped = line.strip()
        if stripped.startswith("|") and index + 1 < len(lines):
            if _TABLE_SEP_RE.match(lines[index + 1].strip()):
                flush_paragraph()
                flush_list()
                rows = [line, lines[index + 1]]
                index += 2
                while index < len(lines) and lines[index].strip().startswith("|"):
                    rows.append(lines[index])
                    index += 1
                out.append(_table(rows))
                continue
        visual = _VISUAL_RE.match(stripped)
        if visual:
            flush_paragraph()
            flush_list()
            out.append(render_visual(visual.group(1)))
            index += 1
            continue
        heading = _HEADING_RE.match(stripped)
        if heading:
            flush_paragraph()
            flush_list()
            level = len(heading.group(1))
            title = heading.group(2)
            out.append(f'<h{level} id="{_slug(title)}">{_inline(title)}</h{level}>')
        elif stripped in ("---", "***"):
            flush_paragraph()
            flush_list()
            out.append("<hr>")
        elif stripped.startswith("> "):
            flush_paragraph()
            flush_list()
            out.append(f"<blockquote><p>{_inline(stripped[2:])}</p></blockquote>")
        elif stripped.startswith(("- ", "* ")):
            flush_paragraph()
            if list_items and list_tag != "ul":
                flush_list()
            list_tag = "ul"
            list_items.append(stripped[2:])
        elif re.match(r"^\d+\.\s+", stripped):
            flush_paragraph()
            if list_items and list_tag != "ol":
                flush_list()
            list_tag = "ol"
            list_items.append(re.sub(r"^\d+\.\s+", "", stripped))
        elif not stripped:
            flush_paragraph()
            flush_list()
        else:
            # Continuation of a wrapped list item or paragraph.
            if list_items and line.startswith(("  ", "\t")):
                list_items[-1] += " " + stripped
            else:
                flush_list()
                paragraph.append(stripped)
        index += 1
    flush_paragraph()
    flush_list()
    return "\n".join(out)
