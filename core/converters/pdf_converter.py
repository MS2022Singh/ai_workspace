import os
from fpdf import FPDF

FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
REGULAR = os.path.join(FONT_DIR, "segoeui.ttf")
BOLD    = os.path.join(FONT_DIR, "segoeuib.ttf")

def text_to_pdf(text: str, out_path: str) -> str:
    pdf = FPDF()
    pdf.add_page()
    pdf.add_font("UI", "", REGULAR)
    pdf.add_font("UI", "B", BOLD)
    pdf.set_font("UI", size=11)
    for line in text.split("\n"):
        pdf.multi_cell(0, 6, line if line.strip() else " ")
    pdf.output(out_path)
    return out_path
