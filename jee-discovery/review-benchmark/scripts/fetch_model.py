"""Download only the three pinned public model assets. Accepts no research inputs."""
import argparse
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen

REV="2a4f614a701367a02d51389039afc998faeda637"
MODEL="Xenova/nli-deberta-v3-xsmall"
ASSETS={
    "config.json":(1038,"9c906659502692f9b18a53be54b020bb91148c6a"),
    "tokenizer.json":(8656551,"9bbea7ec181466567dc3d7dfd8bc69fd537c3f7c"),
    "onnx/model_quantized.onnx":(87246587,"3fac2500c45c75af42c7711de0d1b93d59577456100208be0dc1f9e8811946b6"),
}

def verified(folder):
    for name,(size,digest) in ASSETS.items():
        p=folder/name
        if not p.is_file() or p.stat().st_size!=size:return False
        if len(digest)==40:
            data=p.read_bytes()
            actual=hashlib.sha1(b"blob "+str(size).encode()+b"\0"+data).hexdigest()
        else:
            with p.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
        if actual!=digest:return False
    return True

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("model_directory",type=Path);folder=parser.parse_args().model_directory
    if not verified(folder):
        for name,(size,_) in ASSETS.items():
            dest=folder/name;dest.parent.mkdir(parents=True,exist_ok=True);temp=dest.with_suffix(".partial")
            req=Request(f"https://huggingface.co/{MODEL}/resolve/{REV}/{name}?download=true",headers={"User-Agent":"offline-benchmark-assets"})
            with urlopen(req,timeout=90) as response,temp.open("wb") as writer:
                while block:=response.read(1048576):writer.write(block)
            if temp.stat().st_size!=size:raise ValueError("Incomplete public model asset: "+name)
            temp.replace(dest)
    if not verified(folder):raise ValueError("Model digest mismatch")
    print("Verified three assets at",REV)
