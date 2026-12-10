"""Generate publication artwork, editable table data and the reading PDFs, offline."""
import csv
import importlib.util
import os
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path
import xml.etree.ElementTree as ET

os.environ.setdefault("SOURCE_DATE_EPOCH", "1796947200")
import markdown
import matplotlib.pyplot as plt
from weasyprint import HTML

BASE = Path(__file__).resolve().parents[1]
FROZEN = BASE / "reproducibility/jee-discovery/participation-paper"
ART = BASE / "figures"
MAPPINGS = {"repository-scope":"figure-1", "frequency-thresholds":"figure-2"}


def write_figures():
    spec = importlib.util.spec_from_file_location("frozen_art", FROZEN/"scripts/render.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.plt.rcParams.update({"pdf.fonttype":42})
    def save(fig,name,description):
        path = ART / MAPPINGS[name]
        fig.savefig(path.with_suffix(".pdf"), metadata={"Title":description,"CreationDate":datetime(2026,12,11,tzinfo=timezone.utc)})
        fig.savefig(path.with_suffix(".svg"), metadata={"Description":description,"Date":None})
        svg=path.with_suffix(".svg")
        svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines())+"\n")
        fig.savefig(path.with_suffix(".png"), dpi=240, facecolor="white")
        plt.close(fig)
    ART.mkdir(exist_ok=True)
    mod.save = save
    mod.repository_figure()
    mod.frequency_figure()


def markdown_body(md):
    return markdown.markdown(md, extensions=["tables","sane_lists"],output_format="xhtml")


def copy_tables(body):
    doc = ET.fromstring("<article>"+body+"</article>")
    tables = doc.findall("table")
    assert len(tables)==2
    out = BASE/"tables"
    out.mkdir(exist_ok=True)
    for i,t in enumerate(tables,1):
        with (out/f"table-{i}.csv").open("w",newline="") as f:
            writer=csv.writer(f,lineterminator="\n")
            for tr in t.iter("tr"):
                writer.writerow(["".join(td.itertext()) for td in tr])


def render(source,dest):
    md=source.read_text()
    body=markdown_body(md)
    if dest.stem=="Manuscript":
        copy_tables(body)
    body=re.sub(r'<p>(<img [^>]+/>)</p>\s*<p><em>(Figure [^<]+)</em></p>',
                r'<figure>\1<figcaption>\2</figcaption></figure>',body)
    body=body.replace("<h2>References</h2>",'<h2 class="references">References</h2>')
    body=body.replace('<p><strong>Table ','<p class="tablecaption"><strong>Table ')
    css="""
    @page{size:A4;margin:18mm 21mm 19mm;
      @top-left{content:'MEASURING CODE REVIEW PARTICIPATION';font:7pt 'DejaVu Sans';letter-spacing:.6pt;color:#617477}
      @bottom-right{content:counter(page);font:8pt 'DejaVu Sans';color:#47565a}}
    @page:first{@top-left{content:none}}
    body{font:10.2pt/1.46 'DejaVu Serif',serif;color:#172930}
    h1,h2,h3{font-family:'DejaVu Sans',sans-serif;line-height:1.2;break-after:avoid}
    h1{font-size:23pt;margin:0 0 4mm;color:#173f47}
    h2{font-size:14pt;margin:6mm 0 2.5mm;color:#174e52}
    h3{font-size:11.6pt;margin:4.5mm 0 2mm}
    p{margin:0 0 2.85mm;orphans:3;widows:3}
    a{color:#15566b;text-decoration:none}
    h2.references~p{font-size:9.3pt;line-height:1.35;margin-bottom:2.3mm;break-inside:avoid}
    table{border-collapse:collapse;width:100%;break-inside:avoid;font:8.4pt/1.34 'DejaVu Sans';margin:2mm 0 4mm}
    td,th{padding:1.6mm 1.3mm;text-align:right;border-bottom:.4pt solid #c4d6d8}
    td:first-child,th:first-child{text-align:left}
    th{background:#edf4f3;color:#13444a}
    .tablecaption{break-after:avoid;font:9pt/1.4 'DejaVu Sans';}
    figure{margin:4mm 0;break-inside:avoid}
    img{display:block;width:100%}
    figcaption{font:8.6pt/1.4 'DejaVu Sans';color:#3d5058;margin:1mm}
    """
    title=escape(md.splitlines()[0].removeprefix("# "))
    content=f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title><style>{css}</style></head><body>{body}</body></html>'
    doc=HTML(string=content,base_url=source.parent.as_uri()+"/").render()
    doc.write_pdf(dest, pdf_identifier=b"jss-review-participation")
    print(dest.name, len(doc.pages), "pages")


if __name__=="__main__":
    write_figures()
    for name in ["manuscript/Manuscript","supplement/Supplement-S1"]:
        src = BASE/(name+".md")
        render(src,src.with_suffix(".pdf"))
