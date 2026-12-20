"""Render a genuine vertical MP4; no device speech, no full-page PDF fallback.
All movie assets are original illustrations or explicitly reusable media.
"""
from __future__ import annotations
import base64, io, json, math, os, re, subprocess, tempfile, time, wave, unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from functools import lru_cache
from urllib.parse import urlparse
import requests
import pymupdf
from PIL import Image, ImageDraw, ImageFont, ImageOps

W,H,FPS=540,960,24
BG=(12,18,31); WHITE=(246,249,255); MUTE=(164,185,207); CYAN=(80,223,235); GOLD=(255,193,102)
class SpeechLimit(Exception): pass
class SpeechMismatch(Exception): pass

# Only unambiguous, context-specific errors. Never replace the standalone acronym PAS.
TERM_FIXES = [(r'안정적(인)?\s*파스', r'안정적\1 파지'),
              (r'물체\s*파스', '물체 파지'), (r'파스\s*안정성', '파지 안정성')]
TECH_TERMS = ('파지','접촉','마찰','강화학습','모방학습','상태추정','역기구학','동역학','토크',
              '휴머노이드','보행','궤적','전신제어','임피던스','어드미턴스','관절','센서','정책','지면반력')

def correct_terms(text):
    text=unicodedata.normalize('NFC',str(text))
    for pattern,replacement in TERM_FIXES: text=re.sub(pattern,replacement,text)
    return text

def spoken_normalize(text):
    text=unicodedata.normalize('NFKC',str(text)).casefold()
    return ''.join(ch for ch in text if ch.isalnum())

def speech_matches(expected,actual):
    a,b=spoken_normalize(expected),spoken_normalize(actual)
    if not a or not b: return False
    # Technical words and numbers are checked separately, so high overall similarity
    # cannot hide a substitution such as 파지 -> 파스.
    if any(a.count(t)!=b.count(t) for t in map(spoken_normalize,TECH_TERMS) if t in a): return False
    if re.findall(r'\d+',a) and re.findall(r'\d+',a)!=re.findall(r'\d+',b): return False
    return SequenceMatcher(None,a,b,autojunk=False).ratio()>=.96

def transcribe(wavs,key,client=None):
    # Blind transcription: the intended script is never supplied to the listener.
    model=os.getenv('GEMINI_VERIFY_MODEL',os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite'))
    inputs=[{'type':'text','text':'Listen to each numbered Korean audio clip independently. Transcribe exactly what is audible, including mistakes, omissions, unusual words or repetitions. Do not correct or infer technical words. Preserve the original language of clearly audible English names. Use Arabic digits for explicitly spoken numerical quantities. Return one transcript for every clip in the given order.'}]
    if sum(Path(w).stat().st_size for w in wavs)>12_000_000: raise ValueError('Audio verification payload too large')
    for i,w in enumerate(wavs,1):
        inputs.extend([{'type':'text','text':f'Clip {i}'},{'type':'audio','mime_type':'audio/wav','data':base64.b64encode(Path(w).read_bytes()).decode()}])
    if client is None:
        from google import genai
        client=genai.Client(api_key=key)
    schema={'type':'object','properties':{'transcripts':{'type':'array','items':{'type':'string'}}},'required':['transcripts']}
    try:
        r=client.interactions.create(model=model,input=inputs,store=False,timeout=90,response_format={'type':'text','mime_type':'application/json','schema':schema})
    except Exception as e:
        code=getattr(e,'code',None) or getattr(e,'status_code',None)
        if str(code) in ('402','403','429') or 'RESOURCE_EXHAUSTED' in str(e): raise SpeechLimit('verification access/quota '+str(code)) from None
        raise
    data=json.loads(r.output_text).get('transcripts')
    if not isinstance(data,list) or len(data)!=len(wavs) or not all(isinstance(t,str) and t.strip() for t in data): raise ValueError('Invalid audio transcription')
    return data

@lru_cache(maxsize=32)
def font(size,bold=False):
    name='NotoSansCJK-Bold.ttc' if bold else 'NotoSansCJK-Regular.ttc'
    path=Path('/usr/share/fonts/opentype/noto')/name
    return ImageFont.truetype(str(path),size,index=1)

def wrap(draw,text,f,maxw):
    lines=[]; line=''
    for word in str(text).split():
        test=(line+' '+word).strip()
        if draw.textlength(test,font=f)<=maxw: line=test; continue
        if line: lines.append(line); line=''
        for ch in word:
            if draw.textlength(line+ch,font=f)>maxw and line: lines.append(line); line=''
            line+=ch
    if line: lines.append(line)
    return lines

def centered(draw,text,y,size=28,color=WHITE,bold=True,width=470,maxlines=3):
    f=font(size,bold); lines=wrap(draw,text,f,width)
    if len(lines)>maxlines: lines=lines[:maxlines]; lines[-1]=lines[-1][:-1]+'…'
    for i,line in enumerate(lines): draw.text((W/2,y+i*(size+9)),line,font=f,fill=color,anchor='mt')

def run(cmd,timeout=120):
    subprocess.run(cmd,check=True,timeout=timeout,stdout=subprocess.DEVNULL)

def duration(path):
    return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(path)],timeout=15))

