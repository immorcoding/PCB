"""Extract text of pages a..b (1-based PDF page index) of a PDF: python -I pdfpages.py <pdf> <a> <b> <out.txt>"""
import sys
from pypdf import PdfReader
r = PdfReader(sys.argv[1])
a, b = int(sys.argv[2]), int(sys.argv[3])
with open(sys.argv[4], "w", encoding="utf-8") as f:
    f.write("pages %d\n" % len(r.pages))
    for i in range(a - 1, min(b, len(r.pages))):
        f.write("\n===== PDF page %d =====\n" % (i + 1))
        f.write(r.pages[i].extract_text() or "")
