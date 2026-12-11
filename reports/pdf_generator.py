from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT=Path(__file__).resolve().parents[1]
BLUE=colors.HexColor("#00407A")
GREEN=colors.HexColor("#177346")
INK=colors.HexColor("#172C42")

def generate_pdf(title, meta, rows, totals, notes):
    for name,filename in (("MARPOLRegular","DejaVuSans.ttf"),("MARPOLBold","DejaVuSans-Bold.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name,str(ROOT/filename)))
    regular=ParagraphStyle("normal",fontName="MARPOLRegular",fontSize=8,leading=11,textColor=INK)
    bold=ParagraphStyle("bold",parent=regular,fontName="MARPOLBold")
    head=ParagraphStyle("header",parent=bold,fontSize=13,leading=18,textColor=BLUE)
    sub=ParagraphStyle("sub",parent=regular,fontSize=11,leading=14,textColor=BLUE)
    note=ParagraphStyle("note",parent=regular,fontSize=7,leading=10,textColor=colors.HexColor("#526478"))
    def p(value,style=regular): return Paragraph(escape(str(value)),style)
    def table(data,widths,kind="standard"):
        cells=[]
        for i,row in enumerate(data):
            emphasis=i==0 or (kind=="totals" and i in (3,4) and row[0].startswith(("Toplam hizmet","Service total")))
            cells.append([p(x,bold if emphasis else regular) for x in row])
        t=Table(cells,colWidths=widths,repeatRows=1,hAlign="LEFT")
        cmds=[("BACKGROUND",(0,0),(-1,0),colors.HexColor("#E6EFF6")),
              ("LINEBELOW",(0,0),(-1,0),.7,BLUE),
              ("LINEBELOW",(0,1),(-1,-1),.35,colors.HexColor("#D8E2EA")),
              ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
              ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
              ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]
        if kind=="totals":
            for i,row in enumerate(data):
                if row[0].startswith(("Toplam hizmet","Service total")):
                    cmds += [("BACKGROUND",(1,i),(1,i),colors.HexColor("#E1F3E8")),
                             ("BACKGROUND",(2,i),(2,i),colors.HexColor("#E6EFF6"))]
        t.setStyle(TableStyle(cmds))
        return t
    out=BytesIO()
    doc=SimpleDocTemplate(out,pagesize=A4,rightMargin=36,leftMargin=36,topMargin=34,bottomMargin=34)
    story=[p("T.C. MUĞLA BÜYÜKŞEHİR BELEDİYESİ",head),p(title,sub),Spacer(1,6),
           HRFlowable(width="100%",thickness=1.3,color=BLUE,spaceAfter=8),
           table(meta,[150,360]),Spacer(1,9)]
    if len(rows)>1: story += [table(rows,[112,47,47,48,60,52,72,72]),Spacer(1,9)]
    story += [table(totals,[222,144,144],"totals"),Spacer(1,10)]
    story.extend(p(x,note) for x in notes)
    def footer(canvas,doc):
        canvas.setStrokeColor(BLUE)
        canvas.line(36,25,A4[0]-36,25)
        canvas.setFont("MARPOLRegular",7)
        canvas.setFillColor(INK)
        canvas.drawString(36,14,"MARPOL 2.0")
        canvas.drawRightString(A4[0]-36,14,str(doc.page))
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return out.getvalue()