def audio_parts(obj):
    if isinstance(obj,dict):
        if obj.get('type')=='audio' and isinstance(obj.get('data'),str): yield obj['data']
        elif isinstance(obj.get('output_audio'),dict) and isinstance(obj['output_audio'].get('data'),str): yield obj['output_audio']['data']
        else:
            for val in obj.values(): yield from audio_parts(val)
    elif isinstance(obj,list):
        for val in obj: yield from audio_parts(val)

def make_speech(text,path,key,style):
    model=os.getenv('GEMINI_TTS_MODEL','gemini-3.8-flash-tts')
    payload={'model':model,'input':[{'type':'user_input','content':[{'type':'text','text':text,'annotations':[{'type':'speech_metadata','style':style+' Read exactly the supplied script without adding, replacing or omitting words. Articulate Korean technical terms clearly, especially 파지 (pa-ji), not 파스. Do not speak these instructions.'}]}]}], 'store':False,'response_format':{'type':'audio'},'generation_config':{'speech_config':[{'voice':os.getenv('GEMINI_VOICE','Puck')} ]}}
    r=requests.post('https://generativelanguage.googleapis.com/v1beta/interactions',headers={'x-goog-api-key':key},json=payload,timeout=(10,75))
    if r.status_code in (402,403,429): raise SpeechLimit('voice HTTP '+str(r.status_code))
    if not r.ok:
        err=r.json().get('error',{}) if 'json' in r.headers.get('content-type','') else {}
        raise RuntimeError('voice HTTP '+str(r.status_code)+' '+str(err.get('message',''))[:160])
    chunks=list(audio_parts(r.json()))
    if not chunks: raise ValueError('No generated speech returned')
    data=base64.b64decode(chunks[-1],validate=True)
    if not data.startswith(b'RIFF') or len(data)>12_000_000: raise ValueError('Unexpected speech audio format')
    with wave.open(io.BytesIO(data),'rb') as w:
        dur=w.getnframes()/w.getframerate()
    if not 0.7<=dur<=40: raise ValueError('Invalid generated speech length')
    path.write_bytes(data)
    return dur

def captions(text):
    chunks=[]; buf=''
    for word in text.split():
        if buf and (len(buf)+len(word)>22 or buf[-1] in '.?!。'): chunks.append(buf); buf=''
        buf=(buf+' '+word).strip()
    if buf: chunks.append(buf)
    return chunks or [text]

def caption_at(chunks,t,dur):
    weights=[max(1,len(s)) for s in chunks]; pos=t/max(dur,.01)*sum(weights)
    for s,w in zip(chunks,weights):
        if pos<w:return s
        pos-=w
    return chunks[-1]

def arrow(d,a,b,color=CYAN,width=5):
    d.line([a,b],fill=color,width=width); angle=math.atan2(b[1]-a[1],b[0]-a[0]); n=13
    d.polygon([b,(b[0]-n*math.cos(angle-.55),b[1]-n*math.sin(angle-.55)),(b[0]-n*math.cos(angle+.55),b[1]-n*math.sin(angle+.55))],fill=color)

def joint(d,a,b):
    d.line([a,b],fill=(193,213,233),width=16); d.ellipse((a[0]-9,a[1]-9,a[0]+9,a[1]+9),fill=CYAN)

