"""Read/write translation/*.tsv: one term per line, `term<TAB>text`, with \\ \\n \\r \\t escaped in text."""
from pathlib import Path

_ESC = {"\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t"}
_UNESC = {"\\": "\\", "n": "\n", "r": "\r", "t": "\t"}


def esc(s):
    return "".join(_ESC.get(c, c) for c in s)


def unesc(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] in _UNESC:
            out.append(_UNESC[s[i + 1]])
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def read_tsv(path):
    """-> dict term -> text, in file order."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").split("\n"):
        if not line:
            continue
        term, text = line.split("\t", 1)
        out[term] = unesc(text)
    return out


def write_tsv(path, terms):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for term, text in terms.items():
            f.write(f"{term}\t{esc(text)}\n")
