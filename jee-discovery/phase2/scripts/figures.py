"""Publication-size, aggregate-only static figures. All data come from the exported tables."""
from pathlib import Path
import os
os.environ.setdefault("MPLCONFIGDIR","/tmp/jee-phase2-matplotlib")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
from common import ROOT,OUT
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"figure.dpi":140,"savefig.dpi":220,"pdf.fonttype":42})
def save(fig,name):
    for ext in ("pdf","png"):fig.savefig(ROOT/"figures"/(name+"."+ext),bbox_inches="tight",facecolor="white")
    plt.close(fig)

def linkage():
    df=pd.read_csv(OUT/"B-strict-decomposition.csv").query("scope=='all'").iloc[:3].reset_index()
    fig,ax=plt.subplots(figsize=(7.4,3.1),layout="constrained")
    for i,r in df.iterrows():
        y=2-i; ax.errorbar(r.estimate,y,xerr=[[r.estimate-r.lo],[r.hi-r.estimate]],fmt="o",color=["#146772","#385998","#9a463a"][i],capsize=4,ms=8)
        ax.text(r.hi+.008,y,f"{['229/689','106/377','85/377'][i]}   {r.estimate:.1%}",va="center",fontsize=9)
    ax.set_yticks([2,1,0],["All placements with review activity\nAll linked repositories","Strict-eligible placements\nAll linked repositories","Same strict-eligible placements\nOnly strict repositories"])
    ax.set(xlim=(0,.53),ylim=(-.6,2.6),xlabel="Placements with a recorded review on another author’s change")
    ax.xaxis.set_major_formatter(PercentFormatter(1));ax.grid(axis="x",alpha=.2)
    save(fig,"linkage-and-participation")

def landmark():
    df=pd.read_csv(OUT/"B-landmark-comparisons.csv")
    rows=[]
    for scope,sub,method in [("all_links","all","crude"),("all_links","all","within_org_year_volume"),("all_links","coobserved","within_org_year_volume"),("strict","all","within_org_year_volume")]:
        rows.append(df[(df.scope==scope)&(df.subset==sub)&(df.signal=="open_prs")&(df.comparison_method==method)].iloc[0])
    fig,ax=plt.subplots(figsize=(7.4,3.4),layout="constrained");ax.axvline(0,color="#444",lw=1)
    labels=["All linked placements, crude","Within site, year and activity","Co-observed placements, matched","Strict links, matched"]
    for j,q in enumerate(rows):
        i=3-j
        ax.errorbar(100*q.estimate,i,xerr=[[100*(q.estimate-q.lo)],[100*(q.hi-q.estimate)]],fmt="o",color="#146772",capsize=4)
    ax.set_yticks([3,2,1,0],[f"{k} (n={int(q.n)})" for k,q in zip(labels,rows)])
    ax.set(xlim=(-24,24),ylim=(-.55,3.55),xlabel="Difference in subsequent recorded review (percentage points)")
    ax.grid(axis="x",alpha=.2);save(fig,"visible-work-and-later-review")

def timing():
    d=pd.read_csv(OUT/"C-fixed-risk.csv")
    fig,ax=plt.subplots(figsize=(6.5,3.4),layout="constrained")
    for key,label,color,shift in [("input_roster","All 1,482 roster placements","#146772",-.6),("prewindow_active","561 with captured prior activity","#ae5943",0),("prewindow_outgoing","75 with a captured prior review","#375a9b",.6)]:
        q=d[d.frame.eq(key)];ax.errorbar(q.to_day_exclusive+shift,q.estimate,yerr=[q.estimate-q.lo,q.hi-q.estimate],fmt="o-",capsize=3,color=color,label=label)
    ax.set(xticks=[28,56,91],xticklabels=["Week 4","Week 8","Standard end"],xlim=(23,97),ylim=(0,.93),ylabel="Cumulative share with a captured cross-author review")
    ax.yaxis.set_major_formatter(PercentFormatter(1));ax.grid(axis="y",alpha=.2);ax.legend(frameon=False,fontsize=8,loc="upper left");save(fig,"first-observed-review")
def comparisons():
    a=pd.read_csv(OUT/"B-same-artifact-uptake.csv").query("scope=='all_links' and frame=='open_signal'").set_index("metric")
    b=pd.read_csv(OUT/"B-matched-addressed-requests.csv").iloc[0]
    fig,axs=plt.subplots(1,2,figsize=(8.0,3.4),sharey=True,layout="constrained")
    panels=[(axs[0],["Anywhere","Same\nrepository","Same\nchange"],[int(a.at[v,"positive"]) for v in ["any_later_review","same_identified_repository","same_PR_before_close"]],149,"Visible work at week four","28-day follow-up · 149 placements"),
            (axs[1],["Addressed\nchange","Comparison\nchange"],[int(b.addressed_return),int(b.comparison_return)],int(b.n),"Matched review requests","14-day follow-up · 30 matched pairs")]
    for ax,labels,counts,n,title,subtitle in panels:
        x=np.arange(len(counts));val=np.asarray(counts)/n
        ax.bar(x,val,color=["#246b78","#818b9e","#414e60"][:len(counts)],width=.58)
        for i,(c,y) in enumerate(zip(counts,val)):ax.text(i,y+.02,f"{c}/{n}",ha="center",fontsize=9)
        ax.set(xticks=x,xticklabels=labels,ylim=(0,.74));ax.set_title(title+"\n"+subtitle,fontsize=10,loc="left")
        ax.grid(axis="y",alpha=.15);ax.yaxis.set_major_formatter(PercentFormatter(1))
    axs[0].set_ylabel("Share with a captured review")
    save(fig,"uptake-on-a-specific-change")
if __name__=="__main__":linkage();landmark();timing();comparisons()