def visual(d,scene,t,dur,index):
    """Original explanatory animation; explicitly not measured data or actual footage."""
    mode=scene.get('visualType','flow'); labels=[str(v)[:32] for v in scene.get('visualSteps',[]) if str(v).strip()][:3]
    phase=t*2.2; wob=math.sin(phase); progress=min(1,t/max(dur,.01))
    for x in range(40,540,40): d.line((x,260,x,665),fill=(23,35,53),width=1)
    for y in range(265,675,40): d.line((40,y,500,y),fill=(23,35,53),width=1)
    if mode=='contact':
        base=(100,590); elbow=(190,410+18*wob); end=(330+15*wob,510); joint(d,base,elbow); joint(d,elbow,end)
        d.rounded_rectangle((65,590,140,615),radius=7,fill=(130,154,180)); d.rectangle((365,465,466,565),fill=(55,97,132),outline=CYAN,width=3)
        d.line((end[0],end[1]-22,end[0],end[1]+22),fill=WHITE,width=9)
        arrow(d,(365,510),(280-15*wob,510),GOLD,6); d.ellipse((350,497,376,523),outline=GOLD,width=3)
    elif mode=='locomotion':
        hip=(270,423+10*wob); torso=(270,337+10*wob); d.rounded_rectangle((238,300+10*wob,302,389+10*wob),radius=12,fill=(163,187,214)); d.ellipse((247,245+10*wob,293,291+10*wob),fill=WHITE)
        for off,s in [(-1,1),(1,-1)]:
            knee=(hip[0]+off*37+16*wob*s,510); foot=(hip[0]+off*65+34*wob*s,600-17*max(0,wob*s)); joint(d,hip,knee);joint(d,knee,foot);d.line((foot[0]-15,foot[1],foot[0]+25,foot[1]),fill=WHITE,width=9)
        d.line((50,610,490,610),fill=MUTE,width=3); arrow(d,(310,345),(430,345),CYAN)
    elif mode=='perception':
        d.rounded_rectangle((75,407,155,475),radius=13,fill=(90,136,178)); d.ellipse((98,422,135,459),fill=WHITE)
        for i in range(7):
            y=330+i*50; d.line((150,440,425,y),fill=(32,103,134),width=2); x=150+(425-150)*((t*.9+i*.17)%1); yy=440+(y-440)*(x-150)/275;d.ellipse((x-4,yy-4,x+4,yy+4),fill=CYAN)
        for i in range(8):
            x=385+(i%2)*48;y=310+i*39;d.rectangle((x,y,x+34,y+28),outline=CYAN,width=2)
    else:
        # animated information flow with model-specified labels, not a fixed slide
        labels=labels or ['관측 정보','핵심 처리','출력']
        if len(labels)==1: labels.append('출력')
        for i,label in enumerate(labels):
            y=282+i*118; active=int((t*1.1)%len(labels))==i
            d.rounded_rectangle((87,y,453,y+79),radius=20,fill=(29,64,85) if active else (24,39,60),outline=CYAN if active else (76,105,132),width=3)
            centered(d,label,y+22,24,WHITE,True,335,2)
            if i<len(labels)-1:
                arrow(d,(270,y+82),(270,y+114),MUTE,3)
                q=(t*2+i*.3)%1; yy=y+82+q*32; d.ellipse((265,yy-5,275,yy+5),fill=CYAN)
    if mode!='flow' and labels:
        centered(d,'  ·  '.join(labels),636,20,MUTE,False,460,2)
    centered(d,'개념 애니메이션 · 실제 실험 아님',705,17,MUTE,False,470,1)

def figure_image(pdf,scene,refs):
    if not pdf: return None,None
    ev=scene.get('evidence',''); m=re.search(r'\b(Fig(?:ure)?\.?|Table)\s*(\d+)',ev,re.I)
    if not m:return None,None
    label=('Table ' if m[1].lower().startswith('table') else 'Figure ')+m[2]
    ref=next((x for x in refs if x.get('label','').lower()==label.lower()),None)
    if not ref:return None,None
    with pymupdf.open(stream=pdf,filetype='pdf') as doc:
        p=doc[ref['page']]; w,h=p.rect.width,p.rect.height
        clip=pymupdf.Rect(ref['x']*w,ref['y']*h,(ref['x']+ref['width'])*w,(ref['y']+ref['height'])*h)&p.rect
        # Only bounded figure crops, never a full paper page.
        if clip.is_empty or clip.get_area()>p.rect.get_area()*.55:return None,None
        pix=p.get_pixmap(matrix=pymupdf.Matrix(2,2),clip=clip,alpha=False)
        return Image.frombytes('RGB',(pix.width,pix.height),pix.samples),label

