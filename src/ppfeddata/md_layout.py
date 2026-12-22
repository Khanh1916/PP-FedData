"""Layout of the Markdown reports and documents: short paragraphs, one statement per bullet, table values on one line.

Only the layout changes: the text without white space, bullets and line breaks is the same before and after, and applying a function twice changes nothing.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

LIMIT = 420          # characters a reader sees: a longer paragraph, item or table cell is split (about four lines on GitHub)
PART = 330           # sentences are put together up to this length
SHORT = 70           # a shorter sentence stays with the one before it


# --------------------------------------------------------------------------------------------------
# Tables
# --------------------------------------------------------------------------------------------------
def turned(rows: list[dict[str, Any]], first: str | None = None) -> list[dict[str, Any]]:
    """Rows and columns exchanged, for a table with few rows and many columns; `first` renames the first column. Unchanged if two rows have the same first cell (one would be lost)."""
    if not rows:
        return rows
    head, *rest = rows[0]
    names = [str(r[head]) for r in rows]
    return [{first or head: k, **{n: r[k] for n, r in zip(names, rows)}} for k in rest] if len({first or head, *names}) == len(rows) + 1 else rows


_NUM = r"[-+−]?\d[\d,.]*(?:e[-+]?\d+)?"
_WHOLE = [(re.compile(rf"({_NUM}) ± (?={_NUM})"), "\\1\u00a0±\u00a0"), (re.compile(rf"(\[{_NUM},) (?={_NUM}\])"), "\\1\u00a0"), (re.compile(r" †"), "\u00a0†"),
          (re.compile(rf"(\beps|<=|>=|≤|≥) (?={_NUM})"), "\\1\u00a0"), (re.compile(r"\bno effect\b"), "no\u00a0effect"),
          (re.compile(rf"({_NUM}) (?=(?:%|MB|GB|KB|s|h|min|rounds)(?!\w))"), "\\1\u00a0")]
_HEAD = [(re.compile(r"\bmacro-F1\b"), "macro-\u2060F1"), (re.compile(r" / "), " /\u00a0")]
_RULE = re.compile(r"\|[-:| ]+\|")


def keep_values_whole(md: str) -> str:
    """The same Markdown with table cells that do not break inside a value: mean ± std, an interval, a number and its unit stay on one line (non-breaking spaces);
    a cell may still break between them. Names of configurations are left as they are, because a reader copies them into `--only`; code and links too."""
    lines, fence = md.split("\n"), False
    for i, x in enumerate(lines):
        fence ^= x.lstrip().startswith("```")
        if fence or not x.startswith("|"):
            continue
        parts = re.split(r"(`[^`]*`|\]\([^)]*\))", x)
        for pat, rep in _HEAD if i + 1 < len(lines) and _RULE.fullmatch(lines[i + 1]) else _WHOLE:
            parts[::2] = [pat.sub(rep, p) for p in parts[::2]]
        lines[i] = "".join(parts)
    return "\n".join(lines)


# --------------------------------------------------------------------------------------------------
# Long paragraphs, items and cells
# --------------------------------------------------------------------------------------------------
_ABBR = re.compile(r"(?:\b(?:e\.g|i\.e|vs|cf|al|approx|resp|no|nos|Fig|Eq|Sec|incl|St|Dr)|(?<![\w.])[A-Za-z])\.$")
_LABEL = re.compile(r"\*\*[^*]+[.?:!]\*\*(?= )|\*\*[^*]+\*\*:(?= )")
_ITEM = re.compile(r"( *)([-*+]|\d+\.) (\[[ x]\] )?")


def visible(s: str) -> int:
    """Characters a reader sees (no markup, no addresses of links)."""
    return len(re.sub(r"\]\([^)]*\)|[*`]|&nbsp;|<br>", "", s))


def _cuts(s: str) -> tuple[list[int], list[int], list[int]]:
    """Positions of the spaces after a sentence, after a semicolon and after a colon; never inside brackets, code or emphasis."""
    ends, semis, colons, stack, code, bold, ital = [], [], [], 0, False, False, False
    i = 0
    while i < len(s):
        c = s[i]
        if c == "`":
            code = not code
        elif not code:
            if c in "([{":
                stack += 1
            elif c in ")]}":
                stack = max(0, stack - 1)
            elif s.startswith("**", i):
                bold = not bold
                i += 1
            elif c == "*" and (ital or (i + 1 < len(s) and s[i + 1] != " ")):
                ital = not ital
            elif c == " " and not (stack or bold or ital):
                before, after = s[:i].rstrip("*\"”’)"), s[i + 1:i + 2]
                if before.endswith((".", "!", "?")) and not _ABBR.search(before) and (after.isupper() or after.isdigit() or after in tuple("`*([\"“εδσωαρ")):
                    ends.append(i)
                elif before.endswith(";"):
                    semis.append(i)
                elif before.endswith(":"):
                    colons.append(i)
        i += 1
    return ends, semis, colons


def _at(s: str, cuts: list[int]) -> list[str]:
    return [s[a:b].strip() for a, b in zip([0, *cuts], [*cuts, len(s)])]


def _join(parts: list[str], upto: int) -> list[str]:
    """Neighbours put together while they stay within `upto` characters; a very short one joins the one before it."""
    out: list[str] = []
    for p in parts:
        if out and visible(out[-1]) + visible(p) < (max(upto, LIMIT - 1) if visible(p) < SHORT else upto):
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def _letters(s: str) -> list[int]:
    """Positions of the parts "(a) ... (b) ..." or "(1) ... (2) ..." (at least two, in order, each after a stop)."""
    for name in (lambda k: chr(97 + k), lambda k: str(k + 1), str):                        # (a), (b); (1), (2); (0), (1)
        out: list[int] = []
        for m in re.finditer(r"(?:^|(?<=[.;:*]) )\(([a-z]|\d)\) ", s):
            if m[1] == name(len(out)) and s[:m.start()].count("`") % 2 == 0:
                out.append(m.start())
        if len(out) >= 2:
            return out
    return []


def _enumeration(s: str) -> tuple[str, list[str]] | None:
    """("Limits:", ["a;", "b;", "c."]) for a sentence that lists at least three things after a colon."""
    _, semis, colons = _cuts(s)
    c = next((c for c in colons if sum(x > c for x in semis) >= 2), None)
    return None if c is None else (s[:c], _at(s[c + 1:], [x - c - 1 for x in semis if x > c]))


def _below(p: str, pad: str) -> list[str]:
    """One statement as a bullet, with its own parts below it if it is long."""
    out = split_text(p, pad + "- ")
    semis = _cuts(p)[1]
    return [f"{pad}- {q}" for q in _join(_at(p, semis), PART)] if len(out) == 1 and semis and visible(p) > LIMIT else out


def split_text(s: str, item: str | None = None) -> list[str]:
    """Lines of one paragraph (item=None) or of one list item (its marker, e.g. "- "), split if it is long: a label or the lead first, its statements as bullets
    below; prose without a label becomes shorter paragraphs."""
    first = item or ""
    if visible(s) <= LIMIT:
        return [first + s]
    pad = " " * (len(first) - len(first.lstrip()) + len(re.match(r"([-*+]|\d+\.) ", first.lstrip())[0])) if item else ""
    gap = [] if item else [""]
    marks = _letters(s)
    if marks and (marks[0] or not item):
        lead = s[:marks[0]].strip()
        return [*(split_text(lead, item) + gap if lead else []), *(x for p in _at(s[marks[0]:], [m - marks[0] for m in marks[1:]]) for x in _below(p, pad))]
    m = _LABEL.match(s)
    label, body = (m[0], s[m.end():].strip()) if m else ("", s)
    sent = _at(body, _cuts(body)[0])
    if len(sent) == 1:
        e = _enumeration(body)
        if e:
            return [first + f"{label} {e[0]}".strip(), *gap, *(x for p in e[1] for x in _below(p, pad))]
        below = _below(body, pad) if label else []
        return [first + label, *gap, *below] if len(below) > 1 else [first + s]
    if label or item:
        lead = [first + label] if label else split_text(sent.pop(0), item)
        return [*lead, *gap, *(x for p in _join(sent, SHORT) for x in _below(p, pad))]
    out: list[str] = []
    for p in _join(sent, PART):
        out += [*([""] if out else []), *split_text(p)]
    return out


def split_cell(s: str) -> str:
    """A long table cell with an empty line between its lettered parts and groups of sentences."""
    if visible(s) <= LIMIT or "<br>" in s:
        return s
    parts = [p for u in _at(s, [m for m in _letters(s) if m]) for p in _join(_at(u, _cuts(u)[0]), PART)]
    return "<br><br>".join(q for p in parts for q in (_join(_at(p, _cuts(p)[1]), PART) if visible(p) > LIMIT else [p]))


def split_long(md: str, cells: bool = False) -> str:
    """The Markdown with every long paragraph and list item split; `cells`: long table cells too (with <br>, which GitHub shows and Streamlit does not)."""
    out: list[str] = []
    cur: list[str] = []
    fence = False

    def flush() -> None:
        if not cur:
            return
        q = "> " if cur[0].startswith("> ") else ""
        body = [x[len(q):] if q else x for x in cur]
        m = _ITEM.match(body[0])
        s = " ".join(x.strip() for x in ([body[0][m.end():]] if m else [body[0]]) + body[1:])
        new = split_text(s, m[0] if m else None) if visible(s) > LIMIT else None
        out.extend(cur if new is None or len(new) == 1 else [(q + x).rstrip() for x in new])
        cur.clear()

    for x in md.split("\n"):
        s = x.strip()
        if s.startswith("```"):
            flush()
            fence = not fence
            out.append(x)
        elif fence:
            out.append(x)
        elif s.startswith("|"):
            flush()
            if cells and not _RULE.fullmatch(s):
                c = re.split(r"(?<!\\)\|", x)
                x = "|".join([c[0], *(f" {split_cell(v.strip())} " if visible(v) > LIMIT else v for v in c[1:-1]), c[-1]])
            out.append(x)
        elif not s or s.startswith(("#", "<", "!", ">>")) or s == ">" or re.fullmatch(r"-{3,}", s):
            flush()
            out.append(x)
        elif _ITEM.match(x) or (cur and x.startswith("> ") != cur[0].startswith("> ")) or (x.startswith("> ") and _ITEM.match(x[2:])):
            flush()
            cur.append(x)
        elif not cur and x.startswith("  "):                                               # a further paragraph of a list item
            out.append(x)
        else:
            cur.append(x)
    flush()
    return "\n".join(out)


def layout(md: str) -> str:
    """The layout of every generated report."""
    return keep_values_whole(split_long(md))


def save_report(path: str | Path, md: str) -> Path:
    """Write a generated report with this layout."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(layout(md), encoding="utf-8")
    return p


def same_text(a: str, b: str) -> bool:
    """Do two versions differ in their layout only?"""
    bare = lambda t: re.sub(r"(?m)^[> ]*(?:- )?|<br>|&nbsp;|[\s\u2060]", "", t.replace("\r\n", "\n"))      # noqa: E731
    return bare(a) == bare(b)
