"""Index in presentation order, following layout/master/media dependencies."""
from local_review import *
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from posixpath import dirname,basename,join,normpath
from urllib.parse import unquote
def inspect(path):
    with ZipFile(path) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError('Duplicate parts')
        names=set(z.namelist())
        hashes={}
        links={}
        def deps(part):
            if part in links:return links[part]
            rel=join(dirname(part),'_rels',basename(part)+'.rels')
            items={}
            if rel in names:
                for e in ET.fromstring(z.read(rel)):
                    if e.get('TargetMode')=='External':continue
                    target=unquote(e.attrib['Target'].split('#')[0])
                    items[e.attrib['Id']]=normpath(join(dirname(part),target)).lstrip('/')
                items['$rels']=rel
            links[part]=items
            return items
        def fingerprint(parts):
            seen=set()
            while parts:
                p=parts.pop()
                if p in seen:continue
                seen.add(p)
                if p not in hashes:hashes[p]=hashlib.sha256(z.read(p)).hexdigest()
                parts.extend(deps(p).values())
            return hashlib.sha256(json.dumps(sorted((p,hashes[p]) for p in seen)).encode()).hexdigest()
        main='ppt/presentation.xml'
        root=ET.fromstring(z.read(main))
        size=root.find('{*}sldSz')
        w,h=(int(size.get(k)) for k in ('cx','cy'))
        order=root.find('{*}sldIdLst')
        rels=deps(main)
        pages=[]
        shared=[p for k,p in rels.items() if k!='$rels' and not p.startswith(('ppt/slides/','ppt/slideMasters/','ppt/notesMasters/'))]
        for i,item in enumerate(order,1):
            rid=next(v for k,v in item.attrib.items() if k.endswith('}id'))
            part=rels[rid]
            slide=ET.fromstring(z.read(part))
            flags=[]
            for node in slide.findall('./{*}cSld/{*}spTree/*'):
                xf=node.find('./{*}spPr/{*}xfrm')
                if xf is None:xf=node.find('./{*}xfrm')
                if xf is None:xf=node.find('./{*}grpSpPr/{*}xfrm')
                if xf is None:continue
                off,ext=xf.find('{*}off'),xf.find('{*}ext')
                if off is None or ext is None:continue
                x,y=int(off.get('x')),int(off.get('y'))
                if x<0 or y<0 or x+int(ext.get('cx'))>w or y+int(ext.get('cy'))>h:
                    nv=node.find('.//{*}cNvPr')
                    flags.append(nv.get('name') if nv is not None else 'unnamed')
            pages.append(dict(page=i,part=part,id=item.get('id'),fingerprint=fingerprint([part,*shared]),
                       bounds_candidates=flags,pictures=len(slide.findall('.//{*}pic')),runs=len(slide.findall('.//{*}t'))))
        if not pages:raise ValueError('Empty presentation')
        return dict(size=[w,h],pages=pages,defaults=hashlib.sha256(z.read(main)).hexdigest())
def options(p):
    p.add_argument('--before',type=Path)
    p.add_argument('--only',help='allowed changed page numbers, comma separated')
a=open_run(__doc__,options)
cur=inspect(a.source)
old=inspect(a.before) if a.before else None
before=old['pages'] if old else []
now=cur['pages']
changed=[i+1 for i in range(max(len(before),len(now))) if i>=len(now) or i>=len(before) or old['defaults']!=cur['defaults'] or before[i]!=now[i]]
suspects=[p['page'] for p in now if p['bounds_candidates']]
errors=[]
if a.only:
    if not old:raise ValueError('--only needs --before')
    errors=['outside scope: page '+str(i) for i in changed if i not in set(map(int,a.only.split(',')))]
cur.update(changed=changed,baseline=digest(a.before) if old else None)
finish(a,cur,dict(pages=len(now),changedCount=len(changed),changed=changed[:25],bounds=suspects[:15],boundsCount=len(suspects)),errors)
