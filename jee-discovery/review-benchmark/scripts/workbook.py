"""Create and read an entirely offline two-sheet annotation workbook."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import random
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.hyperlink import Hyperlink
from openpyxl.utils import get_column_letter

ROOT=Path(__file__).resolve().parents[1]
FIELDS=["case","detection","adequacy","support","correctness","seconds","note"]
OPTIONS={"detection":["yes","no","U"],"adequacy":["sufficient","partial","insufficient"],
         "support":["target","discussion","description","snippet","commit","none","unclear"],
         "correctness":["correct","partly","incorrect","U","NA"]}
HELP=[
    "Read the target first. Follow its case link to the earlier available text. Return to Ratings to enter your own answers.",
    "Detection: yes = a specific engineering appraisal, diagnosis or criterion can be attributed to this reviewer. A wrong claim can still be yes.",
    "No = an intelligible message with no such appraisal (including bare social assent). U = available evidence cannot decide.",
    "Adequacy concerns detection. Record sufficient, partial or insufficient. Missing versioned code may separately make correctness unknown.",
    "Support: record the most important evidence that was needed. Select target if the review alone suffices. The prior speaker's reasoning does not count as the target's.",
    "Correctness: correct, partly, incorrect, U when unresolved, or NA for no assessable technical claim. A committee decision or agreement is not a correctness criterion.",
    "Time each case with a stopwatch. Enter active seconds including reading and coding, excluding interruptions. Leave unfinished rows empty.",
    "Never search for the person or change. Do not copy archive text into notes. Save your assigned workbook separately. Do not discuss scored cases before lock.",
]
def text_cell(sheet,row,col,value):
    cell=sheet.cell(row,col);cell.value=re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F]","",str(value))
    cell.data_type="s";cell.alignment=Alignment(wrap_text=True,vertical="top");return cell
def header(sheet,n):
    for c in sheet[1][:n]:
        c.font=Font(color="FFFFFF",bold=True);c.fill=PatternFill("solid",fgColor="164F58")
    sheet.sheet_view.showGridLines=False
def build(cases,path):
    if path.exists():raise FileExistsError("Choose a new path to preserve existing ratings")
    wb=Workbook();ws=wb.active;ws.title="Ratings";cs=wb.create_sheet("Cases");guide=wb.create_sheet("Instructions")
    ws.append(FIELDS);cs.append(["Case","Speaker or source","Record"]);guide.append(["Independent engineering review instructions"])
    for i,s in enumerate(HELP,2):text_cell(guide,i,1,s);guide.row_dimensions[i].height=44
    guide.column_dimensions["A"].width=100
    for sheet,n in [(ws,len(FIELDS)),(cs,3),(guide,1)]:header(sheet,n)
    ws.freeze_panes="B2";cs.freeze_panes="C2";ws.auto_filter.ref=f"A1:G{1+len(cases)}"
    for i,width in enumerate([24,16,16,18,16,14,50],1):ws.column_dimensions[get_column_letter(i)].width=width
    for c,width in zip("ABC",[24,32,100]):cs.column_dimensions[c].width=width
    for i,case in enumerate(cases,2):
        first=cs.max_row+1;token=case["case"];wc=text_cell(ws,i,1,token);wc.hyperlink=Hyperlink(ref=wc.coordinate,location=f"'Cases'!A{first}")
        wc.font=Font(color="046774",underline="single")
        parts=[("Reviewer's own action ("+case["channel"]+")",case["target"] or "[empty body]")]+list(case["blocks"])
        if not case["blocks"]:parts.append(("Earlier context","[no usable earlier excerpt]"))
        for label,value in parts:
            # Keep total cell size and visible row height manageable, including long code lines.
            lines=str(value).splitlines() or [""]
            pieces=[]
            for line in lines:pieces.extend(line[j:j+520] for j in range(0,max(1,len(line)),520))
            for j in range(0,len(pieces),4):
                text="\n".join(pieces[j:j+4]);idx=cs.max_row+1
                back=text_cell(cs,idx,1,token);back.hyperlink=Hyperlink(ref=back.coordinate,location=f"'Ratings'!A{i}")
                text_cell(cs,idx,2,label);text_cell(cs,idx,3,text)
                cs.row_dimensions[idx].height=min(390,18+16*sum(max(1,(len(line)+88)//89) for line in pieces[j:j+4]))
        ws.row_dimensions[i].height=30
    for field,values in OPTIONS.items():
        col=get_column_letter(FIELDS.index(field)+1)
        dv=DataValidation(type="list",formula1='"'+",".join(values)+'"',allow_blank=True,showErrorMessage=True)
        dv.error="Select a listed code.";ws.add_data_validation(dv);dv.add(f"{col}2:{col}{len(cases)+1}")
    dv=DataValidation(type="whole",operator="between",formula1="1",formula2="86400",allow_blank=True,showErrorMessage=True)
    ws.add_data_validation(dv);dv.add(f"F2:F{len(cases)+1}")
    wb.save(path)
def extract(path,output):
    if output.exists():raise FileExistsError("Use a new output path")
    sheet=load_workbook(path,read_only=True,data_only=False)["Ratings"]
    rows=list(sheet.values)
    if list(rows[0])!=FIELDS:raise ValueError("The rating columns changed")
    with output.open("x",newline="") as file:
        writer=csv.writer(file,lineterminator="\n");writer.writerows(rows)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_subparsers(dest="mode",required=True)
    for mode in ["pilot","evaluation"]:
        create=modes.add_parser(mode);create.add_argument("directory",type=Path)
    export=modes.add_parser("export");export.add_argument("workbook",type=Path);export.add_argument("output",type=Path)
    demo=modes.add_parser("demo");demo.add_argument("output",type=Path)
    a=p.parse_args();os.umask(0o077)
    if a.mode=="export":
        if a.output.resolve().is_relative_to(ROOT.parent):raise ValueError("Export responses to private storage")
        extract(a.workbook,a.output)
    elif a.mode=="demo":
        data=json.loads((ROOT/"materials/calibration.json").read_text())
        build([dict(case=s["case"],channel="synthetic",target=s["target"],blocks=[("Invented context",s["context"])] if s["context"] else []) for s in data],a.output)
    else:
        if a.directory.resolve().is_relative_to(ROOT.parent):raise ValueError("Use private storage")
        for i in [1,2]:
            if a.mode=="pilot":
                cases=json.loads((a.directory/f"pilot-rater-{i}.json").read_text())
            else:
                records=json.loads((a.directory/"evaluation-inputs.json").read_text())
                if len(records)!=497:raise ValueError("Expected the frozen probability sample")
                cases=[{k:r[k] for k in ("case","channel","target","blocks")} for r in records]
                random.Random(597013+i).shuffle(cases)
            build(cases,a.directory/f"{a.mode}-rater-{i}.xlsx")
