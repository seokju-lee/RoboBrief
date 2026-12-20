"""Local neural speech, using the pinned official archived Supertonic 3 weights.
No hosted speech endpoint or credentials required. Model stays in runner cache.
"""
import os, wave, subprocess
from pathlib import Path
from functools import lru_cache

REVISION = 'aafc6e32416a594460b32413efc49d7fe4ce6d46'

@lru_cache(maxsize=1)
def engine():
    from huggingface_hub import snapshot_download
    from supertonic import TTS
    folder = snapshot_download(repo_id='supertone-oss-archive/supertonic-3', revision=REVISION,
        allow_patterns=['onnx/*','voice_styles/*','config.json','LICENSE*'],
        cache_dir=os.environ.get('RB_MODEL_CACHE',str(Path.home()/'.cache'/'robobrief-model')))
    tts = TTS(model='supertonic-3',model_dir=Path(folder),auto_download=False)
    return tts,tts.get_voice_style(voice_name=os.getenv('SUPERTONIC_VOICE','M4'))

def synthesize(text,path):
    tts,style=engine()
    audio,_=tts.synthesize(text=text,lang='ko',voice_style=style,total_steps=8,speed=1.05)
    raw=path.with_suffix('.local.wav')
    try:
        tts.save_audio(audio,str(raw))
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(raw),'-ac','1','-ar','24000','-c:a','pcm_s16le',str(path)],check=True,timeout=60)
        with wave.open(str(path),'rb') as w: seconds=w.getnframes()/w.getframerate()
        if not 8<=seconds<=150: raise ValueError('Local voice duration outside expected range')
        print('Voice generated: Supertonic 3 (local CPU)',round(seconds,1),'seconds',flush=True)
        return seconds
    finally: raw.unlink(missing_ok=True)
