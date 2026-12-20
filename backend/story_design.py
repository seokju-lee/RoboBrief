"""Source-grounded editorial cards and declarative spatial illustrations.
No model-generated code or fabricated experimental values.
"""
import math,re,unicodedata
from PIL import ImageDraw
METRIC={'type':'object','properties':{'title':{'type':'string'},'quote':{'type':'string'},'source':{'type':'string'},'items':{'type':'array','items':{'type':'object','properties':{'label':{'type':'string'},'value':{'type':'string'}},'required':['label','value']}}},'required':['title','quote','source','items']}
SPATIAL={'type':'object','properties':{'kind':{'type':'string','enum':['jointchain','pointcloud','network']},'points':{'type':'array','items':{'type':'array','items':{'type':'number'}}},'target':{'type':'array','items':{'type':'array','items':{'type':'number'}}},'links':{'type':'array','items':{'type':'array','items':{'type':'integer'}}},'groups':{'type':'array','items':{'type':'integer'}},'label':{'type':'string'}},'required':['kind','points','label']}
STORY_PROMPT='''Design all cuts as one continuous visual story, not unrelated slides. Preserve the same subject, geometry, position and accent color across adjacent cuts whenever the explanation continues. Start with a concrete task or failure, then show how its representation transforms into the proposed method, then results and limits. Minimal near-black stage, restrained highlights, strong focal point, no decorative grids or fake UI. Optional spatial object uses 3D normalized coordinates [-1,1] for each axis (x right, y up, z depth), 3–48 points, optional target positions of equal length for a meaningful continuous transformation, links as zero-based point-index pairs, optional integer groups 0–3 for colors. jointchain is an illustrative robot joint/link geometry, not a URDF or simulation; network depicts actual conceptual connectivity; pointcloud depicts qualitative latent grouping, never measured embeddings. Use only when relevant. Use at most one spatial object in a scene and position other 2D labels around it. Optional metric card ONLY for reported quantitative results: quote a contiguous verbatim passage from PDF or abstract (include the actual values and their conditions), provide source page/table/section and 1–3 label/value pairs with exact value strings including units, no derived values. No metric if evidence is unavailable, do not create an illustrative bar chart that could look like measured data. For experiments prefer relevant source footage or exact figure, for methods show an actual mechanism or data transformation.'''
def _norm(s):return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',s)).strip().casefold()
def verified_metric(raw,source_text):
    if not isinstance(raw,dict):return None
    quote=raw.get('quote'); title=raw.get('title'); source=raw.get('source'); items=raw.get('items')
    if not all(isinstance(x,str) and x.strip() for x in (quote,title,source)) or not 20<=len(quote)<=900 or len(title)>70 or len(source)>80:return None
    q=_norm(quote)
    if q not in _norm(source_text):return None
    if not isinstance(items,list) or not 1<=len(items)<=3:return None
    clean=[]
    for item in items:
        if not isinstance(item,dict):return None
        label=item.get('label');value=item.get('value')
        if not isinstance(label,str) or not 1<=len(label)<=50 or not isinstance(value,str) or not re.fullmatch(r'[-+−]?\d+(?:[.,]\d+)?\s*(?:%|°|[A-Za-zµμ²³/·^0-9 -]{0,14})',value):return None
        if not re.search(r'(?<![\d.])'+re.escape(_norm(value))+r'(?![\d.])',q):return None
        clean.append({'label':label,'value':value})
    return {'title':title,'source':source,'quote':quote,'items':clean}
