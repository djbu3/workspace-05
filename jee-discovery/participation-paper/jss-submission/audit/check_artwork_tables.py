"""Check actual manuscript/supplement table cells and vector figure coordinates against frozen results."""
import csv
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reproducibility/jee-discovery/participation-paper/tables"


def row(stem, **selector):
    with (TABLES / (stem+".csv")).open(newline="") as fp:
        rows = [r for r in csv.DictReader(fp) if all(r[k]==str(v) for k,v in selector.items())]
    if len(rows)!=1:
        raise ValueError(f"Select exactly one {stem} row: {selector}")
    return rows[0]


def markdown_tables(path):
    collected, current = [], []
    for line in path.read_text().splitlines()+[""]:
        if line.startswith("|"):
            cells=[c.strip() for c in line.strip("|").split("|")]
            if not all(re.fullmatch(r"[-:]+",c) for c in cells):
                current.append(cells)
        elif current:
            collected.append(current)
            current=[]
    return collected


def numeric(tokens):
    return [s.replace(",","") for s in re.findall(r'(?<!\w)\d[\d,]*(?:\.\d+)?',tokens)]


def expect(observed,wanted,description):
    if observed!=wanted:
        raise ValueError(f"{description}: {observed!r} != {wanted!r}")


def main_tables():
    tables=markdown_tables(ROOT/"manuscript/Manuscript.md")
    if len(tables)!=2:
        raise ValueError("Expected two manuscript tables")
    for i,table in enumerate(tables,1):
        with (ROOT/"tables"/f"table-{i}.csv").open(newline="") as fp:
            expect(list(csv.reader(fp)),table,"editable CSV vs manuscript")
    for item,measure in zip(tables[0][1:],["archived_flag","all_active","formal","inline","all_cross"],strict=True):
        active=row("roles-indicators",measure=measure,frame="focal endpoint-active")
        roster=row("roles-indicators",measure=measure,frame="roster")
        expected=[active["positive"],f"{100*float(active['share']):.2f}",f"{100*float(roster['share']):.2f}"]
        expect(numeric(" ".join(item[1:])),expected,f"Table 1 {measure}")
    measures=["actions","submitted_reviews","inline_comments","sessions_60m","placement_PRs","positive_placements"]
    for item,measure in zip(tables[1][1:],measures,strict=True):
        r=row("collection-metrics",linkage="broad",measure=measure)
        expected=[r[name] for name in ("A","B","net")]
        expected += [f"{100*float(r[name]):.2f}" for name in ("net_fraction_B","fraction_lo","fraction_hi")]
        expect(numeric(" ".join(item[1:])),expected,f"Table 2 {measure}")
    word = ROOT / "manuscript/Manuscript.docx"
    with ZipFile(word) as z:
        root=ET.fromstring(z.read("word/document.xml"))
    matches=[]
    for table in root.findall(".//{*}tbl"):
        matches.append([["".join(c.itertext()).strip() for c in tr.findall("{*}tc")] for tr in table.findall("{*}tr")])
    for n,table in enumerate(tables,1):
        if table not in matches:
            raise ValueError(f"Word Table {n} disagrees with manuscript CSV")


def supplement():
    for i,table in enumerate(markdown_tables(ROOT/"supplement/Supplement-S1.md")[:3],1):
        for j,items in enumerate(table[1:]):
            if i==1:
                metric=["sessions_30m","sessions_60m","sessions_240m","placement_PR_days"][j]
                r=row("collection-metrics",linkage="broad",measure=metric)
                expected=[r["A"],r["B"]]
            elif i==2:
                t=items[0]
                expected=[]
                for metric in ["actions","sessions_60m","placement_PRs"]:
                    r=row("collection-thresholds",linkage="broad",measure=metric,threshold=t)
                    expected += [r["A"],r["B"]]
            else:
                frame="year "+items[0]
                r=row("collection-subgroups",linkage="broad",frame=frame,measure="actions")
                expected=[r["placements"],r["A"],r["B"],r["positive_A"],r["positive_B"]]
            expect(numeric(" ".join(items[1:])),expected,f"Supplement S{i} row {j+1}")


def points(path_node):
    return list(map(float,re.findall(r"[-+]?[\d.]+",path_node.get("d"))))


def y_transform(panel):
    ticks=[]
    for g in panel.findall(".//{*}g"):
        if g.get("id","").startswith("ytick_"):
            y=points(g.find("./{*}g/{*}path"))[1]
            ticks.append((y,float(g.find(".//{*}text").text)))
    (y0,val0),(y1,val1)=ticks[:2]
    m=(val1-val0)/(y1-y0)
    return lambda y: val0+(y-y0)*m


def close(a,b):
    if not math.isclose(a,b,abs_tol=.0002):
        raise ValueError(f"Wrong plotted coordinate: {a} vs {b}")


def figures():
    for n in (1,2):
        svg = ET.parse(ROOT/"figures"/f"figure-{n}.svg")
        panels=[g for g in svg.findall(".//{*}g") if g.get("id","").startswith("axes_")]
        expect(len(panels),2 if n==1 else 3,"Figure panel count")
        value=y_transform(panels[0])
        for i,panel in enumerate(panels):
            paths=[(g.get("id",""),g.find("{*}path")) for g in list(panel) if g.find("{*}path") is not None]
            lines=[points(p) for key,p in paths if key.startswith("line2d_")]
            texts=[t.text or "" for t in panel.findall(".//{*}text")]
            if n==1:
                intervals=[points(p) for key,p in paths if key.startswith("LineCollection_")]
                expect(len(lines),1,"scope point series")
                scope=["primary","verified"][i]
                for k,(j,ends) in enumerate(zip(["broad_active_rate","same_placements_all_repositories","restricted_active_rate"],intervals,strict=True)):
                    r=row("roles-boundary-sensitivity",scope=scope,population="all roster",metric=j)
                    for coord,f in [(lines[0][2*k+1],"estimate"),(ends[1],"lo"),(ends[3],"hi")]:
                        close(value(coord),100*float(r[f]))
                    if f"{100*float(r['estimate']):.1f}%" not in texts:
                        raise ValueError("Missing scope-point label")
            else:
                metric=["actions","sessions_60m","placement_PRs"][i]
                labels=[t for t in texts if t.startswith("+")]
                for threshold,coords,label in zip((1,2,5,10),lines,labels,strict=True):
                    r=row("collection-thresholds",linkage="broad",measure=metric,threshold=threshold)
                    close(value(coords[1]),float(r["A"]))
                    close(value(coords[3]),float(r["B"]))
                    expect(label,"+"+r["net"],f"Figure 2 {metric} label")


if __name__=="__main__":
    main_tables()
    supplement()
    figures()
    print("The two main tables, three supplement tables, and all plotted values, interval endpoints and data labels agree with frozen aggregates.")
