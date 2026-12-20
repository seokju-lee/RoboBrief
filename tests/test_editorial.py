import sys, tempfile, subprocess, unittest, json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from editorial import unique_media, sample_sources, validate_edits, absolute_edits, plan_edits
from update import page_media

class EditorialTest(unittest.TestCase):
    def test_page_collects_multiple_distinct_clips(self):
        html=b'<section><h2>Real-world grasp</h2><video><source src="a.mp4?v=1"></video><video src="a.mp4?v=2"></video></section><section><h2>Comparison</h2><video src="b.mp4"></video></section>'
        clips=page_media(html,'https://example.org/project/')
        self.assertEqual(len(clips),2)
        self.assertIn('grasp',clips[0]['label']);self.assertIn('Comparison',clips[1]['label'])
    def test_non_repeating_timeline(self):
        w={'a':dict(url='https://example.org/a.mp4',start=0.,length=5.,label='A'),'b':dict(url='https://example.org/a.mp4',start=2.,length=5.,label='overlaps A'),'c':dict(url='https://example.org/b.mp4',start=6.,length=3.,label='B')}
        def cut(i,window,at=0,seconds=3):return dict(scene=i,window=window,at=at,seconds=seconds,reason='Relevant evidence')
        segments=[{'visualPreference':'research'},{'visualPreference':'animation'},{'visualPreference':'research'}]
        edits=validate_edits({'cuts':[cut(0,'a'),cut(1,'a'),cut(1,'b'),cut(2,'c',.5),cut(2,'unknown')]},w,segments)
        self.assertEqual([x['url'] for x in edits],[w['a']['url'],w['c']['url']]);self.assertEqual([x['scene'] for x in edits],[0,2])
        timeline=absolute_edits(edits,[0,6,12],16)
        self.assertEqual([(x['start'],x['end'],x['sourceStart']) for x in timeline],[(0.,3.,0.),(14.,16.,6.)])
    def test_full_method_scene_preserved(self):
        w={'a':dict(url='https://example.org/a.mp4',start=0.,length=5.,label='A')}
        c=dict(scene=0,window='a',at=0,seconds=3,reason='relevant')
        self.assertEqual(validate_edits({'cuts':[c]},w,[{'visualPreference':'animation'}]),[])
    def test_actual_sample_and_plan(self):
        with tempfile.TemporaryDirectory() as td:
            media=[];data={}
            for i,src in enumerate(['color=c=red:s=160x120:r=12','color=c=blue:s=160x120:r=12']):
                path=Path(td)/f'{i}.mp4';subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',src,'-t','6','-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True,timeout=15)
                url=f'https://example.org/{i}.mp4';media.append(dict(kind='direct',url=url,label=f'Test {i}'));data[url]=path.read_bytes()
            fetch=lambda url,limit:(data[url],url)
            windows,inputs=sample_sources(media,fetch)
            self.assertEqual(set(windows),{'c0w0','c1w0'});self.assertEqual(len([i for i in inputs if i['type']=='image']),2)
            raw={'cuts':[dict(scene=0,window='c0w0',at=0,seconds=3,reason='test'),dict(scene=2,window='c1w0',at=0,seconds=3,reason='test')]}
            call=Mock(return_value=SimpleNamespace(output_text=json.dumps(raw)))
            paper={'title':'Synthetic test','mediaClips':media,'analysis':{'segments':[{'narration':'a','visualPreference':'research'},{'narration':'b','visualPreference':'animation'},{'narration':'c','visualPreference':'research'}]}}
            result,observed=plan_edits(SimpleNamespace(interactions=SimpleNamespace(create=call)),'mock',paper,fetch)
            self.assertTrue(observed);self.assertEqual(len(result),2);self.assertFalse(call.call_args.kwargs['store'])
