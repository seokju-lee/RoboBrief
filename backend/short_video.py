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

# Keep calls serial and below the displayed 10 RPM per model. A rejected model
# is temporarily avoided, rather than repeatedly hammering its quota.
_last_voice_request={}
_voice_cooldown={}
VOICE_MODELS=('gemini-3.8-flash-tts','gemini-3.8-flash-lite-tts')

def voice_error(response,key):
    try:
        err=response.json().get('error',{})
        detail=json.dumps(err,ensure_ascii=False) if err else 'No structured error'
    except Exception:
        detail='No structured error'
    # Never expose the credential to the public GitHub Actions log.
    return detail.replace(key,'[REDACTED]')[:1400] if key else detail[:1400]

def make_speech(text,path,key,style,before_request=None):
    model=os.getenv('GEMINI_TTS_MODEL',VOICE_MODELS[0])
    models=list(dict.fromkeys([model,*VOICE_MODELS])) if model in VOICE_MODELS else [model]
    models.sort(key=lambda m:_voice_cooldown.get(m,0)>time.monotonic())
    failures=[]
    for model in models:
        now=time.monotonic()
        if _voice_cooldown.get(model,0)>now:
            failures.append(model+' in cooldown'); continue
        if model in _last_voice_request:
            time.sleep(max(0,6.5-(now-_last_voice_request[model])))
        if before_request is not None: before_request()
        _last_voice_request[model]=time.monotonic()
        payload={'model':model,'input':[{'type':'user_input','content':[{'type':'text','text':text,'annotations':[{'type':'speech_metadata','style':style+' Read exactly the supplied script without adding, replacing or omitting words. Pause briefly between paragraphs. Articulate Korean technical terms clearly, especially 파지 (pa-ji), not 파스. Do not speak these instructions.'}]}]}], 'store':False,'response_format':{'type':'audio'},'generation_config':{'speech_config':[{'voice':os.getenv('GEMINI_VOICE','Puck')}]}}
        print('Requesting voice:',model,flush=True)
        try:
            r=requests.post('https://generativelanguage.googleapis.com/v1beta/interactions',headers={'x-goog-api-key':key},json=payload,timeout=(10,180))
        except (requests.Timeout,requests.ConnectionError) as e:
            print('Voice transport error:',model,type(e).__name__,flush=True)
            _voice_cooldown[model]=time.monotonic()+60;failures.append(model+' transport error');continue
        if not r.ok:
            detail=voice_error(r,key)
            print('Voice API error:',model,'HTTP',r.status_code,detail,flush=True)
            if r.status_code in (402,403): raise SpeechLimit('voice access/billing HTTP '+str(r.status_code))
            if r.status_code in (429,500,502,503,504):
                try: delay=max(60,float(r.headers.get('Retry-After',60)))
                except (ValueError,TypeError): delay=60
                _voice_cooldown[model]=time.monotonic()+delay
                failures.append(model+' HTTP '+str(r.status_code));continue
            raise RuntimeError('voice HTTP '+str(r.status_code)+' '+detail[:160])
        chunks=list(audio_parts(r.json()))
        if not chunks: raise ValueError('No generated speech returned')
        data=base64.b64decode(chunks[-1],validate=True)
        if not data.startswith(b'RIFF') or len(data)>12_000_000: raise ValueError('Unexpected speech audio format')
        with wave.open(io.BytesIO(data),'rb') as w:
            dur=w.getnframes()/w.getframerate()
        if not 0.7<=dur<=150: raise ValueError('Invalid generated speech length')
        path.write_bytes(data)
        print('Voice generated:',model,round(dur,1),'seconds',flush=True)
        return dur
    raise SpeechLimit('All configured voice models temporarily unavailable: '+', '.join(failures))


