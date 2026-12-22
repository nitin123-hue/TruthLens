from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

pdfmetrics.registerFont(TTFont("Vera", "Vera.ttf"))
pdfmetrics.registerFont(TTFont("VeraBold", "VeraBd.ttf"))


def render(r):
    out = BytesIO()
    doc = SimpleDocTemplate(
        out,
        pagesize=A4,
        title="TruthLens | Claim report",
        leftMargin=46,
        rightMargin=46,
        topMargin=68,
        bottomMargin=54,
    )
    story = []

    def frame(c, doc):
        c.setFillColorRGB(0.06, 0.13, 0.20)
        c.rect(0, 796, 596, 46, fill=True, stroke=False)
        c.setFont("VeraBold", 14)
        c.setFillColorRGB(0.46, 0.95, 0.78)
        c.drawString(46, 814, "TruthLens")
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Vera", 9)
        c.drawRightString(
            548,
            814,
            datetime.fromtimestamp(r["created"], timezone.utc).strftime("%d %b %Y   %H:%M UTC"),
        )
        c.setFillColorRGB(0.3, 0.38, 0.42)
        c.drawString(46, 30, "Review the linked sources before sharing a claim.")
        c.drawRightString(548, 30, str(doc.page))

    def line(text, size=10, bold=False, color="#20324a", link=None):
        content = escape(text)
        if link:
            content = "<link href=" + quoteattr(link) + "><u>" + content + "</u></link>"
        story.append(
            Paragraph(
                content,
                ParagraphStyle(
                    "p",
                    fontName="VeraBold" if bold else "Vera",
                    fontSize=size,
                    textColor=color,
                    leading=size * 1.42,
                    spaceAfter=7,
                ),
            )
        )

    line("CLAIM ANALYSIS   /   " + str(r["id"]), 9, True, "#007362")
    line(r["claim"], 17, True)
    if r.get("url"):
        line("Open submitted article", 10, False, "#006d65", r["url"])
    line(r["verdict"] + "  /  " + r["method"], 13, True)
    line(r["reason"])
    for n in r["notes"]:
        line(n, 9)
    story.append(Spacer(1, 8))
    line("Writing style classifier", 12, True)
    ml = r["ml"]
    line(
        r["model"]
        + "   |   "
        + ml["label"]
        + (
            " class   |   " + str(ml["confidence"]) + "% model confidence"
            if ml["confidence"] is not None
            else ""
        )
    )
    line(
        "This score measures similarity to training articles, not factual accuracy. Short claims are especially unreliable.",
        9,
    )
    if ml["terms"]:
        line(
            "Features: " + ", ".join(t["word"] + " (" + t["direction"] + ")" for t in ml["terms"]),
            9,
        )
    line("Sources and related reading", 12, True)
    if not r["sources"]:
        line("No relevant source was retrieved.")
    for i, s in enumerate(r["sources"]):
        line(f"{i + 1}. {s['publisher']} / {s['title']}", 10, True, "#006d65", s["url"])
        line(("Cited • " if s.get("cited") else "Related • ") + s["summary"], 9)
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return out.getvalue()
