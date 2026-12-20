import io, base64, sys, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import shorts
import pymupdf

class ShortsTest(unittest.TestCase):
    def test_caption_region(self):
        doc=pymupdf.open(); page=doc.new_page(width=600,height=800)
        page.insert_text((30,400),'Figure 1. Robot controller overview.')
        refs=shorts.figure_refs(doc.tobytes())
        self.assertEqual(refs[0]['label'],'Figure 1'); self.assertEqual(refs[0]['page'],0)
        self.assertTrue(0<=refs[0]['y']<1 and 0<refs[0]['height']<=1)
        self.assertEqual(shorts.figure_refs(None),[])
    def test_audio(self):
        buf=io.BytesIO()
        with wave.open(buf,'wb') as w:
            w.setparams((1,2,24000,0,'NONE','not compressed')); w.writeframes(b'\0\0'*24000*4)
        r=Mock(status_code=200,ok=True); r.json.return_value={'steps':[{'type':'model_output','content':[{'type':'audio','data':base64.b64encode(buf.getvalue()).decode()}]}]}
        paper={'id':'2612.12345','analysis':{'segments':[{'narration':'테스트 음성입니다.'}]}}
        with tempfile.TemporaryDirectory() as root,patch.object(shorts.requests,'post',return_value=r) as post:
            path=shorts.make_audio(paper,root,'test-key'); self.assertEqual(path,'audio/2612.12345.m4a')
            self.assertTrue((Path(root)/'docs'/path).stat().st_size>0)
            self.assertFalse(post.call_args.kwargs['json']['store'])
        r.status_code=429;r.ok=False
        with patch.object(shorts.requests,'post',return_value=r):
            with self.assertRaises(shorts.SpeechLimit): shorts.make_audio(paper,'.','key')
if __name__=='__main__': unittest.main()
