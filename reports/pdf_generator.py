from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parents[1]
BLUE = colors.HexColor("#00407A")

def generate_pdf(title, meta, rows, totals, notes):
    for name,filename in (("MARPOLRegular","DejaVuSans.ttf"),("MARPOLBold","DejaVuSans-Bold.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name,str(ROOT/filename)))
    normal = ParagraphStyle("normal",fontName="MARPOLRegular",fontSize=8,leading=11)
    heading = ParagraphStyle("heading",fontName="MARPOLBold",fontSize=14,leading=19,textColor=BLUE)
    def p(x): return Paragraph(escape(str(x)),normal)
    def table(data,widths):
        t=Table([[p(x) for x in row] for row in data],colWidths=widths,repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#E8F0F7")),
                               ("GRID",(0,0),(-1,-1),.35,colors.HexColor("#D0D9E2")),
                               ("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),
                               ("BOTTOMPADDING",(0,0),(-1,-1),5)]))
        return t
    out=BytesIO()
    doc=SimpleDocTemplate(out,pagesize=A4,rightMargin=36,leftMargin=36,topMargin=36,bottomMargin=36)
    story=[Paragraph(escape("T.C. MUĞLA BÜYÜKŞEHİR BELEDİYESİ"),heading),
           Paragraph(escape(title),heading),Spacer(1,9),table(meta,[175,335]),Spacer(1,10),
           table(rows,[108,50,50,55,53,54,70,70]),Spacer(1,10),
           table(totals,[300,210]),Spacer(1,10)]
    story.extend(p(x) for x in notes)
    doc.build(story)
    return out.getvalue()
