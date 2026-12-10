"""Create the editable JSS documents from their local sources. Uses only the standard library."""
import argparse
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "asvg": "http://schemas.microsoft.com/office/drawing/2016/SVG/main",
    "cp": "http://schemas.openxmlformats.org/package/2006/metadata/core-properties",
    "dc": "http://purl.org/dc/elements/1.1/",
    "ct": "http://schemas.openxmlformats.org/package/2006/content-types",
    "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
}
for prefix, uri in NS.items():
    ET.register_namespace(prefix, uri)
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
DOC_REL = NS["r"] + "/"
WIDTH = 9360  # 6.5 inches in twentieths of a point.
GITHUB_FOLDER = "https://github.com/djbu3/workspace-05/blob/main/jee-discovery/participation-paper/jss-submission/"
INLINE = re.compile(r"\*\*(.+?)\*\*|\*([^*]+?)\*|`([^`]+?)`|\[([^\[\]]+)\]\(([^\s)]+)\)")


def qualified(name):
    if ":" not in name:
        return name
    prefix, local = name.split(":", 1)
    return "{%s}%s" % (NS[prefix], local)


def node(tag, parent=None, **attrs):
    attrs = {qualified(k): str(v) for k, v in attrs.items()}
    return ET.Element(qualified(tag), attrs) if parent is None else ET.SubElement(parent, qualified(tag), attrs)


def w(tag, parent=None, **attrs):
    return node("w:" + tag, parent, **{"w:" + k: v for k, v in attrs.items()})


def xml(element):
    return ET.tostring(element, encoding="utf-8", xml_declaration=True)


def zip_parts(path, parts):
    with ZipFile(path, "w") as archive:
        for name, data in parts.items():
            item = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.compress_type = ZIP_DEFLATED
            archive.writestr(item, data if isinstance(data, bytes) else xml(data))


def style_sheet():
    sheet = w("styles")
    styles = [
        ("Normal", "Normal", 22, "Times New Roman"),
        ("Title", "Title", 36, "Arial"),
        ("Heading1", "heading 1", 28, "Arial"),
        ("Heading2", "heading 2", 24, "Arial"),
        ("Caption", "Caption", 19, "Arial"),
        ("TableHeader", "Table header", 18, "Arial"),
        ("TableBody", "Table body", 18, "Arial"),
        ("Reference", "Reference", 20, "Times New Roman"),
    ]
    for key, name, size, face in styles:
        attrs = {"type": "paragraph", "styleId": key}
        if key == "Normal":
            attrs["default"] = "1"
        s = w("style", sheet, **attrs)
        w("name", s, val=name)
        if key != "Normal":
            w("basedOn", s, val="Normal")
        w("qFormat", s)
        p = w("pPr", s)
        if key in ("Title", "Heading1", "Heading2", "TableHeader"):
            w("keepNext", p)
        w("widowControl", p)
        before = 150 if key.startswith("Heading") else 0
        after = 45 if key.startswith("Table") else 100
        w("spacing", p, before=before, after=after, line=270, lineRule="auto")
        if key == "Reference":
            w("ind", p, left=280, hanging=280)
        if key.startswith("Heading"):
            w("outlineLvl", p, val=int(key[-1])-1)
        r = w("rPr", s)
        w("rFonts", r, ascii=face, hAnsi=face, eastAsia=face)
        if key in ("Title", "Heading1", "Heading2", "TableHeader"):
            w("b", r)
        w("sz", r, val=size)
    return sheet


def append_run(parent, text, bold=False, italic=False, code=False, link=False):
    if not text:
        return
    run = w("r", parent)
    if bold or italic or code or link:
        props = w("rPr", run)
        if code:
            w("rFonts", props, ascii="Consolas", hAnsi="Consolas")
        if bold:
            w("b", props)
        if italic:
            w("i", props)
        if link:
            w("color", props, val="155869")
            w("u", props, val="single")
    span = w("t", run)
    span.set(XML_SPACE, "preserve")
    span.text = text


def paragraph(parent, style, keep=False):
    p = w("p", parent)
    props = w("pPr", p)
    w("pStyle", props, val=style)
    if keep:
        w("keepNext", props)
    return p


def table_rows(lines):
    return [[x.strip() for x in line.strip("|").split("|")]
            for line in lines if not re.fullmatch(r"[\s|:\-]+", line)]


def add_rel(parent, key, kind, target, external=False):
    attrs = {"Id": key, "Type": kind, "Target": target}
    if external:
        attrs["TargetMode"] = "External"
    node("pr:Relationship", parent, **attrs)


