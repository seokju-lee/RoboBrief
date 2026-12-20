import base64, io, json, subprocess, sys, tempfile, unittest, wave
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import shorts, short_video as v, pymupdf

class ShortsTest(unittest.TestCase):
    def setUp(self):
        v._last_voice_request.clear(); v._voice_cooldown.clear()
        self.pacer=patch.object(v.time,'sleep'); self.pacer.start(); self.addCleanup(self.pacer.stop)
    def test_no_fullpage(self):
        doc=pymupdf.open(); p=doc.new_page(width=600,height=800)
        p.insert_text((30,400),'Figure 1. Controller overview.')
        self.assertEqual(shorts.figure_refs(doc.tobytes()),[])
        p.draw_rect(pymupdf.Rect(30,190,280,370),color=(0,0,1),fill=(.8,.8,.9))
        refs=shorts.figure_refs(doc.tobytes())
        self.assertEqual(refs[0]['label'],'Figure 1'); self.assertLess(refs[0]['height'],.4)
        self.assertEqual(shorts.figure_refs(None),[])
    def test_speech(self):
        b=io.BytesIO()
        with wave.open(b,'wb') as w:
            w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b'\0\0'*24000*3)
        r=Mock(status_code=200,ok=True);r.json.return_value={'steps':[{'type':'model_output','content':[{'type':'audio','data':base64.b64encode(b.getvalue()).decode()}]}]}
        with tempfile.TemporaryDirectory() as td,patch.object(v.requests,'post',return_value=r) as post:
            path=Path(td)/'sample.wav';self.assertEqual(v.make_speech('테스트입니다.',path,'key','friendly'),3)
            self.assertTrue(path.exists());self.assertFalse(post.call_args.kwargs['json']['store'])
        r.status_code=429;r.ok=False;r.headers={};r.json.return_value={'error':{'message':'quota'}}
        with patch.object(v.requests,'post',return_value=r) as post:
            with self.assertRaises(v.SpeechLimit):v.make_speech('테스트',Path('test.wav'),'key','friendly')
            self.assertEqual(post.call_count,2)
    def test_voice_fallback(self):
        b=io.BytesIO()
        with wave.open(b,'wb') as w:
            w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b'\0\0'*24000*9)
        bad=Mock(ok=False,status_code=429,headers={});bad.json.return_value={'error':{'message':'quota'}}
        good=Mock(ok=True,status_code=200);good.json.return_value={'steps':[{'type':'audio','data':base64.b64encode(b.getvalue()).decode()}]}
        budget=Mock()
        with tempfile.TemporaryDirectory() as td,patch.dict(v.os.environ,{'GEMINI_TTS_MODEL':v.VOICE_MODELS[0]}),patch.object(v.requests,'post',side_effect=[bad,good,good]) as post:
            path=Path(td)/'audio.wav';self.assertEqual(v.make_speech('원고',path,'key','friendly',budget),9)
            self.assertEqual(v.make_speech('다른 원고',path,'key','friendly',budget),9)
            self.assertEqual([x.kwargs['json']['model'] for x in post.call_args_list],[v.VOICE_MODELS[0],v.VOICE_MODELS[1],v.VOICE_MODELS[1]])
            self.assertEqual(budget.call_count,3)
    def test_real_movie(self):
        def speech(text,path,key,style):
            with wave.open(str(path),'wb') as f:
                f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(b'\0\0'*216000)
            return 9
        scenes=[dict(narration='힘을 감지하는 로봇은 무엇이 달라질까요?',caption='힘을 감지하는 로봇',visualType=m,visualSteps=['관측','제어'],evidence='Abstract') for m in ('contact','flow','locomotion')]
        from test_animation import sample
        from animation import validate_plan
        plans=validate_plan(sample(),2)
        for i,scene in enumerate(scenes):scene['animation']=plans[i%2]
        paper={'id':'0000.00001','title':'ForceLab: A Benchmark for Exploring Force Integration in Contact-Rich Manipulation','analysis':{'segments':scenes,'figures':[]}}
        with tempfile.TemporaryDirectory() as td:
            path=v.make_video(paper,td,'mock-key',speech=speech,verify=lambda wavs,key:[' '.join(x['narration'] for x in scenes)])
            self.assertTrue(path.endswith('-v11.mp4'))
            meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(Path(td)/'docs'/path)]))
            self.assertEqual(meta['streams'][0]['codec_name'],'h264');self.assertEqual((meta['streams'][0]['width'],meta['streams'][0]['height']),(540,960));self.assertEqual(meta['streams'][1]['codec_name'],'aac')
            self.assertAlmostEqual(float(meta['format']['duration']),9,delta=.2)
            self.assertEqual(len(paper['analysis']['sceneStarts']),3)
            old=Path(td)/'docs'/path
            legacy=old.with_name('0000.00001-v6.mp4');old.rename(legacy)
            paper['analysis']['videoPath']='videos/'+legacy.name
            fail=Mock(side_effect=AssertionError('Existing audio should be reused'))
            rebuilt=v.make_video(paper,td,'mock-key',speech=fail,verify=fail)
            fail.assert_not_called()
            self.assertTrue((Path(td)/'docs'/rebuilt).exists())
    def test_terms(self):
        self.assertEqual(v.correct_terms('안정적인 파스와 물체 파스 안정성'), '안정적인 파지와 물체 파지 안정성')
        self.assertEqual(v.correct_terms('PAS와 파스'), 'PAS와 파스')
        self.assertTrue(v.speech_matches('안정적 파지에 성공했습니다.', '안정적 파지에 성공했습니다'))
        self.assertFalse(v.speech_matches('안정적 파지에 성공했습니다.', '안정적 파스에 성공했습니다'))
        self.assertFalse(v.speech_matches('성공률은 95%입니다.', '성공률은 90%입니다.'))
    def test_blind_transcription(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'clip.wav';f.write_bytes(b'mock')
            create=Mock(return_value=SimpleNamespace(output_text=json.dumps({'transcripts':['파지']})))
            client=SimpleNamespace(interactions=SimpleNamespace(create=create))
            self.assertEqual(v.transcribe([f],'key',client),['파지'])
            args=create.call_args.kwargs
            self.assertFalse(args['store']);self.assertEqual(args['input'][-1]['type'],'audio')
            self.assertNotIn('파지',str(args['input']))
    def test_wrong_audio_still_published(self):
        calls=[]
        def speech(text,path,key,style):
            calls.append(text)
            with wave.open(str(path),'wb') as f:
                f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(b'\0\0'*216000)
        scene={'narration':'안정적 파지에 성공했습니다.','caption':'안정적 파지','visualType':'flow'}
        paper={'id':'0000.00002','title':'Test','analysis':{'segments':[scene]*3}}
        with tempfile.TemporaryDirectory() as td:
            path=v.make_video(paper,td,'key',speech=speech,verify=lambda w,k:['안정적 파스에 성공했습니다. '*3])
            self.assertEqual(len(calls),2)
            self.assertTrue((Path(td)/'docs'/path).exists())
            def unavailable(w,k): raise v.SpeechLimit('verification quota')
            calls.clear()
            path=v.make_video(paper,td,'key',speech=speech,verify=unavailable)
            self.assertEqual(len(calls),1)
            self.assertTrue((Path(td)/'docs'/path).exists())
if __name__=='__main__':unittest.main()