def validate_spatial(raw):
    if not isinstance(raw,dict) or raw.get('kind') not in ('jointchain','pointcloud','network'):raise ValueError('Invalid spatial object')
    def points(p):
        if not isinstance(p,list) or not 3<=len(p)<=48:raise ValueError('Invalid spatial point count')
        if any(not isinstance(v,list) or len(v)!=3 or any(type(c) not in (int,float) or not math.isfinite(c) or abs(c)>1 for c in v) for v in p):raise ValueError('Invalid spatial coordinates')
        return p
    p=points(raw.get('points'));target=points(raw.get('target',p));links=raw.get('links',[]);groups=raw.get('groups',[0]*len(p));label=raw.get('label')
    if len(target)!=len(p) or not isinstance(label,str) or not 1<=len(label)<=60:raise ValueError('Invalid spatial target or label')
    if not isinstance(links,list) or len(links)>100 or any(not isinstance(x,list) or len(x)!=2 or any(type(i)!=int or not 0<=i<len(p) for i in x) or x[0]==x[1] for x in links):raise ValueError('Invalid spatial links')
    if raw['kind'] in ('jointchain','network') and not links:raise ValueError('Missing spatial connections')
    if not isinstance(groups,list) or len(groups)!=len(p) or any(type(i)!=int or not 0<=i<=3 for i in groups):raise ValueError('Invalid spatial groups')
    return dict(kind=raw['kind'],points=p,target=target,links=links,groups=groups,label=label)
def spatial_panel(draw,plan,progress,font,wrap):
    """Perspective projection of explicit 3D points and links, with shading. Not physics."""
    q=progress*progress*(3-2*progress);theta=-.40+.32*q;c,s=math.cos(theta),math.sin(theta)
    pts=[]
    for a,b in zip(plan['points'],plan['target']):
        x,y,z=[i+(j-i)*q for i,j in zip(a,b)]; xx=c*x+s*z;zz=-s*x+c*z;depth=3.8-zz;scale=3.8/depth
        pts.append((270+xx*174*scale,480-y*150*scale+zz*32,zz,scale))
    colors=[(230,235,244),(89,175,255),(250,102,105),(255,201,82)]
    for i,j in sorted(plan['links'],key=lambda e:(pts[e[0]][2]+pts[e[1]][2])/2):
        a,b=pts[i],pts[j];xy=[a[:2],b[:2]];w=round((13 if plan['kind']=='jointchain' else 2)*(a[3]+b[3])/2)
        draw.line(xy,fill=(38,43,52),width=w+6);draw.line(xy,fill=(162,174,188) if plan['kind']=='jointchain' else (57,83,112),width=max(1,w))
        if plan['kind']=='jointchain':draw.line([(x-2,y-2) for x,y in xy],fill=(242,245,249),width=max(2,w//3))
    for i in sorted(range(len(pts)),key=lambda i:pts[i][2]):
        x,y,z,k=pts[i];r=max(4,int((12 if plan['kind']=='jointchain' else 6 if plan['kind']=='network' else 8)*k));col=colors[plan['groups'][i]]
        draw.ellipse((x-r,y-r,x+r,y+r),fill=tuple(int(v*.52) for v in col))
        draw.ellipse((x-r*.85,y-r*.85,x+r*.62,y+r*.62),fill=col)
        draw.ellipse((x-r*.55,y-r*.55,x-r*.1,y-r*.1),fill=tuple(min(255,v+42) for v in col))
    f=font(18,True);draw.text((270,680),plan['label'],font=f,fill=(208,215,226),anchor='mm')
def metric_panel(draw,metric,progress,font,wrap):
    gold=(255,206,62);white=(241,242,246);muted=(167,174,183)
    for i,line in enumerate(wrap(draw,metric['title'],font(26,True),470)[:2]):draw.text((270,280+i*32),line,font=font(26,True),fill=white,anchor='mt')
    items=metric['items'];start=395 if len(items)==1 else 355
    for i,item in enumerate(items):
        q=max(0,min(1,(progress-i*.12)/.20));q=q*q*(3-2*q);y=start+i*(112 if len(items)==3 else 145)
        col=gold if i==len(items)-1 else white
        label=item['label'];lf=font(22,True)
        while draw.textlength(label,font=lf)>450 and lf.size>12:lf=font(lf.size-1,True)
        draw.text((45,y+int(12*(1-q))),label,font=lf,fill=muted)
        vf=font(51 if len(items)>1 else 75,True)
        while draw.textlength(item['value'],font=vf)>450 and vf.size>20:vf=font(vf.size-1,True)
        draw.text((45,y+32+int(12*(1-q))),item['value'],font=vf,fill=tuple(int(x*(.3+.7*q)) for x in col))
    draw.text((270,688),metric['source'][:65],font=font(15),fill=muted,anchor='mm')
