"""Find both menu labels and measure the actual selected marker on the recorded screen."""
from pathlib import Path
import re,sys,subprocess,csv,io
import numpy as np
from PIL import Image
out=Path(sys.argv[1])
for selected in (0,1):
    img=out/('desktop-'+str(selected)+'.png')
    rows=list(csv.DictReader(io.StringIO(subprocess.check_output(['tesseract',str(img),'stdout','--psm','11','tsv'],text=True,stderr=subprocess.DEVNULL)),delimiter='\t'))
    def boxes(needles):
        return [(int(r['left']),int(r['top']),int(r['width']),int(r['height'])) for r in rows if any(n in re.sub('[^a-z0-9]','',r['text'].casefold()) for n in needles)]
    first=boxes(('dreamhildstandard','hildstandard'));second=boxes(('qaprompt','qapromp','aprompt'))
    pairs=[(a,b) for a in first for b in second if abs(a[0]-b[0])<42 and 8<=b[1]-a[1]<=58]
    assert pairs,[(r['text'],r['left'],r['top']) for r in rows if r['text'].strip()]
    a,b=min(pairs,key=lambda p:abs(p[0][0]-p[1][0]));pic=Image.open(img).convert('RGB')
    counts=[]
    for index,(x,y,w,h) in enumerate([a,b]):
        x=max(a[0],b[0])
        if abs(a[1]-b[1])<20 and index==1:y=a[1]+22
        roi=np.array(pic.crop((max(0,x-45),y-3,x-1,y+h+3)),dtype='int16')
        counts.append(int((np.abs(roi-[198,169,94]).max(axis=2)<=12).sum()))
    assert counts[selected]>=3 and counts[1-selected]<3,(selected,counts,a,b)
    pic.crop((max(0,min(a[0],b[0])-45),max(0,a[1]-12),min(pic.width,max(a[0]+a[2],b[0]+b[2])+60),min(pic.height,b[1]+b[3]+30))).save(out/('systemprompt-'+str(selected)+'.png'))
    print('SYSTEM_PROMPT_VERIFIED',selected,counts,flush=True)
