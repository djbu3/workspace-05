"""Run one frozen local NLI model in paired information conditions. Network-free inference."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import time

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from fetch_model import REV, verified

ROOT=Path(__file__).resolve().parents[1]
HYPOTHESES=("The reviewer is assessing a specific engineering property of this change.",
            "The reviewer is only acknowledging, coordinating, or asking a general question.")
ARMS=("text","context","shuffled","commit")
class Scorer:
    def __init__(self,folder):
        if not verified(folder):raise ValueError("Install the pinned model assets before offline scoring")
        self.tok=Tokenizer.from_file(str(folder/"tokenizer.json"))
        options=ort.SessionOptions();options.intra_op_num_threads=3;options.inter_op_num_threads=1
        options.log_severity_level=3
        self.model=ort.InferenceSession(str(folder/"onnx/model_quantized.onnx"),options,providers=["CPUExecutionProvider"])
        assert {i.name for i in self.model.get_inputs()}=={"input_ids","attention_mask"}
        labels=json.loads((folder/"config.json").read_text())["label2id"]
        self.entail=labels["entailment"]
        self.cls=self.tok.token_to_id("[CLS]");self.sep=self.tok.token_to_id("[SEP]");self.pad=self.tok.token_to_id("[PAD]")
        self.hyp=[self.ids(h) for h in HYPOTHESES]
    def ids(self,text):
        return self.tok.encode(text,add_special_tokens=False).ids
    def premise(self,target,blocks):
        # Reserve identical target capacity in every arm. Split snippet, PR, discussion and commit budgets
        # so a long description cannot silently displace the attributed review action.
        target_ids=self.ids("Reviewer's own words: "+target)
        if len(target_ids)>96:target_ids=target_ids[:64]+target_ids[-32:]
        past=[]
        for label,content in blocks[:4]:
            past+=self.ids("Background ("+label+"): "+content)[:28]
        return target_ids+past
    def run(self,premises):
        # Batch an action's opposing hypotheses together. Fixed padding and batch of two keep
        # dynamic quantization independent of other cases and of the order of information arms.
        out=[]
        for ids in premises:
            rows=[[self.cls]+ids+[self.sep]+h+[self.sep] for h in self.hyp]
            width=max(map(len,rows))
            data=np.full((2,width),self.pad,dtype=np.int64);mask=np.zeros_like(data)
            for i,row in enumerate(rows):data[i,:len(row)]=row;mask[i,:len(row)]=1
            logits=self.model.run(None,{"input_ids":data,"attention_mask":mask})[0]
            delta=float(logits[0,self.entail]-logits[1,self.entail])
            out.append(1/(1+math.exp(-max(-80,min(80,delta)))))
        return out
def synthetic():
    out=[]
    for s in json.loads((ROOT/"materials/calibration.json").read_text()):
        blocks=[("earlier PR discussion",s["context"])] if s["context"] else []
        out.append(dict(case=s["case"],target=s["target"],blocks=blocks,swapped=[],strict=[],intended=s["intended"],
                       swap_available=False,m1="",m2=""))
    return out
def score_cases(scorer,items):
    cache={};rows=[]
    for item in items:
        inputs=[[],item["blocks"],item["swapped"],item["strict"]]
        row={k:item[k] for k in ("case","m1","m2","swap_available")}
        row["has_context"]=bool(item["blocks"])
        for name,blocks in zip(ARMS,inputs):
            if name=="shuffled" and item["blocks"] and not item["swap_available"]:
                row[name]="";continue
            ids=tuple(scorer.premise(item["target"],blocks))
            if ids not in cache:cache[ids]=scorer.run([list(ids)])[0]
            row[name]=cache[ids]
        if "intended" in item:row["intended"]=item["intended"]
        rows.append(row)
    return rows
def save(path,rows,private=False):
    dest=path.with_suffix(".part")
    if private and path.resolve().is_relative_to(ROOT.parent):raise ValueError("Case predictions belong in private storage")
    with os.fdopen(os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600 if private else 0o644),"w") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");writer.writeheader();writer.writerows(rows)
    dest.replace(path)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("model",type=Path);p.add_argument("--private",type=Path)
    args=p.parse_args()
    lock=json.loads((ROOT/"benchmark-lock.json").read_text())
    for name,digest in lock["sha256"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise ValueError("Locked method changed: "+name)
    scorer=Scorer(args.model)
    if args.private:
        if args.private.resolve().is_relative_to(ROOT.parent):raise ValueError("Use a private storage directory")
        for label in ("pilot","evaluation"):
            start=time.monotonic();items=json.loads((args.private/(label+"-inputs.json")).read_text())
            if len(items)!={"pilot":24,"evaluation":497}[label]:raise ValueError("Unexpected case count")
            scored=score_cases(scorer,items);save(args.private/(label+"-predictions.csv"),scored,True)
            print(label,len(scored),"offline predictions completed in",round(time.monotonic()-start,1),"seconds",flush=True)
    else:
        save(ROOT/"tables/synthetic-model-check.csv",score_cases(scorer,synthetic()))
        print("Synthetic controls scored with",REV)
