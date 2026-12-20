"""Visual references and optional Free Tier speech for RoboBrief shorts.
Only coordinates are published for PDF figures. Audio is generated from public-paper summaries.
"""
import base64, io, os, re, subprocess, tempfile, wave
from pathlib import Path
import requests
import pymupdf as fitz

CAPTION = re.compile(r'^\s*(?:Fig(?:ure)?\.?|Table)\s*(\d+)\b', re.I)

def figure_refs(pdf):
    if not pdf: return []
    out=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        for i,page in enumerate(doc):
            if i>=25: break
            w,h=page.rect.width,page.rect.height
            if not w or not h or page.rotation: continue
            blocks=page.get_text('blocks')
            for b in blocks:
                if len(b)<7 or b[6]!=0: continue
                m=CAPTION.match(b[4])
                if not m: continue
                x0,y0,x1,y1=b[:4]
                # Crop around the figure caption; this is a heuristic region, not segmentation.
                # Table captions are often above the table; figure captions usually below.
                is_table=b[4].lstrip().lower().startswith('table')
                if x1-x0>0.58*w: left,right=0,w
                elif x0>w*0.47: left,right=w*0.48,w
                elif x1<w*0.57: left,right=0,w*0.54
                else: left,right=0,w
                if is_table: top,bottom=max(0,y0-8),min(h,y1+0.36*h)
                else: top,bottom=max(0,y0-0.34*h),min(h,y1+10)
                if bottom-top<0.12*h: continue
                label=('Table ' if is_table else 'Figure ')+m.group(1)
                if any(a['label']==label for a in out): continue
                out.append(dict(page=i,x=left/w,y=top/h,width=(right-left)/w,height=(bottom-top)/h,label=label))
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
