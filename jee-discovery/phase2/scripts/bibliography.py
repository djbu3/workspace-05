"""Verify public bibliographic records. Local archive identifiers are never sent."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from difflib import SequenceMatcher
import csv, json, re, time
from urllib.request import Request,urlopen
from urllib.parse import quote,urlencode
ROOT=Path(__file__).resolve().parents[1]
OLD=json.loads((ROOT.parent/"outputs/literature-metadata.json").read_text())
extra="""
10.1080/02602938.2023.2222937
10.1080/02602938.2026.2672116
10.1080/02602938.2018.1463354
10.1080/00461520.2016.1207538
10.1080/02602938.2023.2177613
10.1016/j.chb.2023.107857
10.1037/0033-2909.128.4.612
10.1002/sce.21496
10.1145/3387904.3389270
10.1145/3626252.3630769
10.1177/23328584211052044
10.1017/CBO9780511815355
10.1080/1363908032000093012
10.1108/JWL-08-2023-0136
10.1007/s10648-010-9127-6
10.1111/j.1469-7610.1976.tb00381.x
10.1002/jee.20259
10.1002/j.2168-9830.2008.tb00984.x
10.1002/j.2168-9830.2007.tb00945.x
10.1007/s10664-025-10791-2
10.3102/01623737017003305
10.1002/jee.20451
10.1002/jee.70086
Socialization in an Open Source Software Community: A Socio-Technical Analysis
Characteristics of Useful Code Reviews: An Empirical Study at Microsoft
How Does Code Reviewing Feedback Evolve? A Longitudinal Study at Dell EMC
The Impact of Human Factors on the Participation Decision of Reviewers in Modern Code Review
10.1007/s10664-016-9452-6
""".strip().splitlines()
def normalize(x):return " ".join(re.findall(r"[a-z0-9]+",x.lower()))
def get(q):
    b="https://api.crossref.org/works"
    direct=q.startswith("10.")
    params={"query.bibliographic":q,"rows":6}
    url=b+"/"+quote(q,safe="/") if direct else b+"?"+urlencode(params)
    for attempt in range(3):
        try:
            with urlopen(Request(url,headers={"User-Agent":"EngineeringEducationBibliography/1.0"}),timeout=18) as r:data=json.load(r)["message"]
            break
        except Exception:
            if attempt==2:raise
            time.sleep(1+attempt)
    if not direct:
        data=max((item for item in data["items"] if item.get("title")),key=lambda x:SequenceMatcher(None,normalize(q),normalize(x["title"][0])).ratio())
        assert SequenceMatcher(None,normalize(q),normalize(data["title"][0])).ratio()>.89,(q,data.get("title"))
    return dict(doi=data["DOI"].lower(),title=data["title"][0],authors=", ".join(x.get("family",x.get("name","")) for x in data.get("author",[])),
                year=data["published"]["date-parts"][0][0],venue=(data.get("container-title") or [""])[0],metadata_source="Crossref API",
                link="https://doi.org/"+data["DOI"],verified=datetime.now(timezone.utc).date().isoformat())
if __name__=="__main__":
    records=[dict(doi=r["doi"].lower(),title=r["title"],authors=", ".join(r["authors"]),year=r["year"],venue=r["venue"],link="https://doi.org/"+r["doi"],
                  metadata_source="Verified phase-one Crossref record",verified="phase-one archive") for r in OLD]
    with ThreadPoolExecutor(max_workers=4) as pool: records.extend(pool.map(get,extra))
    records.extend([
        dict(doi="",title="Cognitive Apprenticeship: Teaching the Crafts of Reading, Writing, and Mathematics",authors="Collins, Brown, Newman",year=1989,venue="Knowing, Learning, and Instruction",metadata_source="Author chapter",link="https://web.eecs.umich.edu/~mjguz/csl/home.cc.gatech.edu/allison/uploads/4/collins1989.pdf",verified="public primary copy"),
        dict(doi="10.48550/arXiv.2604.22120",title="Same Project, Different Start: How Contribution Events Shape Activity and Retention in Open Source",authors="Ouf, Guizani",year=2026,venue="arXiv preprint",metadata_source="arXiv abstract",link="https://arxiv.org/abs/2604.22120",verified="public preprint")])
    assert len({r["link"].lower() for r in records})==len(records)
    with (ROOT/"tables/literature-references.csv").open("w",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=["doi","title","authors","year","venue","link","metadata_source","verified"]);w.writeheader();w.writerows(records)
    print(len(records),"references")

