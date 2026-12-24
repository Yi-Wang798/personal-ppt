"""Local review protocol v1. Machine findings never approve deliverables."""
import argparse,hashlib,json,sys
from pathlib import Path
def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def open_run(description,extra):
    p=argparse.ArgumentParser(description=description)
    p.add_argument('source',type=Path)
    p.add_argument('out',type=Path,help='new local review directory')
    extra(p)
    a=p.parse_args()
    a.source=a.source.resolve(strict=True)
    a.out=a.out.resolve()
    a.out.mkdir(parents=True,exist_ok=False)
    a.signature=digest(a.source)
    return a
def finish(a,data,brief,errors=()):
    if digest(a.source)!=a.signature:raise RuntimeError('Input changed during review')
    r=dict(protocol=1,source=str(a.source),sha256=a.signature,review='pending',errors=list(errors),data=data)
    report=a.out/'review.json'
    report.write_text(json.dumps(r,ensure_ascii=False,indent=1,allow_nan=False),encoding='utf8')
    print(json.dumps(dict(report=str(report),errors=len(errors),first=list(errors[:3]),**brief),ensure_ascii=False,separators=(',',':')))
    if errors:sys.exit(2)
