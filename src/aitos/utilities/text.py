"""Text cleanup ported from the previous extractor and report parser."""

import re

_HTML_ENTITY = re.compile(r"&[a-zA-Z]+;")
_HTML_TAG = re.compile(r"<[^>]*>")
_WIDE_SPACE = re.compile(r"[ \u00a0]+")
_CAMEL_BOUNDARY = re.compile(r"([a-z])([A-Z])")
_BULLET_BEFORE = re.compile(r"(\w)([•·▪▫■□○●])")
_BULLET_AFTER = re.compile(r"([•·▪▫■□○●])(\w)")
_SECTION_HEADER = re.compile(r"^[A-Z][^a-z]*$")
_EXCESS_BREAKS = re.compile(r"\n{3,}")

_CODE_FENCE = re.compile(r"```[\w]*\s*[\s\S]*?```")
_TILDE_LINE = re.compile(r"^~~~.*$", re.MULTILINE)
_TILDE_BLOCK = re.compile(r"~~~[\s\S]*?~~~")
_LOOSE_TAG = re.compile(r"</?[^>]+(>|$)")
_TRIPLE_BREAK = re.compile(r"\n\s*\n\s*\n")
_EDGE_SPACE = re.compile(r"^\s+|\s+$")
_EMPTY_BULLET = re.compile(r"^\s*[-*+]\s*$", re.MULTILINE)


def clean_extracted_text(text: str | None) -> str:
    """Normalize text returned by Apache Tika."""

    if not text:
        return ""
    cleaned = _HTML_ENTITY.sub(" ", text)
    cleaned = _HTML_TAG.sub(" ", cleaned)
    cleaned = cleaned.replace("\t", " ")
    cleaned = _WIDE_SPACE.sub(" ", cleaned)
    cleaned = _CAMEL_BOUNDARY.sub(r"\1 \2", cleaned)
    cleaned = _BULLET_BEFORE.sub(r"\1\n• ", cleaned)
    cleaned = _BULLET_AFTER.sub(r"• \2", cleaned)

    processed: list[str] = []
    for raw_line in re.split(r"\r?\n", cleaned):
        line = raw_line.strip()
        if not line:
            if processed and processed[-1] != "":
                processed.append("")
            continue
        if len(line) < 50 and (line == line.upper() or _SECTION_HEADER.fullmatch(line)):
            if processed:
                processed.append("")
            processed.append(line)
            processed.append("")
            continue
        processed.append(line)
    rendered = "\n".join(processed)
    return _EXCESS_BREAKS.sub("\n\n", rendered).strip()


def clean_report_text(text: str | None) -> str:
    """Remove markdown fences and stray markup from a model narrative."""

    if not text or not isinstance(text, str):
        return ""
    cleaned = _CODE_FENCE.sub("", text)
    cleaned = cleaned.replace("```", "")
    cleaned = re.sub(r"`{1,2}", "", cleaned)
    cleaned = _TILDE_LINE.sub("", cleaned)
    cleaned = _TILDE_BLOCK.sub("", cleaned)
    cleaned = _LOOSE_TAG.sub("", cleaned)
    cleaned = _TRIPLE_BREAK.sub("\n\n", cleaned)
    cleaned = _EDGE_SPACE.sub("", cleaned)
    cleaned = _EMPTY_BULLET.sub("", cleaned)
    return cleaned.strip()
