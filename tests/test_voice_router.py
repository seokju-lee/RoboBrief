import os,sys,tempfile,unittest,wave
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import voice_router as v

def voice(text,path,*args,**kwargs):
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,24000,0,'NONE','not compressed'));f.writeframes(b'\0\0'*24000*9)
    return 9

class VoiceRoutingTest(unittest.TestCase):
    def test_quota_local_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{'RB_AUDIO_CACHE':tmp+'/cache','VOICE_MODE':'auto'}),patch.object(v,'make_speech',side_effect=v.SpeechLimit('429')) as cloud,patch('local_voice.synthesize',side_effect=voice) as local:
            r=v.VoiceRouter(10);f=Path(tmp)/'audio.wav'
            self.assertEqual(r('파지',f,'key','style'),9)
            self.assertEqual(r('보행',f,'key','style'),9)
            self.assertEqual(r('파지',f,'key','style'),9)
            self.assertEqual(cloud.call_count,1);self.assertEqual(local.call_count,2)
    def test_local_mode(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{'RB_AUDIO_CACHE':tmp+'/cache','VOICE_MODE':'local'}),patch.object(v,'make_speech') as cloud,patch('local_voice.synthesize',side_effect=voice):
            self.assertEqual(v.VoiceRouter(0)('파지',Path(tmp)/'a.wav','key','style'),9);cloud.assert_not_called()
    def test_cloud_cache(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{'RB_AUDIO_CACHE':tmp+'/cache','VOICE_MODE':'auto'}),patch.object(v,'make_speech',side_effect=voice) as cloud:
            f=Path(tmp)/'a.wav';v.VoiceRouter(10)('파지',f,'key','style');v.VoiceRouter(10)('파지',f,'key','style');self.assertEqual(cloud.call_count,1)
if __name__=='__main__':unittest.main()
