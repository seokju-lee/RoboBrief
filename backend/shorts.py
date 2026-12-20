"""Visual references and optional Free Tier speech for RoboBrief shorts.
Only coordinates are published for PDF figures. Audio is generated from public-paper summaries.
"""
import base64, io, os, re, subprocess, tempfile, wave
from pathlib import Path
import requests
import pymupdf as fitz

CAPTION = re.compile(r'^\s*(?:Fig(?:ure)?\.?|Table)\s*(\d+)\b', re.I)

def figure_refs(pdf):
    """Match caption to nearby raster/vector graphical regions, never page thumbnails."""
    if not pdf: return []
    out=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        for i,page in enumerate(doc):
            if i>=25: break
            w,h=page.rect.width,page.rect.height
            if not w or not h or page.rotation: continue
            blocks=page.get_text('blocks')
            # Visual regions from actual embedded images and clustered vector drawings.
            regions=[fitz.Rect(x['bbox']) for x in page.get_image_info()]
            try: regions+=list(page.cluster_drawings(x_tolerance=8,y_tolerance=8))
            except Exception: pass
            for b in blocks:
                if len(b)<7 or b[6]!=0: continue
                m=CAPTION.match(b[4]);
                if not m: continue
                caption=fitz.Rect(b[:4]); is_table=b[4].lstrip().lower().startswith('table')
                candidates=[]
                for r in regions:
                    if r.width<35 or r.height<12 or r.get_area()<w*h*.008 or r.get_area()>w*h*.52: continue
                    overlap=max(0,min(r.x1,caption.x1)-max(r.x0,caption.x0))
                    if overlap<.30*min(r.width,caption.width): continue
                    gap=(r.y0-caption.y1) if is_table else (caption.y0-r.y1)
                    if -10<=gap<=h*.22: candidates.append((gap,r))
                if not candidates: continue
                best=min(candidates,key=lambda a:max(0,a[0]))[1]
                # Merge other nearby graphical panels, but avoid surrounding body text.
                crop=fitz.Rect(best)
                for gap,r in candidates:
                    if abs(r.y1-best.y1)<h*.10 and abs(r.y0-best.y0)<h*.10: crop|=r
                crop=fitz.Rect(crop.x0-8,crop.y0-8,crop.x1+8,crop.y1+8)&page.rect
                if crop.get_area()>w*h*.55 or crop.height<25: continue
                label=('Table ' if is_table else 'Figure ')+m.group(1)
                if any(a['label']==label for a in out): continue
                out.append(dict(page=i,x=crop.x0/w,y=crop.y0/h,width=crop.width/w,height=crop.height/h,label=label))
                if len(out)>=20: return out
    return out

class SpeechLimit(Exception): pass

def make_audio(paper, root, api_key):
    """One expressive TTS request per paper; scene boundaries estimated on device."""
    if not re.fullmatch(r'\d{4}\.\d{4,5}',paper['id']): return None
    segments=paper['analysis']['segments']
    text='\n\n'.join(s['narration'] for s in segments)
    if not text.strip(): return None
    content=[{'type':'text','text':text,'annotations':[{'type':'speech_metadata','style':
        'Engaging Korean science short-video presenter, natural Seoul Korean, playful curiosity in the hook, conversational and upbeat, varied pitch and emphasis, crisp short pauses between paragraphs, never shout, accurately pronounce technical terms'}]}]
    payload={'model':os.getenv('GEMINI_TTS_MODEL','gemini-3.8-flash-tts'),
             'input':[{'type':'user_input','content':content}], 'store':False,
             'response_format':{'type':'audio'},
             'generation_config':{'speech_config':[{'voice':'Puck'}]}}
    r=requests.post('https://generativelanguage.googleapis.com/v1beta/interactions',
        headers={'x-goog-api-key':api_key},json=payload,timeout=(10,90))
    if r.status_code in (402,403,429): raise SpeechLimit(str(r.status_code))
    if not r.ok: raise RuntimeError('TTS HTTP '+str(r.status_code))
    chunks=[c for step in r.json().get('steps',[]) if step.get('type')=='model_output'
            for c in step.get('content',[]) if c.get('type')=='audio' and c.get('data')]
    if not chunks: raise ValueError('No audio in TTS response')
    data=base64.b64decode(chunks[-1]['data'],validate=True)
    if len(data)>20_000_000 or not data.startswith(b'RIFF'): raise ValueError('Invalid WAV')
    with wave.open(io.BytesIO(data),'rb') as wav:
        duration=wav.getnframes()/wav.getframerate()
    if not 3<=duration<=180: raise ValueError('Unexpected speech duration')
    path=Path(root)/'docs'/'audio'; path.mkdir(parents=True,exist_ok=True)
    target=path/(paper['id']+'.m4a')
    with tempfile.TemporaryDirectory() as td:
        inp=Path(td)/'speech.wav'; inp.write_bytes(data)
        output=path/(paper['id']+'.tmp.m4a')
        try:
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(inp),'-af','loudnorm=I=-16:LRA=9:TP=-1.5','-c:a','aac','-b:a','64k',str(output)],check=True,timeout=45)
            output.replace(target)
        finally: output.unlink(missing_ok=True)
    return 'audio/'+target.name
