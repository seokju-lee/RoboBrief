import copy, json, sys, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from animation import validate_plan, interp
from short_video import frame
from update import plan_animation

def obj(kind,points,color='cyan',**kw):
    return dict(kind=kind,points=points,color=color,start=0,end=1,**kw)

def sample():
    # Synthetic renderer fixtures, NOT model output or measured trajectories.
    keys=[dict(t=0,dx=0,dy=0,scale=1),dict(t=1,dx=230,dy=-140,scale=1)]
    return {'scenes':[
        dict(index=0,evidence='Example schematic',preference='animation',objects=[
            obj('polyline',[[60,820],[340,820],[340,680],[510,680],[510,540],[680,540],[680,400],[940,400]],'muted',size=6),
            obj('rect',[[100,510],[230,640]],'white',fill=True,motion=keys),
            obj('ellipse',[[130,410],[200,480]],'cyan',fill=True,motion=keys),
            obj('polyline',[[165,640],[115,710],[165,805]],'white',motion=keys),
            obj('polyline',[[165,640],[245,700],[270,800]],'white',motion=keys),
            obj('polyline',[[245,780],[415,640],[590,500],[765,360]],'green',reveal=True,size=5),
            obj('text',[[600,150]],'green',label='지형 추정 갱신',size=27),
            obj('arrow',[[250,350],[640,350]],'gold',reveal=True),
            obj('text',[[450,265]],'gold',label='이전 관측 정렬',size=20)]),
        dict(index=1,evidence='Example schematic',preference='research',objects=[
            obj('line',[[120,830],[120,120]],'muted'),obj('line',[[120,830],[930,830]],'muted'),
            obj('polyline',[[150,700],[260,520],[400,385],[590,300],[870,260]],'cyan',reveal=True,size=6),
            obj('polyline',[[150,730],[300,680],[490,630],[650,600],[870,580]],'gold',reveal=True,size=5),
            obj('text',[[570,150]],'white',label='개념도 · 정량 데이터 아님',size=22),
            obj('text',[[810,200]],'cyan',label='갱신',size=19),obj('text',[[790,515]],'gold',label='초기 추정',size=19),
            obj('text',[[535,920]],'muted',label='시간',size=20)])]}

class AnimationTest(unittest.TestCase):
    def test_interpolation(self):
        keys=sample()['scenes'][0]['objects'][1]['motion'];self.assertEqual(interp(keys,.5),(115,-70,1))
    def test_different_frames(self):
        plans=validate_plan(sample(),2);a,b=plans
        def render(p,t): return frame({'animation':p,'caption':'시각화 예시','narration':'개념을 설명합니다.'},t,4,0,title='Renderer demonstration')
        self.assertNotEqual(render(a,.1).crop((30,275,510,690)).tobytes(),render(a,3.5).crop((30,275,510,690)).tobytes())
        self.assertNotEqual(render(a,3.5).crop((30,275,510,690)).tobytes(),render(b,3.5).crop((30,275,510,690)).tobytes())
    def test_reject_invalid(self):
        for mutation in ('kind','points','motion','duplicate'):
            r=sample();o=r['scenes'][0]['objects'][0]
            if mutation=='kind':o['kind']='exec'
            elif mutation=='points':o['points']=[[float('nan'),0],[1,1]]
            elif mutation=='motion':o['motion']=[dict(t=0,dx=1e8,dy=0,scale=1)]
            else:r['scenes'][1]['index']=0
            with self.assertRaises(ValueError):validate_plan(r,2)
    def test_reject_text_only(self):
        r=sample();r['scenes'][0]['objects']=[obj('text',[[10,10]],label='abc')]*3
        with self.assertRaises(ValueError):validate_plan(r,2)
    def test_plan_does_not_change_narration(self):
        paper={'title':'Paper','abstract':'Abstract','analysis':{'segments':[{'narration':'첫 번째','evidence':'Abstract'},{'narration':'두 번째','evidence':'Abstract'}]}}
        before=copy.deepcopy(paper)
        call=Mock(return_value=SimpleNamespace(output_text=json.dumps(sample())))
        result=plan_animation(SimpleNamespace(interactions=SimpleNamespace(create=call)),paper,b'%PDF-mock')
        self.assertEqual(len(result),2);self.assertEqual(paper,before)
        args=call.call_args.kwargs;self.assertFalse(args['store']);self.assertEqual(args['input'][-1]['type'],'document')
        self.assertIn('첫 번째',args['input'][0]['text'])
