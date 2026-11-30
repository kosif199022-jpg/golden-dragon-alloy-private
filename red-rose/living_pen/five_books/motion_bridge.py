"""Translate the supplied V75 motion envelopes to native articulated XYZ joints."""
import math
from .cli_metadata import CLIP_NAMES as CLIPS
from .. import magic_ink as native


def _rot(v,roll,yaw):
    import numpy as np
    x,y,z=v;a,b=math.radians(roll),math.radians(yaw)
    x,y=math.cos(a)*x-math.sin(a)*y,math.sin(a)*x+math.cos(a)*y
    return np.array([math.cos(b)*x+math.sin(b)*z,y,-math.sin(b)*x+math.cos(b)*z])


def motion_plan(clip,seconds=5,fps=24):
    if clip in native.CLIPS:return native.motion_plan(clip,seconds,fps)
    import numpy as np
    from .enhanced_magic_ink import enhanced_motion_plan
    source=enhanced_motion_plan(clip,seconds=seconds,fps=fps)
    rows=[]
    for i,d in enumerate(source['frames']):
        q=i/max(1,source['frames_count']-1)
        x=y=hip_roll=shoulder_roll=waist_yaw=shoulder_yaw=head_yaw=0.
        arm_angles=[12.,12.];foot=[0.,0.];lift=[0.,0.];contacts=[True,True]
        if clip=='contrapposto-shift':
            x=(d['plumb_line_s2_x']-192)*.35
            hip_roll=d['pelvis_tilt_deg'];shoulder_roll=d['shoulder_tilt_deg']
            y=2*abs(math.sin(math.pi*q))
        elif clip in ('locomotion-stride','running-sprint-fall'):
            x=(d['cog_forward_lead']-.14)*25;y=-d['pelvis_vertical_bob']*100
            for k,side in enumerate(('left','right')):
                stride=d[f'{side}_foot_stride_x'];swing=max(0,stride)
                foot[k]=swing*45;lift[k]=swing*35;contacts[k]=swing<1e-8
                arm_angles[k]=12+abs(d[f'{side}_arm_swing_x'])*130
            if clip=='running-sprint-fall':
                shoulder_roll=d['forward_fall_lean_deg']; y+=3
                arm_angles=[12+abs(d[f'{side}_arm_swing_x'])*240 for side in ('left','right')]
        elif clip=='arm-abduction-girdle':
            arm_angles=[d['arm_abduction_deg'],d['arm_abduction_deg']]
        elif clip=='manga-dynamic-turn':
            waist_yaw=d['waist_yaw_deg'];shoulder_yaw=d['shoulder_yaw_deg'];head_yaw=d['head_yaw_deg']
        elif clip=='cartoon-tweak-take':
            # Ease the source's abrupt beat changes, keep the delay and exaggeration.
            shoulder_roll=min(25,d['spring_follow_through'])*native.ease(min(1,q/.3))
            y=3*max(0,d['squash_stretch_factor']-1);x=shoulder_roll*.16
            arm_angles=[12+2*shoulder_roll,12+shoulder_roll*.4]
        pelvis=np.array([x,200+y,0.]);j={'pelvis':pelvis.tolist()}
        neck=pelvis+_rot((0,-125,0),shoulder_roll,waist_yaw)
        head=neck+_rot((0,-42,0),shoulder_roll,head_yaw)
        j['neck']=neck.tolist();j['head']=head.tolist()
        j['face_direction']=(head+_rot((15,0,10),0,head_yaw)).tolist()
        for k,side in enumerate(('left','right')):
            sign=(-1,1)[k]
            hip=pelvis+_rot((sign*17,0,0),hip_roll,0)
            ankle=np.array([sign*22+foot[k],439-lift[k],0.])
            knee=native.two_bone(hip[:2],ankle[:2],148,100,sign)
            shoulder=neck+_rot((sign*51,15,0),shoulder_roll,shoulder_yaw)
            if clip=='arm-abduction-girdle':
                shoulder=neck+_rot((sign*51,15,0),-sign*d['clavicle_elevation_deg'],0)
            angle=math.radians(arm_angles[k]);fore=angle+math.radians(4+max(0,arm_angles[k]-12)*.3)
            elbow=shoulder+_rot((sign*98*math.sin(angle),98*math.cos(angle),0),shoulder_roll,shoulder_yaw)
            wrist=elbow+_rot((sign*100*math.sin(fore),100*math.cos(fore),0),shoulder_roll,shoulder_yaw)
            for name,value in [('hip',hip),('knee',knee),('ankle',ankle),('shoulder',shoulder),('elbow',elbow),('wrist',wrist)]:j[f'{side}_{name}']=value.tolist()
        rows.append(dict(joints=j,contacts=contacts,lean=shoulder_roll,pelvis_x=x,
                         source_envelope=d,head_yaw_deg=head_yaw))
    driver=np.clip(-.17*np.gradient([r['pelvis_x'] for r in rows],1/fps)+1.5*np.array([r['lean'] for r in rows]),-15,15)
    for row,c,b in zip(rows,native.spring(driver,fps,9),native.spring(driver*.42,fps,12)):
        row.update(cloth=float(c),braid=float(b))
    return dict(style=native.STYLE['id'],clip=clip,fps=fps,frames=rows,source='five-books-v76')


