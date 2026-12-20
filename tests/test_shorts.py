import base64, io, json, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import shorts, short_video as v, pymupdf

class ShortsTest(unittest.TestCase):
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
        r.status_code=429;r.ok=False
        with patch.object(v.requests,'post',return_value=r):
            with self.assertRaises(v.SpeechLimit):v.make_speech('테스트',Path('test.wav'),'key','friendly')
    def test_real_movie(self):
        def speech(text,path,key,style):
            with wave.open(str(path),'wb') as f:
                f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(b'\0\0'*72000)
            return 3
        scenes=[dict(narration='힘을 감지하는 로봇은 무엇이 달라질까요?',caption='힘을 감지하는 로봇',visualType=m,visualSteps=['관측','제어'],evidence='Abstract') for m in ('contact','flow','locomotion')]
        paper={'id':'0000.00001','analysis':{'segments':scenes,'figures':[]}}
        with tempfile.TemporaryDirectory() as td:
            path=v.make_video(paper,td,'mock-key',speech=speech)
            meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(Path(td)/'docs'/path)]))
            self.assertEqual(meta['streams'][0]['codec_name'],'h264');self.assertEqual((meta['streams'][0]['width'],meta['streams'][0]['height']),(540,960));self.assertEqual(meta['streams'][1]['codec_name'],'aac')
            self.assertAlmostEqual(float(meta['format']['duration']),9,delta=.2)
if __name__=='__main__':unittest.main()
