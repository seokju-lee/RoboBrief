import copy, json, os, sys, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from PIL import Image
from scene3d import validate_scene
from blender_render import render_panel
from animation import validate_plan
from test_animation import sample

DEMO={'objects':[{'kind':'robotarm','color':'white','position':[-1,0,0],'size':[1,1,1],'motion':[{'t':0,'position':[-1,0,0],'joints':[0,-20,45]},{'t':1,'position':[-1,0,0],'joints':[20,20,60]}]},{'kind':'box','color':'blue','position':[1,0,.3],'size':[.6,.6,.6]},{'kind':'arrow','color':'gold','position':[1,0,.7],'size':[.15,.15,.8]}],'camera':{'azimuth':-55,'elevation':25,'orbit':12}}
class BlenderTests(unittest.TestCase):
    def test_validation(self):
        self.assertEqual(validate_scene(DEMO)['objects'][0]['motion'][1]['joints'],[20,20,60]);r=sample();r['scenes'][0]['scene3d']=DEMO;self.assertIn('scene3d',validate_plan(r,2)[0])
    def test_malicious_invalid(self):
        for key,value in [('kind','exec'),('position',[0,0,float('nan')]),('size',[4,1,1]),('motion',[{'t':1,'position':[1,0,0]},{'t':1,'position':[0,0,0]}])]:
            x=copy.deepcopy(DEMO);x['objects'][0][key]=value
            with self.assertRaises(ValueError):validate_scene(x)
    def test_worker_contract(self):
        def simulate(cmd,**kw):
            self.assertIn('--disable-autoexec',cmd);self.assertNotIn('GEMINI_API_KEY',kw['env']);data=json.loads(Path(cmd[-2]).read_text());self.assertEqual(data['frames'],3);self.assertEqual(data['samples'],8)
            for i in range(1,data['frames']+1):Image.new('RGB',(480,408),(i*35,25,50)).save(Path(cmd[-1])/f'frame_{i:04}.png')
        with tempfile.TemporaryDirectory() as td,patch('blender_render.shutil.which',return_value='/usr/bin/blender'),patch('blender_render.subprocess.run',side_effect=simulate),patch.dict(os.environ,{'GEMINI_API_KEY':'secret'}):
            frames=render_panel({'scene3d':DEMO},.25,td);self.assertEqual(len(frames),3)
    def test_metric_protected(self):
        self.assertIsNone(render_panel({'scene3d':DEMO,'metric':{'title':'test'}},1,'unused'))
    def test_fallback(self):
        with patch('blender_render.shutil.which',return_value=None):
            with self.assertRaisesRegex(RuntimeError,'unavailable'):render_panel({'scene3d':DEMO},1,'unused')
    def test_composite_sequence(self):
        import short_video as v
        import subprocess
        with tempfile.TemporaryDirectory() as td:
            td=Path(td);wav=td/'audio.wav';out=td/'cut.mp4'
            with wave.open(str(wav),'wb') as f:
                f.setparams((1,2,24000,0,'NONE','not compressed'));f.writeframes(b'\0\0'*24000)
            frames=[]
            for i,c in enumerate([(180,10,10),(10,180,10),(10,10,180)]):
                p=td/f'input{i}.png';Image.new('RGB',(480,408),c).save(p);frames.append(p)
            stats={'blender':0,'fallback':0};scene={'narration':'검증용 음성 없는 장면','caption':'렌더링 테스트','animation':{'scene3d':DEMO}}
            with patch.object(v,'render_panel',return_value=frames):
                v.render_scene(scene,wav,out,0,title='Composite test',render_stats=stats)
            self.assertEqual(stats,{'blender':1,'fallback':0})
            result=subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(out)])
            self.assertEqual(json.loads(result)['streams'][0]['codec_name'],'h264')
    @unittest.skipUnless(os.environ.get('RB_BLENDER_SMOKE')=='1','Actual Blender smoke test runs in CI')
    def test_actual_blender(self):
        with tempfile.TemporaryDirectory() as td:
            frames=render_panel({'scene3d':DEMO},.17,td)
            self.assertEqual(len(frames),3)
            with Image.open(frames[0]) as im,Image.open(frames[-1]) as last:
                self.assertEqual(im.size,(480,408));self.assertNotEqual(im.tobytes(),last.tobytes())
