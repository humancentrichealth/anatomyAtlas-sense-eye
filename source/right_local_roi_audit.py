"""Compare the cropped right duct defects to the scored physical aperture.
Copyright (c) 2026 Timothy Charles Holborn
CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""
from collections import defaultdict
from math import sqrt
from pathlib import Path
from itertools import chain
import json
import author

P=Path(__file__).resolve().parent
policy=json.loads((P/"section-plan-bilateral-transverse.json").read_bytes())
plane=policy["ducts"]["right"]["planeABCD"]
source=author.leaf("right-lacrimal-local")
vertices,faces=author.decode_geometry(source)
contours=author.section_contours((vertices,faces),plane)
region=next(c for c in contours if c["enclosedPositiveContour"])
axes=region["axes"]
lower,upper=region["boundsM"]

def envelope_distance(points):
    xyz=[]
    for axis,lo,hi in zip(axes,lower,upper):
        vals=[p[axis] for p in points]
        xyz.append(max(lo-max(vals),min(vals)-hi,0.))
    signs=[sum(q*v for q,v in zip(plane,p))+plane[3] for p in points]
    xyz.append(max(min(signs),-max(signs),0.))
    return sqrt(sum(x*x for x in xyz))

edges=defaultdict(list)
bad_faces=[]
for face in faces:
    ps=[vertices[i] for i in face]
    a,b,c=ps
    if len(set(ps))!=3 or sum(q*q for q in author.vcross(author.vsub(b,a),author.vsub(c,a)))<1e-30:
        bad_faces.append(ps)
    for u,v in ((a,b),(b,c),(c,a)):
        edges[tuple(sorted((u,v)))].append((u,v))

boundary=[edge for edge,incident in edges.items() if len(incident)==1]
nonmanifold=[edge for edge,incident in edges.items() if len(incident)>2]
unbalanced=[edge for edge,incident in edges.items() if len(incident)!=2 or incident[0]!=incident[1][::-1]]
def distances(entries):
    values=[envelope_distance(x) for x in entries]
    return dict(count=len(values),minimumAabbSeparationM=min(values,default=None),
                within0p2mmOfScoredAperture=sum(v<=.0002 for v in values))
proof=dict(scope="Conservative edge or triangle bounding-box separation from the actual native right cap loop in its dominant plane coordinates. Peripheral cut boundaries belong to the acquired tissue crop.",
    source=author.pin(source),selectedPlaneABCD=plane,actualPhysicalContour=region,
    croppedSourceTopology=author.inspect_leaf(source),boundary=distances(boundary),
    nonManifold=distances(nonmanifold),orientationOrIncidenceDefects=distances(unbalanced),degenerateTriangles=distances(bad_faces))
author.save(P/"right-lacrimal-sample-boundary-diagnostic.json",proof)
print(json.dumps({k:v for k,v in proof.items() if isinstance(v,dict) and "minimumAabbSeparationM" in v}))
