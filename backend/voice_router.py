"""Cloud first; a genuine local neural model when cloud quota is unavailable."""
import hashlib, os, shutil, time
from pathlib import Path
from short_video import SpeechLimit, duration, make_speech

class VoiceRouter:
    def __init__(self, budget):
        self.budget=budget
        self.cloud_available=os.getenv('VOICE_MODE','auto')!='local'
        self.local_failed=False
        self.cache=Path(os.environ.get('RB_AUDIO_CACHE','.cache/robobrief-voice'))
    def request(self):
        if self.budget<=0: raise SpeechLimit('Configured cloud speech call budget exhausted')
        self.budget-=1
    def __call__(self,text,path,key,style):
        # Cache exact text + style, never reuse mismatched narration.
        identity='|'.join([text,style,os.getenv('GEMINI_VOICE','Puck'),os.getenv('SUPERTONIC_VOICE','M4'),'v6'])
        digest=hashlib.sha256(identity.encode()).hexdigest()
        cached=self.cache/(digest+'.wav')
        if cached.exists():
            try:
                n=duration(cached)
                if 8<=n<=150:
                    shutil.copyfile(cached,path);os.utime(cached,None);print('Voice cache hit',flush=True);return n
            except Exception: pass
            cached.unlink(missing_ok=True)
        if self.cloud_available:
            try: seconds=make_speech(text,path,key,style,before_request=self.request)
            except SpeechLimit as e:
                self.cloud_available=False; print('Cloud speech unavailable; switching to CPU neural voice:',e,flush=True)
            except Exception as e:
                print('Cloud voice error; trying CPU voice:',type(e).__name__,flush=True)
                self.cloud_available=False
            else:
                self.store(path,cached);return seconds
        if self.local_failed: raise SpeechLimit('Local neural voice initialization failed earlier in this run')
        try:
            from local_voice import synthesize
            seconds=synthesize(text,path)
        except Exception as e:
            self.local_failed=True
            raise SpeechLimit('Local Supertonic voice unavailable: '+type(e).__name__+' '+str(e)[:160]) from None
        self.store(path,cached);return seconds
    def store(self,path,cached):
        self.cache.mkdir(parents=True,exist_ok=True)
        temp=cached.with_suffix('.tmp');shutil.copyfile(path,temp);temp.replace(cached)
        # Bound runner cache to 300 MB. Old audio can be regenerated.
        remaining=300_000_000
        for f in sorted(self.cache.glob('*.wav'),key=lambda f:f.stat().st_mtime,reverse=True):
            remaining-=f.stat().st_size
            if remaining<0:f.unlink(missing_ok=True)
