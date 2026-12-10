"""Build aggregate-only publication figures from the accompanying tables."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "tables"
OUT = ROOT / "figures"
INK = "#152E45"
TEAL = "#076B70"
ORANGE = "#A64A13"

def style():
    plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":11, "axes.labelcolor":INK,
                         "text.color":INK, "xtick.color":INK, "ytick.color":INK,
                         "axes.spines.top":False, "axes.spines.right":False,
                         "axes.spines.left":False, "axes.spines.bottom":False,
                         "svg.fonttype":"none", "svg.hashsalt":"phase3-archive"})
    OUT.mkdir(exist_ok=True)

def save(fig, name, desc):
    fig.savefig(OUT/(name+".svg"), bbox_inches="tight", facecolor="white",
                metadata={"Date":None, "Description":desc, "Creator":"Matplotlib, Phase 3"})
    plt.close(fig)

def archive_coverage():
    tab = pd.read_csv(TABLES / "ab-comparison.csv")
    tab = tab[tab.metric.eq("B_actions_missing_in_A")].set_index("frame")
    selected = [("full_roster","All placement records"), ("multiple_placement_site_year","Multiple placements in organization-year"),
                ("single_placement_site_year","One placement in organization-year")]
    fig, ax = plt.subplots(figsize=(9.5,3.7))
    for y,(key,label) in zip([2,1,0],selected):
        row = tab.loc[key]
        ax.plot([row.lo,row.hi],[y,y],lw=3,color=TEAL,solid_capstyle="round")
        ax.scatter(row.estimate,y,color=TEAL,s=65, zorder=3)
        ax.text(0.21,y,f"{int(row.numerator):,}/{int(row.denominator):,}  ({row.estimate:.1%})",va="center")
    ax.set(yticks=[2,1,0],yticklabels=[p[1] for p in selected],ylim=(-.5,2.6), xlim=(-.004,.29))
    ax.set_xticks([0,.05,.10,.15,.20])
    ax.xaxis.set_major_formatter(PercentFormatter(1,0))
    ax.set_xlabel("Share of pooled outgoing actions missing from the focal file")
    ax.grid(axis="x", color="#DFE6E9");ax.set_axisbelow(True);ax.tick_params(length=0,pad=8)
    ax.set_title("Which review actions did pooling recover?",loc="left",fontweight="bold",pad=16)
    fig.subplots_adjust(left=.35,right=.98,bottom=.34,top=.83)
    fig.text(.02,.04,"Intervals resample organizations. The singleton zero reflects a donor-dependent method.\nThe pooled record is the denominator. Omission from both sources is unknown.",fontsize=10)
    save(fig,"review-action-omissions","Action counts and site bootstrap intervals comparing the existing archive extracts.")

def sample_plan():
    table = pd.read_csv(TABLES / "judgment-sample-strata.csv").set_index("stratum")
    rows = [("positive","All screen positives"),("pull_request_review_0-8","Review summary · 0–8 cleaned words"),
            ("pull_request_review_9+","Review summary · 9+"),("review_comment_0-8","Inline comment · 0–8"),
            ("review_comment_9+","Inline comment · 9+")]
    fig,ax=plt.subplots(figsize=(9.4,4))
    for y,(key,label) in zip(range(4,-1,-1),rows):
        r=table.loc[key];color=ORANGE if key=="positive" else TEAL
        ax.barh(y,r.selected,color=color,height=.50)
        ax.text(r.selected+3,y,f"{int(r.selected)} of {int(r.population):,}",va="center",fontsize=10)
    ax.set(xlim=(0,239),yticks=list(range(4,-1,-1)),yticklabels=[n for k,n in rows],ylim=(-.65,4.8))
    ax.tick_params(length=0,pad=7);ax.set_xlabel("Actions selected for two independent expert ratings");ax.grid(axis="x",color="#DFE6E9");ax.set_axisbelow(True)
    ax.set_title("497 review actions selected for expert assessment",loc="left",fontweight="bold",pad=12)
    fig.subplots_adjust(left=.33,right=.98,bottom=.28,top=.85)
    fig.text(.02,.045,"50 screen positives were selected with certainty. The other 447 were randomly drawn from 3,297 negatives.\nNo expert ratings have been entered.",fontsize=10)
    save(fig,"expert-validation-sample","Selected and eligible action counts by lexical screen, channel and brevity.")

if __name__=="__main__":
    style()
    archive_coverage()
    sample_plan()
