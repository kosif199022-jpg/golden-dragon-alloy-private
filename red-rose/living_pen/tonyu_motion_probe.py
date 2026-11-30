"""Bounded native Tonyu motion probe. Experimental; no registry promotion."""
from __future__ import annotations
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

COMPILER_COMMIT = '37555ff3a076b125168f454a8ecd35b944b683ac'
SOURCE = """native console;
native JSON;
native Math;
var frames=[];
for (var i=0;i<24;i++) {
    var phase=i*2*Math.PI/24;
    frames.push({frame:i,hip:0.5+0.015*Math.cos(phase*2),left:Math.sin(phase),right:-Math.sin(phase)});
}
console.log("LIVING_PEN_MOTION="+JSON.stringify(frames));
"""
OPTIONS = {"compiler":{"namespace":"user","outputFile":"js/concat.js",
                       "dependingProjects":[],"defaultSuperClass":None},"run":{}}

def validate_motion(rows):
    if not isinstance(rows, list) or len(rows) != 24:
        raise ValueError("expected exactly 24 motion samples")
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {'frame','hip','left','right'} or type(row['frame']) is not int or row['frame'] != i:
            raise ValueError("invalid motion sample")
        for key, bound in [('hip',(0.48,0.52)),('left',(-1,1)),('right',(-1,1))]:
            v=row[key]
            if type(v) not in (int,float) or not math.isfinite(v) or not bound[0]<=v<=bound[1]:
                raise ValueError("motion sample out of bounds")
        if abs(row['left']+row['right']) > 1e-9:
            raise ValueError("motion symmetry violated")
    return rows

def native_motion(compiler_dir, *, approve_execute=False):
    """Compile only the fixed source with an already provisioned official compiler.
    The caller must authorize execution and trust the isolated compiler checkout.
    Does not install packages, access the network or silently fall back.
    """
    if approve_execute is not True:
        raise PermissionError("native runtime execution requires approval")
    root=Path(compiler_dir).resolve(strict=True)
    git=shutil.which('git')
    node=shutil.which('node')
    if not git or not node or not (root/'index.js').is_file() or not (root/'node_modules').is_dir():
        raise RuntimeError("Tonyu compiler dependencies not ready")
    def run(args, cwd, timeout):
        return subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                              encoding='utf-8', errors='replace', timeout=timeout, check=True)
    if run([git,'rev-parse','HEAD'], root, 10).stdout.strip()!=COMPILER_COMMIT:
        raise RuntimeError("unqualified compiler commit")
    if run([git,'status','--porcelain','--untracked-files=no'], root, 10).stdout.strip():
        raise RuntimeError("compiler tracked files modified")
    with tempfile.TemporaryDirectory(prefix='living-pen-tonyu-') as temp:
        project=Path(temp)
        (project/'Main.tonyu').write_text(SOURCE, encoding='utf-8')
        (project/'options.json').write_text(json.dumps(OPTIONS), encoding='utf-8')
        (project/'js').mkdir()
        result=run([node,str(root/'index.js'),str(project),'-r'], root, 60)
        prefix='LIVING_PEN_MOTION='
        payload=[line[len(prefix):] for line in result.stdout.splitlines() if line.startswith(prefix)]
        if len(payload)!=1 or len(payload[0])>8192:
            raise RuntimeError("missing or oversized native motion result")
        return {'schema':'living-pen.motion-probe.v1','worker':'tonyu2',
                'compiler_commit':COMPILER_COMMIT,'native':True,
                'fps':24,'frames':validate_motion(json.loads(payload[0]))}
