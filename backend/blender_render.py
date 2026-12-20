"""Render the safe 3D scene in an isolated, headless Blender subprocess."""
import json, math, os, shutil, subprocess
from pathlib import Path
from scene3d import validate_scene
from story_design import validate_spatial

def render_panel(plan,duration,directory):
    if not isinstance(plan,dict) or plan.get('metric'):return None
    if not plan.get('scene3d') and not plan.get('spatial'):return None
    exe=shutil.which('blender')
    if not exe:raise RuntimeError('Blender executable unavailable')
    fps=12
    count=max(2,min(96,math.ceil(duration*fps)))
    spec={'frames':count,'fps':fps,'width':480,'height':408,'samples':8,'threads':min(4,os.cpu_count() or 1)}
    if plan.get('scene3d'):spec['scene3d']=validate_scene(plan['scene3d'])
    else:spec['spatial']=validate_spatial(plan['spatial'])
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True);data=directory/'scene.json';data.write_text(json.dumps(spec),encoding='utf-8')
    # Do not expose API keys or repository credentials to the worker.
    env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','LANG','LC_ALL','LD_LIBRARY_PATH','TMPDIR','SYSTEMROOT','DISPLAY')}
    script=Path(__file__).with_name('blender_worker.py').resolve()
    log=directory/'render.log'
    with log.open('wb') as f:
        try:subprocess.run([exe,'--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',str(script),'--',str(data.resolve()),str(directory.resolve())],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=150)
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:
            tail=log.read_text(errors='replace')[-500:];raise RuntimeError(f'Blender render failed: {type(e).__name__}: {tail}') from e
    frames=sorted(directory.glob('frame_*.png'))
    if len(frames)!=count or any(p.stat().st_size<100 for p in frames):raise RuntimeError('Incomplete Blender image sequence')
    print(f'Blender Cycles rendered {count} frames',flush=True)
    return frames