def camera_offset(camera):
    from .cartoon_cinematography_school import CameraDirector
    if set(camera)-{'offset','subject_line','shot_positions'} or ('subject_line' in camera)!=('shot_positions' in camera):
        raise ValueError('invalid camera composition fields')
    if 'subject_line' in camera:
        line=camera['subject_line'];shots=camera['shot_positions']
        if not isinstance(line,list) or len(line)!=2 or not isinstance(shots,list) or not 1<=len(shots)<=64 or any(not isinstance(p,(list,tuple)) or len(p)!=2 for p in [*line,*shots]):
            raise ValueError('invalid camera composition points')
        result=CameraDirector.validate_180_rule(line[0],line[1],shots)
        if not result['valid']:raise ValueError('180-degree camera crossing')
    return camera.get('offset',[0,0])


def demo_scene(clip,seconds,fps):
    # Educational rig preview; native scene stroke IDs remain stable across frames.
    if clip not in CLIPS or type(fps) is not int or not 12<=fps<=60 or type(seconds) not in (int,float) or not math.isfinite(seconds) or not 1<=seconds<=30 or round(seconds*fps)>240:
        raise ValueError('invalid clip or duration')
    bones=[('pelvis','neck',125,9,[54,72,102]),('neck','head',42,6,[180,115,78])]
    for side in ('left','right'):
        for a,b,length,r,col in [('hip','knee',148,5,[45,64,94]),('knee','ankle',100,4,[45,64,94]),('shoulder','elbow',98,5,[171,101,73]),('elbow','wrist',100,4,[171,101,73])]:
            bones.append((side+'_'+a,side+'_'+b,length,r,col))
    strokes=[dict(id='bone_'+a+'_'+b,rig='figure',joint=a,end_joint=b,points=[[0,0],[length,0]],color=c,radius=r) for a,b,length,r,c in bones]
    # Head contour and nose-direction marker (new clips only).
    strokes.append(dict(id='head_outline',rig='figure',joint='head',end_joint='neck',points=[[0,-18],[-20,-12],[-24,0],[-20,12],[0,18],[20,12],[24,0],[20,-12],[0,-18]],color=[116,70,47],radius=2))
    if clip not in native.CLIPS:
        strokes.append(dict(id="face_marker",rig="figure",joint="head",end_joint="face_direction",points=[[0,0],[15,0]],color=[136,76,49],radius=2))
    return dict(version=1,width=240,height=320,fps=fps,frames=round(seconds*fps),background=[248,246,240],camera=dict(offset=[0,0],subject_line=[[0,0],[1,0]],shot_positions=[[0,1],[1,1]]),rigs=[dict(id='figure',clip=clip,origin=[120,45],scale=.49)],layers=[dict(id='figure',strokes=strokes)])
