"""Loading subtitle files (SRT or ASS) and writing aligned SRT."""
import pysubs2


def load(path):
    """Return dialogue events sorted by start time (comments and empty lines dropped)."""
    try:
        subs = pysubs2.load(path, encoding='utf-8-sig')
    except UnicodeDecodeError:
        subs = pysubs2.load(path, encoding='cp932')
    ev = [e for e in subs if not e.is_comment and e.plaintext.strip() and e.end > e.start]
    ev.sort(key=lambda e: e.start)
    return ev


def write_srt(lines, path):
    """lines: [(start_s, end_s, text)] -> UTF-8 SRT."""
    out = pysubs2.SSAFile()
    for s, t, text in lines:
        out.append(pysubs2.SSAEvent(start=int(round(s * 1000)), end=int(round(t * 1000)), text=text))
    out.save(path, format_='srt', encoding='utf-8')