class WordFile:
    def __init__(self, source, raster_dir):
        self.source = source
        self.raster_dir = raster_dir
        self.doc = w("document")
        self.body = w("body", self.doc)
        self.rels = node("pr:Relationships")
        add_rel(self.rels, "styles", DOC_REL+"styles", "styles.xml")
        add_rel(self.rels, "footer", DOC_REL+"footer", "footer1.xml")
        self.media = {}
        self.links = {}
        self.tables = []
        self.images = 0

    def rich(self, p, text, bold=False, italic=False):
        start = 0
        for match in INLINE.finditer(text):
            append_run(p, text[start:match.start()], bold, italic)
            b, i, code, label, target = match.groups()
            if target:
                if not re.match(r"https?://", target):
                    full_path = (self.source.parent / target).resolve().relative_to(ROOT)
                    target = GITHUB_FOLDER + full_path.as_posix()
                if target not in self.links:
                    rid = "link" + str(len(self.links)+1)
                    self.links[target] = rid
                    add_rel(self.rels, rid, DOC_REL+"hyperlink", target, external=True)
                hyperlink = node("w:hyperlink", p, **{"r:id": self.links[target]})
                append_run(hyperlink, label, bold, italic, link=True)
            elif b is not None or i is not None:
                self.rich(p, b if b is not None else i, bold or b is not None, italic or i is not None)
            else:
                append_run(p, code, bold, italic, code=True)
            start = match.end()
        append_run(p, text[start:], bold, italic)

    def table(self, rows):
        self.tables.append(rows)
        cols = len(rows[0])
        fractions = {2: (0.25, 0.75), 4: (0.37, 0.14, 0.23, 0.26),
                     5: (0.35, 0.11, 0.11, 0.11, 0.32)}[cols]
        widths = [round(WIDTH*x) for x in fractions]
        widths[-1] += WIDTH-sum(widths)
        tbl = w("tbl", self.body)
        prop = w("tblPr", tbl)
        w("tblW", prop, w=WIDTH, type="dxa")
        borders = w("tblBorders", prop)
        for edge in ("top", "bottom", "insideH"):
            w(edge, borders, val="single", sz=4, color="BBCBD0")
        w("tblLayout", prop, type="fixed")
        margins = w("tblCellMar", prop)
        for edge in ("top", "left", "bottom", "right"):
            w(edge, margins, w=65, type="dxa")
        grid = w("tblGrid", tbl)
        for width in widths:
            w("gridCol", grid, w=width)
        for index, row in enumerate(rows):
            if len(row) != cols:
                raise ValueError("Inconsistent table width")
            tr = w("tr", tbl)
            trpr = w("trPr", tr)
            w("cantSplit", trpr)
            if index == 0:
                w("tblHeader", trpr, val="true")
            for j, text in enumerate(row):
                tc = w("tc", tr)
                pr = w("tcPr", tc)
                w("tcW", pr, type="dxa", w=widths[j])
                if index == 0:
                    w("shd", pr, val="clear", fill="EDF4F4")
                p = paragraph(tc, "TableHeader" if index == 0 else "TableBody")
                if cols > 2 and j:
                    w("jc", p[0], val="right")
                self.rich(p, text)

    def image(self, path, alt):
        self.images += 1
        base = Path(path).stem
        svg = (self.source.parent / path).read_bytes()
        png = (self.raster_dir / (base + ".png")).read_bytes()
        if png[:8] != b"\x89PNG\r\n\x1a\n" or ET.fromstring(svg).tag.split("}")[-1] != "svg":
            raise ValueError("Unexpected figure format")
        width, height = struct.unpack(">II", png[16:24])
        cx = WIDTH * 635
        dims = {"cx": str(cx), "cy": str(round(cx*height/width))}
        for ext, content in (("png", png), ("svg", svg)):
            name = f"media/{base}.{ext}"
            self.media["word/" + name] = content
            add_rel(self.rels, "image"+str(self.images)+ext, DOC_REL+"image", name)
        drawing = w("drawing", w("r", paragraph(self.body, "Normal", keep=True)))
        inline = node("wp:inline", drawing, distT=0, distB=0, distL=0, distR=0)
        node("wp:extent", inline, **dims)
        node("wp:docPr", inline, id=self.images, name=base, descr=alt)
        lock = node("wp:cNvGraphicFramePr", inline)
        node("a:graphicFrameLocks", lock, noChangeAspect=1)
        pic = node("pic:pic", node("a:graphicData", node("a:graphic", inline), uri=NS["pic"]))
        nv = node("pic:nvPicPr", pic)
        node("pic:cNvPr", nv, id=self.images, name=base, descr=alt)
        node("pic:cNvPicPr", nv)
        fill = node("pic:blipFill", pic)
        blip = node("a:blip", fill, **{"r:embed":"image"+str(self.images)+"png"})
        ext = node("a:ext", node("a:extLst", blip), uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}")
        node("asvg:svgBlip", ext, **{"r:embed":"image"+str(self.images)+"svg"})
        node("a:fillRect", node("a:stretch", fill))
        sp = node("pic:spPr", pic)
        xfrm = node("a:xfrm", sp)
        node("a:off", xfrm, x=0, y=0)
        node("a:ext", xfrm, **dims)
        node("a:avLst", node("a:prstGeom", sp, prst="rect"))

    def build(self):
        lines = self.source.read_text().splitlines()
        i = 0
        refs = False
        while i < len(lines):
            line = lines[i].strip()
            i += 1
            if not line:
                continue
            if line.startswith("|"):
                rows = [line]
                while i<len(lines) and lines[i].lstrip().startswith("|"):
                    rows.append(lines[i].strip())
                    i += 1
                self.table(table_rows(rows))
                continue
            image = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", line)
            if image:
                self.image(image[2], image[1])
                continue
            head = re.fullmatch(r"(#{1,3})\s+(.+)", line)
            if head:
                style = {1:"Title", 2:"Heading1", 3:"Heading2"}[len(head[1])]
                self.rich(paragraph(self.body, style), head[2])
                refs = head[2] == "References"
                continue
            if line.startswith("- "):
                line = "•  " + line[2:]
            style = "Reference" if refs else "Normal"
            caption = line.startswith(("*Figure ", "**Table "))
            self.rich(paragraph(self.body, "Caption" if caption else style, keep=line.startswith("**Table ")), line)
        section = w("sectPr", self.body)
        node("w:footerReference", section, **{"w:type":"default","r:id":"footer"})
        w("pgSz", section, w=11907, h=16839)
        w("pgMar", section, top=1134, bottom=1134, left=1274, right=1273, header=567, footer=567)
        foot = w("ftr")
        p = paragraph(foot, "Normal")
        w("jc", p[0], val="right")
        field = w("fldSimple", p, instr=" PAGE ")
        append_run(field, "1")
        root_rels = node("pr:Relationships")
        add_rel(root_rels, "document", DOC_REL+"officeDocument", "word/document.xml")
        add_rel(root_rels, "core", "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties", "docProps/core.xml")
        ct = node("ct:Types")
        for ext, mime in [("rels","application/vnd.openxmlformats-package.relationships+xml"), ("xml","application/xml"),
                          ("png","image/png"), ("svg","image/svg+xml")]:
            node("ct:Default", ct, Extension=ext, ContentType=mime)
        for path, mime in [("document","document.main"), ("styles","styles"), ("footer1","footer")]:
            node("ct:Override", ct, PartName="/word/"+path+".xml",
                 ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml."+mime+"+xml")
        node("ct:Override", ct, PartName="/docProps/core.xml", ContentType="application/vnd.openxmlformats-package.core-properties+xml")
        core = node("cp:coreProperties")
        node("dc:title", core).text = lines[0].removeprefix("# ") if lines[0].startswith("# ") else self.source.stem
        parts = {"[Content_Types].xml":ct, "_rels/.rels":root_rels, "word/document.xml":self.doc,
                 "word/styles.xml":style_sheet(), "word/footer1.xml":foot,
                 "word/_rels/document.xml.rels":self.rels, "docProps/core.xml":core, **self.media}
        dest = self.source.with_suffix(".docx")
        zip_parts(dest, parts)
        with ZipFile(dest) as archive:
            assert archive.testzip() is None
            doc = ET.fromstring(archive.read("word/document.xml"))
            for name in archive.namelist():
                if name.endswith((".xml",".rels")):
                    ET.fromstring(archive.read(name))
            cells = [[["".join(tc.itertext()) for tc in tr.findall("w:tc", NS)]
                      for tr in t.findall("w:tr", NS)] for t in doc.findall(".//w:tbl", NS)]
            def plain(text):
                return INLINE.sub(lambda m: m[1] or m[2] or m[3] or m[4], text)
            expected_cells = [[[plain(text) for text in row] for row in table] for table in self.tables]
            assert cells == expected_cells
            assert len(cells)==len(self.tables) and len(doc.findall(".//wp:inline",NS))==self.images
            assert set(h.attrib[qualified("r:id")] for h in doc.findall(".//w:hyperlink",NS)) == set(self.links.values())
            if self.source.name == "Manuscript.md":
                assert len(cells) == 2 and self.images == 2
                assert len(self.links) >= 8
        print(f"{dest.relative_to(ROOT)}: {len(self.tables)} native tables, {self.images} figures, {len(self.links)} links")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raster-dir", type=Path, default=ROOT/"figures")
    parser.add_argument("--sources", nargs="+", type=Path,
                        default=[ROOT/"manuscript/Manuscript.md",ROOT/"COVER-LETTER.md",
                                 ROOT/"DECLARATION-TEMPLATES.md",ROOT/"Highlights.txt"])
    args = parser.parse_args()
    for source in args.sources:
        WordFile(source.resolve(), args.raster_dir.resolve()).build()


if __name__=="__main__":
    main()
