import os
from fpdf import FPDF
from fpdf.enums import XPos, YPos

FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
REGULAR = os.path.join(FONT_DIR, "segoeui.ttf")
BOLD    = os.path.join(FONT_DIR, "segoeuib.ttf")


def _fit_lines(pdf, line, epw):
    """Wrap one logical line into physical lines that each fit the page width.

    Long unbroken tokens (e.g. "a/b/c/d/..." with no spaces, or a 2000-char
    run) are split by *measured* width, so fpdf2 never raises
    "Not enough horizontal space to render a single character".
    """
    if not line.strip():
        return [" "]
    lines, cur = [], ""
    for word in line.split(" "):
        if pdf.get_string_width(word) > epw:
            if cur:
                lines.append(cur)
                cur = ""
            chunk = ""
            for ch in word:
                if chunk and pdf.get_string_width(chunk + ch) > epw:
                    lines.append(chunk)
                    chunk = ch
                else:
                    chunk += ch
            cur = chunk
            continue
        trial = (cur + " " + word).strip()
        if cur and pdf.get_string_width(trial) > epw:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def text_to_pdf(text: str, out_path: str) -> str:
    pdf = FPDF()
    pdf.add_page()

    # Prefer a real Unicode TTF (accents/symbols render). If the Windows fonts
    # aren't present (other OS, stripped install), fall back to a built-in core
    # font instead of crashing.
    font = "helvetica"
    try:
        if os.path.exists(REGULAR):
            pdf.add_font("UI", "", REGULAR)
            if os.path.exists(BOLD):
                pdf.add_font("UI", "B", BOLD)
            font = "UI"
    except Exception:
        font = "helvetica"

    pdf.set_font(font, size=11)
    core = font == "helvetica"  # core fonts can't encode every char
    epw = pdf.w - pdf.l_margin - pdf.r_margin

    for raw in (text or "").split("\n"):
        line = raw
        if core:
            line = line.encode("latin-1", "replace").decode("latin-1")
        for physical in _fit_lines(pdf, line, epw):
            pdf.cell(epw, 6, physical, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.output(out_path)
    return out_path
