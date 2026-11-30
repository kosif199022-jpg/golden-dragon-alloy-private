"""Strict programmatic routes for the six five-book commands; no arbitrary CLI execution."""
from argparse import Namespace
import math
from . import upgrade_cli as cli
from .cli_metadata import MEDIA_NAMES,JAW_NAMES,AGE_NAMES,CLIP_NAMES,EMOTIONS


def _choice(options):
    def check(value):
        if not isinstance(value,str) or value not in options:raise ValueError('invalid option')
        return value
    return check

def _num(lo,hi,integer=False):
    def check(value):
        if type(value) not in ((int,) if integer else (int,float)) or not math.isfinite(value) or not lo<=value<=hi:
            raise ValueError('invalid numeric option')
        return value
    return check

def _text(value):
    if not isinstance(value,str) or len(value)>2000 or '\x00' in value:raise ValueError('invalid text')
    return value

def _bool(value):
    if type(value) is not bool:raise ValueError('boolean required')
    return value

ROUTES={
 'pen.shade':(cli._handle_shade,{'topic':(None,_choice(('five-elements-sphere','surface-metal','surface-glass','surface-fur','graphing-grid','nose-3sphere','lips-m','eye-catchlight','hair-band'))),'media':('graphite_2b',_choice(MEDIA_NAMES)),'paper':('bristol_smooth',_choice(('bristol_smooth','velour_suede'))),'size':(384,_num(128,768,True))}),
 'pen.manga':(cli._handle_manga,{'jaw':('oval',_choice(JAW_NAMES)),'yaw':(18.,_num(-65,65)),'pitch':(-6.,_num(-40,40)),'stylization':(1,_num(0,3,True)),'stage':(5,_num(1,5,True)),'size':(384,_num(128,768,True)),'no_seeking':(False,_bool),'emotion':('neutral',_choice(EMOTIONS)),'box_only':(False,_bool)}),
 'pen.anatomy':(cli._handle_anatomy,{'profile':('adult_male',_choice(AGE_NAMES)),'support_leg':('right',_choice(('left','right'))),'weight_shift':(.78,_num(0,1)),'mode':('contrapposto',_choice(('contrapposto','blocks','profile'))),'arm_abduction':(24.,_num(0,180))}),
 'pen.cartoon':(cli._handle_cartoon,{'premise':('Two characters misunderstand a sign',_text),'setup':('Wait, did you read the small print?',_text),'punchline':('It says push, not pull!',_text)}),
 'pen.practice':(cli._handle_practice,{'day':(1,_num(1,365,True))}),
 'pen.magic-ink-v2':(cli._handle_magic_ink_v2,{'clip':(None,_choice(CLIP_NAMES)),'seconds':(4.,_num(1,30)),'fps':(24,_num(12,60,True))}),
}

ROUTES.update({
 'pen.puzzle':(cli._handle_puzzle,{'reference':(None,_text),'cols':(10,_num(3,12,True)),'rows':(7,_num(3,10,True)),'upright':(False,_bool),'scramble':(False,_bool)}),
 'pen.speed-lines':(cli._handle_speed_lines,{'mode':('radial_focus',_choice(('radial_focus','parallel_motion'))),'size':(384,_num(128,768,True)),'count':(44,_num(1,128,True))}),
 'pen.analyze-ref':(cli._handle_analyze_ref,{'reference':(None,_text)}),
 'pen.master-stage':(cli._handle_master_stage,{'emotion':('determination',_choice(EMOTIONS)),'jaw':('home_base',_choice(JAW_NAMES)),'tile_size':(220,_num(64,384,True))}),
})

def dispatch(capability,params,*,approve_write=False):
    if capability not in ROUTES or not isinstance(params,dict):raise ValueError('unknown capability or params')
    handler,fields=ROUTES[capability]
    if set(params)-set(fields)-{'output'}:raise ValueError('unknown parameters')
    out=params.get('output','')
    if out!='':_text(out)
    writes=capability!='pen.practice' or bool(out)
    if writes and approve_write is not True:raise PermissionError('--approve-write required')
    if writes and not out:raise ValueError('output required')
    values={k:check(params.get(k,default)) for k,(default,check) in fields.items()}
    args=Namespace(**values,out=out,approve_write=approve_write)
    cli.preflight(args)
    return handler(args)
