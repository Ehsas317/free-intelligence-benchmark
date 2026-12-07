"""Repair text that arrived from the wire with the wrong charset.

Claude's completion endpoint serves `text/event-stream` with no charset in
the Content-Type. Chrome DevTools then decodes the body as windows-1252,
so a UTF-8 euro sign arrives as three characters ("â‚¬") instead of one
("€"). The model's bytes are intact; only the label was wrong.

`repair_sse_text` reverses that: it re-encodes the string to the bytes
windows-1252 would have produced and decodes those as UTF-8. If the string
is not valid windows-1252, or the bytes are not valid UTF-8, the original
string is returned unchanged - so pure ASCII and already-correct text are
never touched.
"""


def _cp1252_bytes(s: str) -> bytes:
    """The bytes a windows-1252 decoder would have produced.

    windows-1252 leaves five byte values undefined (0x81, 0x8D, 0x8F, 0x90,
    0x9D). A decoder renders those as C1 control characters, so they still
    carry their byte value and are passed through as-is.
    """
    out = bytearray()
    for ch in s:
        try:
            out.extend(ch.encode("cp1252"))
        except UnicodeEncodeError:
            code = ord(ch)
            if code <= 0xFF:
                out.append(code)
            else:
                raise
    return bytes(out)


def repair_sse_text(s: str) -> str:
    """Restore UTF-8 text that was decoded as windows-1252."""
    if not s:
        return s
    try:
        raw = _cp1252_bytes(s)
    except UnicodeEncodeError:
        return s
    try:
        fixed = raw.decode("utf-8")
    except UnicodeDecodeError:
        return s
    return fixed
