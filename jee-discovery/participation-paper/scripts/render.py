"""Build both vector figures and the reading PDF from the public aggregates."""
import os
from pathlib import Path
import re
from html import escape
import csv

os.environ.setdefault("SOURCE_DATE_EPOCH", "1796947200")
import markdown
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from weasyprint import HTML

PAPER = Path(__file__).resolve().parents[1]
OUT = PAPER / "figures"
TEAL, NAVY, MUTED = "#006e71", "#192f3b", "#4b5860"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"axes.labelcolor":NAVY,
                     "text.color":NAVY, "xtick.color":MUTED, "ytick.color":MUTED,
                     "axes.spines.top":False,"axes.spines.right":False,
                     "svg.fonttype":"none","svg.hashsalt":"participation-paper"})


def read(name):
    with (PAPER / "tables" / (name + ".csv")).open(newline="") as f:
        return list(csv.DictReader(f))


def save(fig, name, description):
    fig.savefig(OUT / (name + ".svg"), metadata={"Date":None, "Description":description},
                facecolor="white")
    svg = OUT / (name + ".svg")
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


def repository_figure():
    rows = read("roles-boundary-sensitivity")
    fig, axes = plt.subplots(1, 2, figsize=(8.05,3.35), sharey=True)
    fig.subplots_adjust(left=.102, right=.98, top=.82, bottom=.21, wspace=.18)
    for ax, scope, title in zip(axes, ["primary","verified"], ["Primary repository links","Rule-verified links"]):
        vals = {r["metric"]:r for r in rows if r["scope"]==scope and r["population"]=="all roster"}
        keys = ["broad_active_rate","same_placements_all_repositories","restricted_active_rate"]
        ys = [100*float(vals[k]["estimate"]) for k in keys]
        ax.plot(range(3),ys,color=TEAL,lw=1.8)
        for i,(k,y) in enumerate(zip(keys,ys)):
            low,hi = [100*float(vals[k][v]) for v in ("lo","hi")]
            ax.errorbar(i,y,yerr=[[y-low],[hi-y]],fmt="o",ms=6,color=TEAL,capsize=4)
            ax.annotate(f"{y:.1f}%",(i,hi),xytext=(0,4),textcoords="offset points",
                        ha="center",fontsize=10,weight="bold")
        ax.set(ylim=(5,46),xlim=(-.37,2.37),yticks=[10,20,30,40])
        ax.set_xticks(range(3),["All active,\nall links","Retained active,\nall links","Retained active,\nselected links"],fontsize=8)
        ax.set_title(title,fontsize=11,loc="left",fontweight="bold")
        ax.grid(axis="y",color="#dce2e4",lw=.7)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Cross-author placements (%)")
    save(fig,"repository-scope","Sequential change in population and repository scope with organization-resampling intervals.")


def frequency_figure():
    rows = read("collection-thresholds")
    fig, axes = plt.subplots(1,3,figsize=(8.05,3.35),sharey=True)
    fig.subplots_adjust(left=.092,right=.98,top=.76,bottom=.2,wspace=.15)
    for ax,metric,title in zip(axes,["actions","sessions_60m","placement_PRs"],
                               ["Review actions","Estimated sessions","Distinct PRs"]):
        selected=sorted([r for r in rows if r["measure"]==metric and r["linkage"]=="broad"],
                        key=lambda r:int(r["threshold"]))
        for i,row in enumerate(selected):
            a,b=int(row["A"]),int(row["B"])
            ax.plot([i-.08,i+.08],[a,b],color=MUTED,lw=1)
            ax.plot(i-.08,a,"o",ms=6,mfc="white",mec=NAVY,mew=1.3)
            ax.plot(i+.08,b,"s",ms=5,color=TEAL)
            ax.annotate(f"+{b-a}",(i+.08,b),xytext=(0,8),textcoords="offset points",
                        ha="center",color=TEAL,weight="bold")
        ax.set(ylim=(0,276),xlim=(-.45,3.45),yticks=[0,50,100,150,200,250])
        ax.set_xticks(range(4), ["1","2","5","10"])
        ax.set_title(title,fontsize=11,loc="left",weight="bold")
        ax.grid(axis="y",color="#dce2e4",lw=.7)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Placements meeting threshold")
    fig.supxlabel("Minimum number of observations",y=.04,fontsize=9)
    handles=[Line2D([],[],ls="",marker="o",mfc="white",mec=NAVY,label="Focal extract (A)"),
             Line2D([],[],ls="",marker="s",color=TEAL,label="Pooled extracts (B)")]
    fig.legend(handles=handles,ncol=2,loc="upper center",frameon=False,bbox_to_anchor=(.51,1.01))
    save(fig,"frequency-thresholds","Observed binary reclassification across frequency thresholds and activity units.")


def render_pdf():
    md=(PAPER/"MANUSCRIPT.md").read_text()
    body=markdown.markdown(md,extensions=["tables","sane_lists"])
    body=re.sub(r'<p>(<img [^>]+/>)</p>\s*<p><em>(Figure [^<]+)</em></p>',
                r'<figure>\1<figcaption>\2</figcaption></figure>',body)
    body=body.replace('<p><strong>Table ', '<p class="tablecaption"><strong>Table ')
    css="""
    @page {size:A4; margin:18mm 21mm 19mm;
      @top-left {content:'MEASURING CODE REVIEW PARTICIPATION';font:7pt 'DejaVu Sans';color:#65757a;letter-spacing:.6pt}
      @bottom-right {content:counter(page);font:8pt 'DejaVu Sans';color:#47565a}}
    @page:first {@top-left {content:none}}
    body{font:10.2pt/1.47 'DejaVu Serif',serif;color:#1d292f}
    h1,h2,h3{font-family:'DejaVu Sans',sans-serif;line-height:1.17;break-after:avoid}
    h1{font-size:24pt;color:#163b46;margin:0 0 6mm;letter-spacing:-.65pt}
    h2{font-size:14pt;color:#144b53;margin:6mm 0 2.5mm}
    h3{font-size:11.5pt;color:#243d47;margin:4.5mm 0 2mm}
    p{margin:0 0 2.8mm;orphans:3;widows:3}
    ol{padding-left:6.5mm} li{margin:0 0 2mm}
    a{color:#145766;text-decoration:none}
    table{width:100%;border-collapse:collapse;break-inside:avoid;font:8.6pt/1.32 'DejaVu Sans';margin:2mm 0 4mm}
    th,td{text-align:right;border-bottom:.4pt solid #b9cbd0;padding:1.5mm 1.4mm}
    td:first-child,th:first-child{text-align:left} th{background:#edf4f3;color:#164a4e}
    .tablecaption{font:9pt/1.4 'DejaVu Sans';break-after:avoid}
    figure{margin:3mm 0 4mm;break-inside:avoid} img{display:block;width:100%}
    figcaption{font:8.5pt/1.42 'DejaVu Sans';color:#40525a;margin:1mm 1mm 0}
    """
    title=escape(md.splitlines()[0].removeprefix("# "))
    html=f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title><style>{css}</style></head><body>{body}</body></html>'
    document=HTML(string=html,base_url=PAPER.as_uri()+"/").render()
    document.write_pdf(PAPER/"MANUSCRIPT.pdf",pdf_identifier=b"review-participation")
    print(f"Rendered two SVG figures and {len(document.pages)} pages.")


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    repository_figure()
    frequency_figure()
    render_pdf()