def split_narration(master,scenes,directory):
    # Estimate scene boundaries from script lengths; snap to nearby quiet
    # intervals when present. Final MP4 uses the uncut master soundtrack.
    import array
    with wave.open(str(master),'rb') as w:
        params=w.getparams();rate=w.getframerate();n=w.getnframes();raw=w.readframes(n)
    if n<rate*8 or n>rate*150: raise ValueError('Unexpected total voice duration')
    weights=[max(1,len(spoken_normalize(s['narration']))) for s in scenes]
    pauses=[]
    if params.sampwidth==2:
        samples=array.array('h',raw)
        if __import__('sys').byteorder!='little': samples.byteswap()
        step=max(1,rate//20)*params.nchannels
        energies=[sum(abs(v) for v in samples[i:i+step])/max(1,len(samples[i:i+step])) for i in range(0,len(samples),step)]
        threshold=max(30,max(energies,default=0)*.045)
        start=None
        for i,e in enumerate(energies+[float('inf')]):
            if e<=threshold and start is None: start=i
            elif e>threshold and start is not None:
                if i-start>=3 and start>0 and i<len(energies): pauses.append(round((start+i)*step/(2*params.nchannels)))
                start=None
    bounds=[0];cum=0
    for i,weight in enumerate(weights[:-1]):
        cum+=weight;pred=round(n*cum/sum(weights));lo=bounds[-1]+rate;hi=n-rate*(len(scenes)-i-1)
        radius=min(rate*3,round(n*min(weight,weights[i+1])/sum(weights)*.30))
        candidates=[x for x in pauses if lo<=x<=hi and abs(x-pred)<=radius]
        bound=min(candidates,key=lambda x:abs(x-pred)) if candidates else pred
        bounds.append(max(lo,min(hi,bound)))
    bounds.append(n)
    wavs=[];lengths=[];stride=params.sampwidth*params.nchannels
    for i,(start,end) in enumerate(zip(bounds,bounds[1:])):
        dest=directory/f'{i}.wav'
        with wave.open(str(dest),'wb') as w:
            w.setparams(params);w.writeframes(raw[start*stride:end*stride])
        wavs.append(dest);lengths.append((end-start)/rate)
    return wavs,lengths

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
    """Paper-specific conceptual graphics; not simulated or measured results."""
    labels=[str(v).strip()[:60] for v in scene.get('visualSteps',[]) if str(v).strip()][:3]
    if not labels: labels=[scene.get('caption') or scene.get('heading') or '연구 핵심']
    accent=[CYAN,GOLD,(154,180,255),(115,225,170)][index%4]
    n=len(labels); phase=min(1,t/max(dur,.01)); active=min(n-1,int(phase*n))
    mode=scene.get('visualType','flow')
    if n==1:
        d.rounded_rectangle((44,330,496,570),radius=36,fill=(22,35,52),outline=accent,width=3)
        centered(d,labels[0],407,32,WHITE,True,400,4)
    elif mode in ('contact','perception'):
        for i,label in enumerate(labels[:2]):
            x=39+i*263; y=335
            d.rounded_rectangle((x,y,x+199,y+164),radius=24,fill=(22,35,52),outline=accent if i==active else MUTE,width=3)
            f=font(23,True)
            for k,line in enumerate(wrap(d,label,f,177)[:4]):d.text((x+99,y+32+k*31),line,font=f,fill=WHITE,anchor='mt')
        arrow(d,(240,415),(299,415),accent,4)
        q=(t*1.4)%1; x=241+55*q;d.ellipse((x-4,410,x+4,418),fill=accent)
        if n==3:
            arrow(d,(270,505),(270,555),accent,4)
            d.rounded_rectangle((88,560,452,656),radius=20,fill=(22,35,52),outline=accent,width=2)
            centered(d,labels[2],582,25,WHITE,True,330,2)
    elif mode=='locomotion':
        # Abstract stages; no fictitious robot trajectory or physical quantities.
        for i,label in enumerate(labels):
            x=60+i*(420/max(1,n-1));y=465+(-55 if i%2 else 55)
            d.ellipse((x-17,y-17,x+17,y+17),fill=accent if i<=active else MUTE)
            if i<n-1:
                x2=60+(i+1)*(420/max(1,n-1));y2=465+(-55 if (i+1)%2 else 55)
                arrow(d,(x+14,y),(x2-17,y2),accent if i<=active else MUTE,4)
        d.rounded_rectangle((45,295,495,390),radius=22,fill=(22,35,52),outline=accent,width=3)
        centered(d,labels[active],320,26,WHITE,True,410,2)
        centered(d,'  ·  '.join(labels),603,21,MUTE,False,460,3)
    else:
        for i,label in enumerate(labels):
            y=286+i*126
            d.rounded_rectangle((44,y,496,y+92),radius=20,fill=(22,35,52),outline=accent if i==active else MUTE,width=3)
            d.rounded_rectangle((44,y,51,y+92),radius=4,fill=accent if i==active else MUTE)
            centered(d,label,y+21,25,WHITE,True,410,2)
            if i<n-1: arrow(d,(270,y+94),(270,y+120),accent if i==active else MUTE,4)
    centered(d,'논문 기반 개념 설명 · 실험 영상 아님',705,17,MUTE,False,470,1)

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
    a=paper['analysis']; scenes=[{**x,'narration':correct_terms(x['narration']),'caption':correct_terms(x.get('caption','')),'visualSteps':[correct_terms(v) for v in x.get('visualSteps',[])]} for x in a['segments']]; target=Path(root)/'docs'/'videos'/(paper['id']+'-v6.mp4');target.parent.mkdir(parents=True,exist_ok=True)
    if not 3<=len(scenes)<=7:raise ValueError('Invalid scene count')
    style='Natural, curious Korean science presenter speaking to a peer. Open with a compelling question, vary pacing and emphasis, explain the technical distinction precisely, and finish naturally. Never sound like an announcer.'
    script='\n\n'.join(scene['narration'] for scene in scenes)
    with tempfile.TemporaryDirectory() as td:
        td=Path(td);master=td/'master.wav'
        # Reuse the voice track of a v5 movie when upgrading its visuals.
        old=a.get('videoPath',''); oldfile=Path(root)/'docs'/old
        reused=False
        if old==f"videos/{paper['id']}-v5.mp4" and oldfile.is_file():
            try:
                run(['ffmpeg','-v','error','-y','-i',str(oldfile),'-vn','-ac','1','-ar','24000','-c:a','pcm_s16le',str(master)],60)
                reused=8<=duration(master)<=150
                if reused: print('Reusing previous video narration:',paper['id'],flush=True)
            except Exception: reused=False
        if not reused:
            print(f'Voice {paper["id"]}: one complete narration',flush=True)
            speech(script,master,key,style)
            if not 8<=duration(master)<=150:raise ValueError('Unexpected total voice duration')
            # Verify the entire narration at once, and regenerate at most once.
            # Optional verification failure never blocks valid audio publication.
            for check in range(2):
                print(f'Checking generated speech {paper["id"]} (pass {check+1})',flush=True)
                try:
                    transcripts=verify([master],key)
                    if len(transcripts)!=1:raise SpeechMismatch('Missing speech transcript')
                    matches=speech_matches(script,transcripts[0])
                except Exception as e:
                    print('Speech verification unavailable; publishing existing audio:',type(e).__name__,flush=True);break
                if matches:break
                if check:
                    print('Speech mismatch persists; publishing with corrected subtitles.',flush=True);break
                retry=td/'master-retry.wav'
                try:
                    speech(script,retry,key,style+' Slower, precise articulation; read the script verbatim.')
                    if not 8<=duration(retry)<=150:raise ValueError('Invalid retry duration')
                    retry.replace(master)
                except Exception as e:
                    print('Speech retry unavailable; retaining original audio:',type(e).__name__,flush=True);break
        wavs,lengths=split_narration(master,scenes,td)
        total=sum(lengths)
        clips=[];offset=0;timeline=[]
        for i,scene in enumerate(scenes):
            fig,label=figure_image(pdf,scene,a.get('figures',[])) if figure_allowed else (None,None)
            real=clip if clip and a.get('videoAnalyzed') and scene.get('videoStart',-1)>=0 else None
            source=('원본 영상 · '+clip_credit) if real else (f'{label} · arXiv:{paper["id"]} · '+figure_credit if fig else '')
            timeline.append(round(offset,4))
            dest=td/f'{i}.mp4';print(f'Rendering cut {i+1}/{len(scenes)}',flush=True)
            offset+=render_scene(scene,wavs[i],dest,i,fig,label,source,real,offset,total,title=paper.get("title") or a.get("titleKO", ""));clips.append(dest)
        lst=td/'concat.txt';lst.write_text(''.join(f"file '{p.name}'\n" for p in clips));tmp=target.with_suffix('.tmp.mp4')
        try:
            run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(lst),'-i',str(master),'-map','0:v:0','-map','1:a:0','-c:v','copy','-af','highpass=f=70,loudnorm=I=-16:LRA=9:TP=-1.5,apad','-c:a','aac','-ar','48000','-ac','1','-b:a','96k','-shortest','-movflags','+faststart',str(tmp)],90)
            if tmp.stat().st_size>20_000_000:raise ValueError('Movie exceeds 20 MB')
            tmp.replace(target)
        finally:tmp.unlink(missing_ok=True)
    a['sceneStarts']=timeline
    return 'videos/'+target.name
