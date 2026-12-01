"""Translate the supplied V75 motion envelopes to native articulated XYZ joints."""
import math
from .cli_metadata import CLIP_NAMES as CLIPS
from .. import magic_ink as native


def _rot(v,roll,yaw):
    import numpy as np
    x,y,z=v;a,b=math.radians(roll),math.radians(yaw)
    x,y=math.cos(a)*x-math.sin(a)*y,math.sin(a)*x+math.cos(a)*y
    return np.array([math.cos(b)*x+math.sin(b)*z,y,-math.sin(b)*x+math.cos(b)*z])


GAITS={
    # step length L (rig units), stance fraction, cycles per second, foot lift, pelvis bob, arm swing deg, elbow bend deg
    'locomotion-stride':dict(L=80.,stance=.6,cadence=1.,lift=34.,bob=5.,arm=24.,elbow=12.,lean=3.,base=199.),
    'running-sprint-fall':dict(L=120.,stance=.35,cadence=1.4,lift=72.,bob=9.,arm=48.,elbow=78.,lean=None,base=206.),
}
PAN_LIMIT_RIG=520.  # camera offset is bounded to 256 px at the default 0.49 rig scale
DRIFT_LIMIT_RIG=160.


def gait_layout(clip,seconds):
    """Step length, world travel and tracking pan for a planted-foot profile gait."""
    g=GAITS[clip];cycles=g['cadence']*seconds
    L=min(g['L'],(PAN_LIMIT_RIG+DRIFT_LIMIT_RIG)/(2*cycles))
    travel=2*L*cycles
    pan=min(travel,PAN_LIMIT_RIG)
    # world start chosen so the tracked figure stays centred; any untracked drift is split evenly
    return dict(L=L,cycles=cycles,travel=travel,pan=pan,start=-(travel-pan)/2)


def _gait_frame(clip,i,n,fps,lean_deg):
    """Profile walk/run on a world floor: stance feet are planted exactly, swing feet arc forward.

    Disney/Williams walk keys: contact, down, passing, up; arms counter the legs; the pelvis dips
    just after each contact. Pure kinematics, exact bone lengths through native two_bone.
    """
    import numpy as np
    g=GAITS[clip];lay=gait_layout(clip,n/fps);L=lay['L'];s=g['stance']
    t=i/fps*g['cadence']                       # cycles elapsed
    v=2*L                                      # world advance per cycle
    px=lay['start']+v*t
    step=(2*t)%1
    bob=g['bob']*math.cos(2*math.pi*(step-.12))   # +y is down on screen
    pelvis=np.array([px,g['base']+bob,0.])
    roll=lean_deg
    neck=pelvis+_rot((0,-125,0),roll,0)
    head=neck+_rot((0,-42,0),roll*.5,0)
    j={'pelvis':pelvis.tolist(),'neck':neck.tolist(),'head':head.tolist(),'face_direction':(head+np.array([15.,0,0])).tolist()}
    contacts=[];phases=[]
    for k,side in enumerate(('left','right')):
        z=(-1,1)[k]*17.
        phi=(t+.5*k)%1;cyc=math.floor(t+.5*k)
        if phi<s:                               # stance: planted where it landed
            land=lay['start']+v*(cyc-.5*k)+L*s
            ax,ay,contact=land,439.,True
        else:                                   # swing: smooth arc to the next landing
            u=(phi-s)/(1-s);e=u*u*(3-2*u)
            start=lay['start']+v*(cyc-.5*k)+L*s
            ax=start+2*L*e;ay=439.-g['lift']*math.sin(math.pi*u);contact=False
        hip=pelvis+np.array([0.,0.,z])
        knee=native.two_bone(hip[:2],np.array([ax,ay]),148,100,1,1.)
        knee=np.array([knee[0],knee[1],z])
        j[side+'_hip']=hip.tolist();j[side+'_knee']=knee.tolist();j[side+'_ankle']=[ax,ay,z]
        # arm swings opposite to the same-side leg
        # same-side arm mirrors the foot's offset from the pelvis (contralateral swing)
        theta=-math.radians(g['arm'])*max(-1.,min(1.,(ax-px)/(L*s)))
        shoulder=neck+_rot((0,15,z*1.2),roll,0)
        bend=math.radians(g['elbow'])
        elbow=shoulder+_rot((98*math.sin(theta),98*math.cos(theta),0),roll,0)
        wrist=elbow+_rot((100*math.sin(theta+bend),100*math.cos(theta+bend),0),roll,0)
        j[side+'_shoulder']=shoulder.tolist();j[side+'_elbow']=elbow.tolist();j[side+'_wrist']=wrist.tolist()
        contacts.append(contact);phases.append(round(phi,4))
    return j,contacts,px,phases


def motion_plan(clip,seconds=5,fps=24):
    if clip in native.CLIPS:return native.motion_plan(clip,seconds,fps)
    import numpy as np
    from .enhanced_magic_ink import enhanced_motion_plan
    source=enhanced_motion_plan(clip,seconds=seconds,fps=fps)
    if clip in GAITS:
        rows=[];n=source['frames_count']
        for i,d in enumerate(source['frames']):
            lean=GAITS[clip]['lean'] if GAITS[clip]['lean'] is not None else d['forward_fall_lean_deg']
            j,contacts,px,phases=_gait_frame(clip,i,n,fps,lean)
            rows.append(dict(joints=j,contacts=contacts,lean=lean,pelvis_x=px,view='profile',
                             gait_phase=phases,source_envelope=d,head_yaw_deg=0.))
        speed=np.gradient([r['pelvis_x'] for r in rows],1/fps)
        driver=np.clip(-.02*(speed-speed.mean())+1.5*np.array([r['lean'] for r in rows])*.2,-15,15)
        for row,c,b in zip(rows,native.spring(driver,fps,9),native.spring(driver*.42,fps,12)):
            row.update(cloth=float(c),braid=float(b))
        return dict(style=native.STYLE['id'],clip=clip,fps=fps,frames=rows,source='five-books-v76',
                    view='profile',gait=dict(GAITS[clip],**gait_layout(clip,seconds)))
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
    offset=[0,0]
    if clip in GAITS:
        # tracking camera: a linear pan cancels the average walk travel, the floor stays world-fixed
        offset=[round(.49*gait_layout(clip,seconds)['pan'],6),0]
        strokes.append(dict(id='floor_line',points=[[-20,45+.49*439+2],[520,45+.49*439+2]],color=[176,164,146],radius=1.2,
                            travel=[0,0]))
    return dict(version=1,width=240,height=320,fps=fps,frames=round(seconds*fps),background=[248,246,240],camera=dict(offset=offset,subject_line=[[0,0],[1,0]],shot_positions=[[0,1],[1,1]]),rigs=[dict(id='figure',clip=clip,origin=[120,45],scale=.49)],layers=[dict(id='figure',strokes=strokes)])