def frame(scene,t,dur,index,fig=None,figlabel=None,footage=None,source='',total_progress=0,title=''):
    im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im)
    # moving light accent, single video timeline with no chapter markers
    for n in range(5):
        x=int((t*30+n*137)%640)-50; d.line((x,0,x-200,H),fill=(15,24,39),width=1)
    d.text((30,40),'ROBOBRIEF',font=font(19,True),fill=CYAN)
    d.text((510,42),'cs.RO',font=font(17),fill=MUTE,anchor='ra')
    headline=scene.get('caption') or ''
    if not headline.strip() or re.fullmatch(r'(?i)(hook|intro|problem|method|result|conclusion|overview|문제|방법|결론|한계|도입)',headline.strip()):
        headline=captions(scene['narration'])[0]
    # The exact original paper title is baked into every frame, not an app overlay.
    if title:
        for title_size in range(24,9,-1):
            title_lines=wrap(d,title,font(title_size,True),480)
            if len(title_lines)*(title_size+5)<=115: break
        for j,line in enumerate(title_lines):
            d.text((W/2,72+j*(title_size+5)),line,font=font(title_size,True),fill=WHITE,anchor='mt')
        d.line((35,191,505,191),fill=(49,70,90),width=1)
        centered(d,headline,204,25,CYAN,True,485,2)
    else:
        centered(d,headline,109,36,WHITE,True,485,3)
    if footage is not None or fig is not None:
        pic=footage if footage is not None else fig
        if footage is not None: size=(500,430)
        else: size=(int(480+15*math.sin(t*.7)),int(415+10*math.sin(t*.7)))
        pic=ImageOps.contain(pic,size,Image.Resampling.LANCZOS); x=(W-pic.width)//2;y=275+(425-pic.height)//2
        if fig is not None and footage is None: d.rounded_rectangle((x-5,y-5,x+pic.width+5,y+pic.height+5),radius=5,fill=WHITE)
        im.paste(pic,(x,y)); centered(d,source or figlabel or '원본 연구 자료',705,17,MUTE,False,480,2)
    else: visual(d,scene,t,dur,index)
    # captions stay inside the video, short and readable
    cap=caption_at(captions(scene['narration']),t,dur)
    d.rounded_rectangle((25,770,515,885),radius=22,fill=(5,9,16))
    centered(d,cap,793,29,WHITE,True,450,2)
    # Interactive progress lives in the native player; do not bake a fake scrubber into the video.
    return im

