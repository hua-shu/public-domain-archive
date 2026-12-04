"""Sheet of live pages in given ranges.  python3 -I range_sheet.py out.jpg item_vol:from-to [...]  (labels: letter+sp)"""
import json, glob, sys, string
from pathlib import Path
from PIL import Image, ImageDraw
S=Path(__file__).parent
T=Path('/private/tmp/claude-501/-Users-huashu-Documents-Personal-portfolio/638988f8-eb98-4fbf-9f8a-7471d9c6873b/scratchpad/loc_thumbs200')
if not T.exists(): T=S/'loc_thumbs200'
gone=set()
for f in glob.glob(str(S/'deleted_*.json')): gone|=set(json.load(open(f)))
books=json.load(open(S/'loc_live_ids.json')); sel=[]
for n,arg in enumerate(sys.argv[2:]):
    key,rng=arg.split(':'); a,b=map(int,rng.split('-')); item,vol=key.rsplit('_',1)
    ids=sorted([i for i in books[f'loc:type/{item}/{vol}'] if i not in gone and a<=int(i.rsplit('/',1)[1])<=b],key=lambda i:int(i.rsplit('/',1)[1]))
    print(string.ascii_uppercase[n],arg,len(ids)); sel+=[(string.ascii_uppercase[n],i) for i in ids]
W,H,cols=64,84,20
im=Image.new('RGB',(cols*W,((len(sel)+cols-1)//cols)*(H+11)),'white'); d=ImageDraw.Draw(im)
for k,(l,i) in enumerate(sel):
    f=T/(i.replace(':','_').replace('/','_')+'.jpg'); x,y=(k%cols)*W,(k//cols)*(H+11)
    if f.exists(): t=Image.open(f); t.thumbnail((W-3,H-3)); im.paste(t,(x+1,y))
    d.text((x+1,y+H-1),l+i.rsplit('/',1)[1],fill='red')
im.save(S/sys.argv[1],quality=72); print('pages',len(sel))
