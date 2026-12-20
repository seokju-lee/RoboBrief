import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from story_design import verified_metric,validate_spatial
from short_video import frame
from editorial import validate_edits
class StoryDesignTest(unittest.TestCase):
    def test_verified_metric(self):
        source='The baseline success rate was 57.8% and the proposed method achieved 88.8% in simulation.'
        raw={'title':'시뮬레이션 성공률','quote':source,'source':'Synthetic fixture','items':[{'label':'기존 방법','value':'57.8%'},{'label':'제안 방법','value':'88.8%'}]}
        self.assertIsNotNone(verified_metric(raw,source))
        raw['items'][1]['value']='98.8%';self.assertIsNone(verified_metric(raw,source))
        raw['items'][1]['value']='88.8%';self.assertIsNone(verified_metric(raw,'Unrelated text'))
    def test_spatial_transformation(self):
        raw={'kind':'pointcloud','label':'개념 임베딩','points':[[-.8,0,0],[0,.4,0],[.8,0,.3]],'target':[[-.4,.4,.5],[.4,.4,-.3],[.6,-.6,.3]],'groups':[0,1,2]}
        plan=validate_spatial(raw);scene={'animation':{'spatial':plan},'caption':'공간 표현','narration':'데이터를 표현하는 방법입니다.'}
        self.assertNotEqual(frame(scene,0,4,0).crop((20,270,520,700)).tobytes(),frame(scene,3,4,0).crop((20,270,520,700)).tobytes())
        raw['target'][0]=[9,0,0]
        with self.assertRaises(ValueError):validate_spatial(raw)
    def test_protected_method_and_metric(self):
        w={'w':dict(url='https://example.org/a.mp4',start=0,length=5,label='A')}
        for k in ('metric','spatial'):
            self.assertEqual(validate_edits({'cuts':[dict(scene=0,window='w',at=0,seconds=3,reason='test')]},w,[{'visualKind':k}]),[])