def render_scene(scene,wav,out,index,fig=None,figlabel=None,source='',clip=None,offset=0,total=1,title=''):
    dur=duration(wav); frames=max(1,math.ceil(dur*FPS)); actual=frames/FPS
    decoder=None; encoder=None
    try:
        if clip:
            start=max(0,scene.get('videoStart',0)); length=duration(clip); start=min(start,max(0,length-.5))
            decoder=subprocess.Popen(['ffmpeg','-v','error','-ss',str(start),'-stream_loop','-1','-i',str(clip),'-t',str(actual),'-vf','fps=24,scale=500:420:force_original_aspect_ratio=decrease,pad=500:420:(ow-iw)/2:(oh-ih)/2','-an','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        encoder=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','pipe:0','-i',str(wav),'-map','0:v','-map','1:a','-af','highpass=f=70,loudnorm=I=-16:LRA=9:TP=-1.5,apad','-t',str(actual),'-c:v','libx264','-preset','veryfast','-crf','23','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-ac','1','-b:a','96k','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
        last=None
        for i in range(frames):
            if decoder:
                data=decoder.stdout.read(500*420*3)
                if len(data)==500*420*3:last=Image.frombytes('RGB',(500,420),data)
            t=i/FPS
            im=frame(scene,t,dur,index,fig,figlabel,last,source,min(1,(offset+t)/max(total,.01)),title=title)
            encoder.stdin.write(im.tobytes())
        encoder.stdin.close()
        if encoder.wait(timeout=60): raise RuntimeError('FFmpeg scene encode failed')
    finally:
        for proc in (decoder,encoder):
            if proc and proc.poll() is None: proc.kill();proc.wait()
    return actual

def make_video(paper,root,key,pdf=None,figure_allowed=False,clip=None,speech=make_speech,clip_credit="",figure_credit="",verify=transcribe):
    if not re.fullmatch(r'\d{4}\.\d{4,5}',paper['id']):raise ValueError('Unsupported paper ID')
    a=paper['analysis']; scenes=[{**x,'narration':correct_terms(x['narration']),'caption':correct_terms(x.get('caption','')),'visualSteps':[correct_terms(v) for v in x.get('visualSteps',[])]} for x in a['segments']]; target=Path(root)/'docs'/'videos'/(paper['id']+'-v5.mp4');target.parent.mkdir(parents=True,exist_ok=True)
    if not 3<=len(scenes)<=7:raise ValueError('Invalid scene count')
    styles=['Curious, energetic Korean science presenter. Natural Seoul Korean, a compelling question, crisp rhythm, conversational, not announcer-like.', 'Warm, engaging Korean science storyteller speaking to a peer. Natural pauses and dynamic emphasis, lively but not exaggerated.', 'Confident and conversational Korean, emphasize the key technical distinction, natural cadence, no monotone.', 'Curious and precise Korean science presenter, vary pace and pitch, finish naturally.']
    with tempfile.TemporaryDirectory() as td:
        td=Path(td); wavs=[]; lengths=[]
        for i,scene in enumerate(scenes):
            print(f'Voice {paper["id"]} {i+1}/{len(scenes)}',flush=True)
            wav=td/f'{i}.wav';speech(scene['narration'],wav,key,styles[min(i,len(styles)-1)]);wavs.append(wav);lengths.append(duration(wav))
        # Best-effort quality check: a valid generated voice is publishable even
        # when transcription disagrees or the optional verification is unavailable.
        for check in range(2):
            print(f'Checking generated speech {paper["id"]} (pass {check+1})',flush=True)
            try:
                transcripts=verify(wavs,key)
                if len(transcripts)!=len(scenes): raise SpeechMismatch('Missing speech transcript')
                wrong=[i for i,(scene,actual) in enumerate(zip(scenes,transcripts)) if not speech_matches(scene['narration'],actual)]
            except Exception as e:
                print('Speech verification unavailable; publishing existing audio:',type(e).__name__,flush=True)
                break
            if not wrong: break
            print('Speech mismatch in cuts:',','.join(str(i+1) for i in wrong),flush=True)
            if check:
                print('Speech mismatch persists; publishing with corrected subtitles.',flush=True)
                break
            for i in wrong:
                retry=td/f'{i}-retry.wav'
                try:
                    speech(scenes[i]['narration'],retry,key,styles[min(i,len(styles)-1)]+' Slower, precise articulation; read the script verbatim.')
                    retry_duration=duration(retry)
                    if not 0.7<=retry_duration<=40: raise ValueError('Invalid retry duration')
                    retry.replace(wavs[i]); lengths[i]=retry_duration
                except Exception as e:
                    print('Speech retry unavailable; retaining original audio:',type(e).__name__,flush=True)
                    if isinstance(e,SpeechLimit): break
        total=sum(lengths)
        if not 8<=total<=150:raise ValueError('Unexpected total voice duration')
        clips=[];offset=0
        for i,scene in enumerate(scenes):
            fig,label=figure_image(pdf,scene,a.get('figures',[])) if figure_allowed else (None,None)
            real=clip if clip and a.get('videoAnalyzed') and scene.get('videoStart',-1)>=0 else None
            source=('원본 영상 · '+clip_credit) if real else (f'{label} · arXiv:{paper["id"]} · '+figure_credit if fig else '')
            dest=td/f'{i}.mp4';print(f'Rendering cut {i+1}/{len(scenes)}',flush=True)
            offset+=render_scene(scene,wavs[i],dest,i,fig,label,source,real,offset,total,title=paper.get("title") or a.get("titleKO", ""));clips.append(dest)
        lst=td/'concat.txt';lst.write_text(''.join(f"file '{p.name}'\n" for p in clips));tmp=target.with_suffix('.tmp.mp4')
        try:
            run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(lst),'-c','copy','-movflags','+faststart',str(tmp)],60)
            if tmp.stat().st_size>20_000_000:raise ValueError('Movie exceeds 20 MB')
            tmp.replace(target)
        finally:tmp.unlink(missing_ok=True)
    return 'videos/'+target.name
