"""Independent renderer replay of registered right duct companion trials.
Copyright (c) 2026 Timothy Charles Holborn
CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from math import sqrt
import subprocess
import sys
import json
P=Path(__file__).resolve().parent
S=P/"seal-right-lacrimal-precision"/"export"/"right-lacrimal-precision"
REPLAY=P/"supervisor"/"independent-native-cap-replay.py"
SYNTH=P.parents[2]
N=(.8335649113101068,.0500138946786064,.5501528414646705,.0101694919179833)
RIGHTS=dict(copyright="Copyright (c) 2026 Timothy Charles Holborn",license="CC BY-NC-ND 4.0",licenseUrl="https://creativecommons.org/licenses/by-nc-nd/4.0/")
TRIAL=P/"right-duct-geometry-sweep"
TRIAL.mkdir(exist_ok=True)

def tilted(b):
    a,c=1.0,.66
    x,y,z=.01469,-.00773,.00810
    d=-(a*x+b*y+c*z)+a*.032
    scale=sqrt(a*a+b*b+c*c)
    return tuple(q/scale for q in (a,b,c,d))

def examine(row):
    tag,plane,*variants=row
    source=variants[0] if variants else S
    native=subprocess.run([sys.executable,"-B",str(REPLAY),str(source.with_name(source.name+"-section-source.10d")),str(source.with_suffix(".sdfb")),*map(str,plane)],
       cwd=SYNTH,capture_output=True,encoding="utf-8",timeout=420)
    try:
        reply=json.loads(native.stdout)
    except json.JSONDecodeError:
        reply=dict(replayExit=native.returncode,replayOutput=native.stderr)
    groups=reply.get("connectedPositiveCapGroups",[])
    true_target=(len(groups)==1 and groups[0]["triangles"]>=350 and
        groups[0]["exactContourCentroids"]>=.94*groups[0]["triangles"] and len(reply["closedNativeContourAreasMm2"])==1)
    (TRIAL/(tag+".json")).write_text(json.dumps({**RIGHTS,"admitted":true_target,"descriptorReader":str(REPLAY),**reply},indent=2)+"\n",encoding="utf-8")
    print(tag,true_target,reply.get("rawLumenTriangles"),[(g["triangles"],g["exactContourCentroids"]) for g in groups],flush=True)


def transverse_stage():
    import author
    side="right"
    key="right-lacrimal-transverse"
    rows,mesh=author.anatomical_blocks((side,),False,repair=True)
    mesh=author.native_regional_crop(rows,mesh,side,"lacrimal")
    bounds=[[ -.0215,-.023,.002 ],[ -.0125,.002,.0126 ]]
    args=(f'{{mesh:{mesh},entity_iri:"{author.ASSET}",wall_iri:"{author.WALL}",'
          f'lumen_iri:"{author.CAVITIES["lacrimal"]}",resolution:48,padding:0.004,narrow_band_voxels:4.0,'
          f'refinement_bounds:{json.dumps(bounds)}}}')
    rows.append(author.invoke("precision","manifold.seal_sdf_brick_10d",args))
    author.execute_vibe(P/("seal-"+key),author.source(rows,{
        key+"-section-source.10d":"precision.asset",key+".sdfb":"precision.field"}),key+".hmc")

def exact_transverse(previous=False):
    import author
    samples=[
      ("upper-sac",(14.57,-4.82,8.18),(.045,-.998,-.052)),
      ("sac",(14.69,-7.60,8.11),(.046,-.995,-.103)),
      ("sac-outflow",(14.83,-10.51,7.60),(.052,-.976,-.205)),
      ("midduct",(15.15,-13.71,6.69),(.047,-.957,-.289)),
      ("lower-duct",(15.13,-16.62,5.76),(-.087,-.962,-.260)),
      ("infraorbital",(14.58,-19.62,5.13),(-.234,-.953,-.171)),
    ]
    sources=[P/"seal-right-lacrimal-transverse"/"export"/"right-lacrimal-transverse"]
    if previous:
        sources=[P/"seal-right-lacrimal-local"/"export"/"right-lacrimal-local",S]
    candidates=[]
    for source in sources:
        for tag,centre,normal in samples:
            xyz=author.global_point("right",tuple(v*.001 for v in centre))
            n=author.unit(normal)
            plane=(*n,-sum(a*b for a,b in zip(n,xyz)))
            candidates.append((source.name+"-"+tag,plane,source))
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(examine,candidates))

if __name__=="__main__":
    if len(sys.argv)>1:
        if sys.argv[1]=="seal-transverse":
            transverse_stage()
            exact_transverse()
        elif sys.argv[1]=="transverse-existing":
            exact_transverse(previous=True)
        else:
            raise ValueError("Unknown right duct trial")
        sys.exit(0)
    candidates=[(f"offset-{label}",N[:3]+(N[3]+delta,)) for label,delta in (("plus-04",.0004),("minus-04",-.0004),("plus-08",.0008),("minus-08",-.0008))]
    candidates.extend((f"tilt-{label}",tilted(angle)) for label,angle in (("positive-14",.14),("positive-24",.24),("positive-36",.36),("negative-11",-.11),("negative-22",-.22)))
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(examine,candidates))
