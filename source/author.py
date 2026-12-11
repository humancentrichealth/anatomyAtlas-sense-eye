"""Wave 73 bilateral ocular and optic pathway reference, adapted from the Wave 62 adult and later joint golden producers.
Copyright (c) 2026 Timothy Charles Holborn
CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from math import sin, cos, pi, sqrt, exp, dist, acos, degrees
from pathlib import Path
from struct import unpack_from, iter_unpack
from importlib.util import spec_from_file_location, module_from_spec
from functools import lru_cache
import io
import json
import os
import re
import subprocess
import sys
sys.dont_write_bytecode=True


def sha(path):
    with Path(path).open("rb") as stream:
        from hashlib import file_digest
        return file_digest(stream,"sha256").hexdigest()

def native(args, log, check=True):
    if sha(SYNTH) != SYNTH_SHA:
        raise RuntimeError("Pinned Synth executable digest changed")
    env = dict(os.environ,SYNTH_INPUT_ROOT=r"C:\github",SYNTH_OUTPUT_ROOT=str(HERE))
    result = subprocess.run([str(SYNTH),*map(str,args)],cwd=HERE,env=env,
                            capture_output=True,encoding="utf-8",timeout=2400)
    log.write_text(result.stdout+"\n"+result.stderr,encoding="utf-8")
    if check and result.returncode:
        raise RuntimeError(f"Pinned Synth failed ({result.returncode}), see {log}")
    return result

def invoke(name, operation, args):
    return f'let {name} = capability.invoke("hypermedia.{operation}", {args});'

def source(blocks, resources, inputs=()):
    files=[f'{{key:"{filename}",resource:{resource}}}' for filename,resource in resources.items()]
    files += [f'{{key:"{name}",kind:"{kind}",input:"{name}"}}' for name,kind in inputs]
    return "\n".join([*blocks,"let mut asset = {files:["+",\n".join(files)+"]};",""])

def preflight(vibe):
    denied = r'boolean_3d"\s*,\s*\{[^}]*op\s*:\s*"union"|seal_leaf_assembly_10d|compile_vertebrate_anatomy_10d|import_mesh|fovea_cutter|scale\s*:\s*\[\s*-\d'
    if re.search(denied,vibe):
        raise RuntimeError("Generated Vibe contains a forbidden operation")

def execute_vibe(folder,vibe,out,inputs=()):
    folder.mkdir(parents=True,exist_ok=True)
    preflight(vibe)
    file=folder/"source.vibe"
    if file.exists() and file.read_text(encoding="utf-8") != vibe:
        raise RuntimeError(f"Retain existing source and use a new run: {file}")
    if (folder/out).exists():
        if not (folder/"export").is_dir():
            raise RuntimeError(f"Existing native bundle lacks its export: {folder/out}")
        return
    file.write_text(vibe,encoding="utf-8")
    args=["produce","--profile","files","--quality-profile","production16","--source",file]
    for key,kind,path in inputs:
        args.extend(["--input",key,kind,path])
    native([*args,"--out",folder/out,"--export-dir",folder/"export"],folder/"produce.log")

def inspect_leaf(path):
    raw = path.read_bytes()
    if raw[:6] != b"10d\0\2\0":
        raise RuntimeError(f"Expected v2 10D: {path}")
    table, count = unpack_from("<II", raw, 56)
    sections = {}
    for row in range(table, table + count*24, 24):
        offset, length = unpack_from("<II", raw, row+4)
        sections[raw[row]] = raw[offset:offset+length]
    identity = sections[15]
    typed = {unpack_from("<H", identity, row+8)[0]
             for row in range(112, len(identity), 48)}
    mesh = sections[1]
    flags, vertices, triangles = unpack_from("<HxxII", mesh)
    end = 40 + 6*vertices
    points = list(iter_unpack("<HHH", mesh[40:end]))
    faces = [tuple(points[index] for index in tri)
             for tri in iter_unpack("<HHH" if flags & 1 else "<III", mesh[end:])]
    edges = Counter()
    directed = Counter()
    incident = defaultdict(list)
    for index, (a, b, c) in enumerate(faces):
        for vertex in (a, b, c):
            incident[vertex].append(index)
        for edge in ((a,b), (b,c), (c,a)):
            edges[tuple(sorted(edge))] += 1
            directed[edge] += 1
    pending = set(range(len(faces)))
    shells = []
    while pending:
        active = [pending.pop()]
        six_volume = 0
        size = 0
        while active:
            i = active.pop()
            a, b, c = faces[i]
            size += 1
            six_volume += (a[0]*(b[1]*c[2]-b[2]*c[1])
                           - a[1]*(b[0]*c[2]-b[2]*c[0])
                           + a[2]*(b[0]*c[1]-b[1]*c[0]))
            for point in (a, b, c):
                for neighbor in incident[point]:
                    if neighbor in pending:
                        pending.remove(neighbor)
                        active.append(neighbor)
        shells.append({"triangles": size, "signedSixVolumeQuantized": six_volume})
    return {
        "meshTriangles": triangles, "meshVertices": vertices,
        "coordinateWeldedVertices": len(set(points)), "coordinateWeldedEdges": len(edges),
        "coordinateWeldedEulerCharacteristic": len(set(points))-len(edges)+triangles,
        "hasHolo": 0x306 in typed, "hasSdfb": 0x307 in typed and 0x18 in sections,
        "hasCbld": 0x305 in typed, "hasSkl2": 0x10 in sections, "hasAref": 0x301 in typed,
        "boundaryEdges": sum(n == 1 for n in edges.values()),
        "nonmanifoldEdges": sum(n > 2 for n in edges.values()),
        "unbalancedEdges": sum(directed[a,b] != directed[b,a] for a,b in edges),
        "degenerateFaces": sum(len(set(face)) < 3 for face in faces),
        "shells": sorted(shells, key=lambda shell: abs(shell["signedSixVolumeQuantized"]), reverse=True),
    }

def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps({**RIGHTS,**data},indent=2)+"\n",encoding="utf-8")

def sha_mesh(path):
    raw=path.read_bytes()
    table,count=unpack_from("<II",raw,56)
    for row in range(table,table+count*24,24):
        if raw[row]==1:
            offset,length=unpack_from("<II",raw,row+4)
            return sha256(raw[offset:offset+length]).hexdigest()
    raise RuntimeError(f"No inline mesh in {path}")

def decode_geometry(path):
    raw=path.read_bytes()
    table,count=unpack_from("<II",raw,56)
    entry=next(row for row in range(table,table+count*24,24) if raw[row]==1)
    offset,length=unpack_from("<II",raw,entry+4)
    mesh=raw[offset:offset+length]
    flags,_,nv,nt,*bounds=unpack_from("<HHII6f",mesh)
    end=40+nv*6
    coords=[tuple(lo+(hi-lo)*k/65535 for lo,hi,k in zip(bounds[:3],bounds[3:],vertex))
            for vertex in iter_unpack("<HHH",mesh[40:end])]
    faces=list(iter_unpack("<HHH" if flags&1 else "<III",mesh[end:]))
    if len(faces)!=nt:
        raise RuntimeError(f"Unexpected section mesh layout for {path}")
    return coords,faces

def section_contours(mesh, plane):
    points, faces = mesh
    distances=[sum(a*b for a,b in zip(p,plane))+plane[3] for p in points]
    pivot=max(range(3),key=lambda i:abs(plane[i]))
    u,v=[i for i in range(3) if i != pivot]
    links=defaultdict(set)
    for a,b,c in faces:
        cross=[]
        for i,j in ((a,b),(b,c),(c,a)):
            di,dj=distances[i],distances[j]
            if (di < 0)==(dj < 0):
                continue
            t=di/(di-dj)
            cross.append(tuple(round(points[i][k]+t*(points[j][k]-points[i][k]),8) for k in (u,v)))
        if len(cross)==2 and cross[0] != cross[1]:
            a,b=cross
            links[a].add(b)
            links[b].add(a)
    if any(len(adj)!=2 for adj in links.values()):
        raise ValueError("Non-closed section intersection")
    unseen=set(links)
    rings=[]
    while unseen:
        first=unseen.pop()
        ring=[first]
        prev,current=first,min(links[first])
        while current != first:
            unseen.remove(current)
            ring.append(current)
            prev,current=current,next(p for p in links[current] if p!=prev)
        rings.append(ring)
    def inside(point, ring):
        x,y=point
        return sum((a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
                   for a,b in zip(ring,ring[1:]+ring[:1]))%2
    results=[]
    for ring in rings:
        nested=sum(inside(ring[0],other) for other in rings if other is not ring)%2==1
        area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring,ring[1:]+ring[:1])))/(2*abs(plane[pivot]))
        mins=[min(p[k] for p in ring) for k in range(2)]
        maxs=[max(p[k] for p in ring) for k in range(2)]
        results.append(dict(enclosedPositiveContour=nested,areaM2=area,
                            axes=[u,v],boundsM=[mins,maxs],vertices=len(ring)))
    return sorted(results,key=lambda row:-row["areaM2"])

def pin(path):
    return {"path":path.resolve().as_posix(),"sha256":sha(path),"bytes":path.stat().st_size}

def write_doc(run, name, content):
    path=run/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(content,encoding="utf-8")

def read_cbor(stream):
    # QBDL v1 writes a definite-length CBOR footer.
    def take(count):
        data = stream.read(count)
        if len(data) != count:
            raise ValueError("Truncated CBOR footer")
        return data

    header = take(1)[0]
    kind, extra = divmod(header, 32)
    if extra >= 28:
        raise ValueError("Unsupported CBOR header")
    value = extra if extra < 24 else int.from_bytes(take(1 << (extra - 24)), "big")
    if kind == 0:
        return value
    if kind == 1:
        return -1 - value
    if kind == 2:
        return take(value)
    if kind == 3:
        return take(value).decode("utf-8")
    if kind == 4:
        return [read_cbor(stream) for _ in range(value)]
    if kind == 5:
        return {read_cbor(stream): read_cbor(stream) for _ in range(value)}
    if kind == 7 and extra in (20, 21, 22):
        return {20: False, 21: True, 22: None}[extra]
    raise ValueError("Unsupported CBOR type in package index")

def verify_hmc_members(bundle, export, names):
    """Verify native bundle contents against their indexed and exported bytes."""
    verified = {}
    with bundle.open("rb") as stream:
        header = stream.read(64)
        version, flags, count, start, size, total = unpack_from("<HHIQQQ", header, 4)
        if header[:4] != b"QBDL" or version != 1 or total != bundle.stat().st_size or start+size != total:
            raise RuntimeError(f"Invalid QBDL bundle structure: {bundle}")
        stream.seek(start)
        index = io.BytesIO(stream.read(size))
        rows = read_cbor(index)
        entries = {row["key"]:row for row in rows}
        if count != len(entries) or index.tell() != size:
            raise RuntimeError(f"Invalid QBDL member index: {bundle}")
        for name in names:
            key = "outputs/" + name
            row = entries[key]
            offset,length = row["offset"],row["length"]
            if offset < 64 or offset%(4096 if flags & 1 else 64) or offset+length > start:
                raise RuntimeError(f"Invalid QBDL member extent: {key}")
            stream.seek(offset)
            data = stream.read(length)
            digest = sha256(data).hexdigest()
            if digest != bytes(row["sha256"]).hex() or digest != sha(export/name):
                raise RuntimeError(f"QBDL member digest mismatch: {key}")
            verified[key] = digest
    return verified

def vibe_data(obj):
    return re.sub(r'"([A-Za-z_][A-Za-z_0-9]*)":', r'\1:', json.dumps(obj,separators=(",",":")))

def sq(value):
    return json.dumps(value,ensure_ascii=False)

def claim(iri, predicate, obj):
    return f"<{iri}> {predicate} {obj} .\n"

def q_hash(iri):
    value=0xcbf29ce484222325
    for char in iri.encode("utf-8"):
        value=((value^char)*0x100000001b3)&0xffffffffffffffff
    return value&0x0fffffffffffffff

def decode_field(field):
    from itertools import product
    from functools import lru_cache
    raw=field.read_bytes()
    version,encoding,count=unpack_from("<HBxI",raw,4)
    if raw[:4]!=b"SDFB" or version not in (2,3) or encoding!=1:
        raise ValueError("Unrecognized native sparse signed field")
    origin=unpack_from("<3f",raw,12)
    basis=unpack_from("<3f",raw,24)
    scale=unpack_from("<f",raw,36)[0]
    stride=(len(raw)-64)//count
    bricks={}
    for byte in range(64,len(raw),stride):
        x,y,z,level=unpack_from("<IIIB",raw,byte)
        bricks[(level,x,y,z)]=byte+64
    top=max(row[0] for row in bricks)
    shape=tuple((n*8-1)*2**top+1 for n in unpack_from("<3I",raw,40))
    spacing=tuple(d/2**top for d in basis)
    @lru_cache(maxsize=180000)
    def sdf(index,level=top):
        x,y,z=index
        key=(level,x//8,y//8,z//8)
        if key in bricks:
            return unpack_from("<h",raw,bricks[key]+2*(x%8+8*(y%8)+64*(z%8)))[0]*scale
        if level==0:
            return 32767*scale
        axes=[[(v//2,1.)] if not v%2 else [(v//2,.5),(v//2+1,.5)] for v in index]
        return sum(wx*wy*wz*sdf((i,j,k),level-1) for (i,wx),(j,wy),(k,wz) in product(*axes))
    def metres(p):
        return tuple(o+i*d for i,o,d in zip(p,origin,spacing))
    def index(p):
        return tuple(max(0,min(n-1,round((w-o)/d))) for w,o,d,n in zip(p,origin,spacing,shape))
    return shape, spacing, sdf, metres, index

def flood_14(start, shape, signed, metres, permitted=lambda p:True, target=None):
    from collections import deque
    from itertools import product
    if signed(start)<=0:
        raise RuntimeError(f"Signed flood seed is not positive: {metres(start)}")
    axial=[tuple(sign*j for j in edge) for edge in product((0,1),repeat=3) if any(edge) for sign in (-1,1)]
    queued=deque((start,)); prev={start:None}
    boundary=False
    while queued:
        point=queued.popleft()
        boundary|=any(i in (0,n-1) for i,n in zip(point,shape))
        if point==target:
            path=[point]
            while prev[path[-1]] is not None:
                path.append(prev[path[-1]])
            return dict(reachedTarget=True,visited=len(prev),pathM=[metres(p) for p in path[::-1]])
        for edge in axial:
            candidate=tuple(i+d for i,d in zip(point,edge))
            if (candidate not in prev and all(0<=i<n for i,n in zip(candidate,shape))
                    and permitted(metres(candidate)) and signed(candidate)>0):
                prev[candidate]=point
                queued.append(candidate)
    pts=[metres(p) for p in prev]
    extrema=[tuple(f(p[c] for p in pts) for c in range(3)) for f in (min,max)]
    return dict(reachedTarget=False,visited=len(prev),boundaryEscape=boundary,boundsM=extrema)

def bind(run, pairs):
    bindings=[]
    for key,kind,path in pairs:
        alias=f"bound-{len(bindings)}"+Path(key).suffix
        bindings.append((key,kind,alias,path))
    blocks=HEADER.copy()
    files=[f'{{key:{sq(key)},kind:{sq(kind)},input:{sq(alias)}}}' for key,kind,alias,_ in bindings]
    vibe="\n".join([*blocks, "let mut asset = {files:["+",\n".join(files)+"]};",""])
    execute_vibe(run,vibe,SLUG+".hmc",[(a,k,p) for _,k,a,p in bindings])
    return [row[0] for row in bindings]

def sparql(run,vault,statement,tag,limit=320):
    result=native(["sparql","--vault",vault,"--query",statement,"--format","json","--limit",limit],run/(tag+".log"))
    return json.loads(result.stdout)["bindings"]

HERE=Path(__file__).resolve().parent
ANATOMY=Path('C:/github/anatomy')
PRIOR=Path('C:/github/synth/production/anatomy-wave61/sense-eye-globe-r2')
SYNTH=Path('C:/github/synth/target-prod/debug/synth.exe')
SYNTH_SHA='8f482ddbda9bf10644d927b88e6f6a25159f6f4ace2f8bcd087a06382a177e04'
SLUG='adult-bilateral-ocular-globes-optic-nerves-optic-chiasm-optic-tracts-and-lacrimal-drainage-skl2'
ASSET='urn:qualia:anatomy:medical-atlas:sensory:adult-reference:'+SLUG+':r3'
JOB='SENSE-EYE'
PRODUCER='w73-p8-sense-bilateral-eye-ear-pathways'
CAVITIES={k:ASSET+'#'+v for k,v in {
 "aqueous":"bilateral-anterior-posterior-aqueous-chamber-lumen",
 "vitreous":"bilateral-vitreous-chamber-lumen",
 "lacrimal":"bilateral-nasolacrimal-duct-conduit-lumen",
}.items()}
WALL=ASSET+"#registered-corneoscleral-neural-and-lacrimal-wall"
NEUTRAL=ASSET+"#unassigned-mixed-ocular-section-control"
RIGHTS={'copyright':'Copyright (c) 2026 Timothy Charles Holborn','license':'CC BY-NC-ND 4.0','licenseUrl':'https://creativecommons.org/licenses/by-nc-nd/4.0/'}
HEADER=['// '+RIGHTS['copyright'],'// '+RIGHTS['license']+' '+RIGHTS['licenseUrl'],'requires [capability("capability.invoke")];']
NS='https://schema.qualiadb.org/medical-atlas#'
PRIMARY_KEY="primary-repaired"
MEMBER='outputs/'+SLUG+'.10d'
NOTICE="# "+RIGHTS['copyright']+"\n# "+RIGHTS['license']+" "+RIGHTS['licenseUrl']+"\n"
from source_chart import orbital_rings,section_rings,AQUEOUS_PROFILE,VITREOUS_PROFILE,DRAINAGE,DRAINAGE_LUMEN

SIDES={"right":-1,"left":1}
# Positive X is left, positive Y superior and positive Z anterior. All authored geometry in metres.
IPD=.064
PRE=[
 (-.02315,.02640,-.0034,.00148,.00128),(-.025,.0258,-.0033,.00163,.00150),
 (-.028,.0252,-.0030,.00182,.00161),(-.031,.0237,-.0025,.00194,.00168),
 (-.034,.0220,-.0020,.00191,.00170),(-.037,.0207,-.0018,.00185,.00168),
 (-.040,.0200,-.0018,.00176,.00158),(-.043,.0183,-.0020,.00165,.00145),
 (-.046,.0150,-.0022,.00162,.00140),(-.049,.0110,-.0024,.00172,.00145),
 (-.05278,.0066,-.00265,.00173,.00150),
]
POST=[
 (-.06318,.0068,-.0029,.00179,.00136),(-.0648,.0075,-.0028,.00185,.00145),
 (-.067,.0097,-.0025,.00190,.00151),(-.071,.0130,-.0018,.00189,.00154),
 (-.075,.0174,-.0010,.00182,.00156),(-.079,.0220,-.00025,.00178,.00149),
 (-.084,.0271,.0004,.00161,.00143),(-.088,.0303,.0009,.00148,.00130),
]
CHIASM=[
 (-.063,.0048,-.00280,.0049,.00176),(-.062,.0045,-.00275,.0067,.00188),
 (-.060,.0040,-.00275,.0080,.00210),(-.058,.0034,-.00270,.0088,.00215),
 (-.056,.0038,-.00265,.0083,.00210),(-.054,.0045,-.00265,.0071,.00195),
 (-.053,.0050,-.00265,.0057,.00177),
]

def loft(name,rings):
    return invoke(name,"manifold.loft","{sections:"+vibe_data(rings)+',interpolation:"linear",caps:true}')

def place(rings,side):
    sign=SIDES[side]
    return [[(sign*(IPD/2-x),y,z) for x,y,z in (ring if sign==-1 else ring[::-1])] for ring in rings]

def eye_blocks(side,templates):
    outer,aqueous,vitreous=templates
    rows=[loft(side+"_orbit",place(outer,side)),loft(side+"_aqueous_cut",place(aqueous,side)),
          loft(side+"_vitreous_cut",place(vitreous,side))]
    rows.append(invoke(side+"_sculpt","manifold.boolean_3d",f'{{a:{side}_orbit,b:{side}_aqueous_cut,op:"difference"}}'))
    rows.append(invoke(side+"_wall","manifold.boolean_3d",f'{{a:{side}_sculpt,b:{side}_vitreous_cut,op:"difference"}}'))
    return rows

def tube_rings(stations,sign=1,segments=36):
    rings=[]
    for z,x,y,rx,ry in sorted(stations):
        rings.append([(round(sign*x+rx*cos(2*pi*k/segments),9),round(y-ry*sin(2*pi*k/segments),9),z) for k in range(segments)])
    return rings

def hub_rings():
    rings=[]
    for z,mid,y,rx,ry in CHIASM:
        rings.append([(round(rx*cos(2*pi*k/48),9),round(y-ry*sin(2*pi*k/48)*(0.89+0.11*cos(4*pi*k/48)),9),z) for k in range(48)])
    return rings

@lru_cache(maxsize=2)
def anatomy_templates(repair):
    outer=list(orbital_rings(repair_terminal_rim=repair))
    aqueous=list(section_rings([(z,x,y,rx*.94,ry*.94,a) for z,x,y,rx,ry,a in AQUEOUS_PROFILE],"z",72,.041))
    vitreous=list(section_rings([(z,x,y,rx*.95,ry*.95,a) for z,x,y,rx,ry,a in VITREOUS_PROFILE],"z",48,0.))
    return outer,aqueous,vitreous

def anatomical_blocks(sides,full,repair=False):
    outer,aqueous,vitreous=anatomy_templates(repair)
    rows=HEADER.copy()
    parts=[]
    for side in sides:
        rows.extend(eye_blocks(side,(outer,aqueous,vitreous)))
        parts.append(side+"_wall")
    if full:
        for side,sign in SIDES.items():
            rows.append(loft(side+"_optic_nerve",tube_rings(PRE,sign)))
            rows.append(loft(side+"_optic_tract",tube_rings(POST,sign)))
            parts.extend((side+"_optic_nerve",side+"_optic_tract"))
        rows.append(loft("optic_chiasm",hub_rings()))
        parts.append("optic_chiasm")
    if len(parts)==1:
        return rows,parts[0]
    args="{parts:["+','.join(f'{{key:"{part}",mesh:{part},shading:"smooth"}}' for part in parts)+"]}"
    rows.append(invoke("atlas_mesh","manifold.sweep_assembly_profile",args))
    return rows,"atlas_mesh.mesh"

def rig_entries():
    entries=[(ASSET,None,0),(ASSET+"#orbit-frame",0,0)]
    for side in SIDES:
        parent=len(entries)
        entries.extend(((ASSET+"#"+side+"-globe-vergence",1,.16),
            (ASSET+"#"+side+"-optic-disc",parent,0),(ASSET+"#"+side+"-intraorbital-optic-nerve",parent+1,0),
            (ASSET+"#"+side+"-optic-canal",parent+2,0),(ASSET+"#"+side+"-lacrimal-sac",1,0),
            (ASSET+"#"+side+"-nasolacrimal-outlet",parent+4,0)))
    parent=len(entries)
    entries.extend(((ASSET+"#optic-chiasm",1,0),(ASSET+"#right-optic-tract",parent,0),(ASSET+"#left-optic-tract",parent,0)))
    entries.extend((iri,1,0) for iri in CAVITIES.values())
    return [dict(iri=iri,swing_twist_rad=[ang,ang,-ang,ang],**({"parent":p} if p is not None else {})) for iri,p,ang in entries]


def native_regional_crop(rows,mesh,side,kind):
    # Planes in the fixed bilateral coordinate frame, individually outside the tracked lumen.
    center=SIDES[side]*IPD/2
    if kind=="aqueous":
        bounds=((center-.0078,center+.0078),(-.0078,.0078),(.0058,.0140))
    elif kind=="vitreous":
        bounds=((center-.0118,center+.0118),(-.0118,.0118),(-.0124,.014))
    else:
        x=sorted(SIDES[side]*(IPD/2-v) for v in (.0102,.0203))
        bounds=(x,(-.0253,.0036),(.0000,.0125))
    for axis,(lo,hi) in enumerate(bounds):
        for sense,value in ((-1,lo),(1,hi)):
            offset=[0.,0.,0.]
            offset[axis]=value
            normal=[0.,0.,0.]
            normal[axis]=sense
            name="local_"+str(len(rows))
            opts="{mesh:"+mesh+",plane_origin:"+json.dumps(offset)+",plane_normal:"+json.dumps(normal)+",clear_outer:true,fill_cap:true}"
            rows.append(invoke(name,"manifold.bisect_plane",opts))
            mesh=name
    return mesh


def stage(key):
    # Numeric global field captures the complete physical primary. Local registered copy supplies regional typed picks.
    full=key in ("primary","primary-repaired")
    side,scope=key.split("-",1) if not full else ("both","aqueous")
    rows,mesh=anatomical_blocks(tuple(SIDES) if full else (side,),full,repair=key.endswith(("-repaired","-precision","-local")))
    dims=56 if full or scope in ("aqueous","aqueous-refined") else 48
    refinements={"aqueous-refined":(.009,.009,.003,.016),"vitreous-refined":(.014,.014,-.014,.008)}
    bounds=refinements.get(scope)
    kind=scope.split("-")[0]
    extra=""
    if bounds:
        dx,dy,z0,z1=bounds
        center=SIDES[side]*IPD/2
        extra=",refinement_bounds:"+json.dumps([[center-dx,-dy,z0],[center+dx,dy,z1]])
    if scope.endswith("-local"):
        mesh=native_regional_crop(rows,mesh,side,kind)
    if scope=="lacrimal-precision":
        xs=sorted(SIDES[side]*(IPD/2-x) for x in (.011,.0185))
        extra=",refinement_bounds:"+json.dumps([[xs[0],-.024,.0024],[xs[1],.002,.012]])
    rows.append(invoke("seal","manifold.seal_sdf_brick_10d",
            f'{{mesh:{mesh},entity_iri:"{ASSET}",wall_iri:"{WALL}",lumen_iri:"{CAVITIES.get(kind,NEUTRAL)}",resolution:{dims},padding:0.003,narrow_band_voxels:4.0{extra}}}'))
    exports={key+"-section-source.10d":"seal.asset",key+".sdfb":"seal.field"}
    if full:
        rows.append(invoke("rigged","kinetics.compile_skl2_rig","{source:seal.asset,joints:"+vibe_data(rig_entries())+"}"))
        exports.update({SLUG+".10d":"rigged.container_10d",SLUG+".sdfb":"seal.field"})
    execute_vibe(HERE/("seal-"+key),source(rows,exports),key+".hmc")

if __name__=="__main__" and sys.argv[1]=="seal":
    for flag in {key.endswith(("-repaired","-precision","-local")) for key in sys.argv[2:]}:
        anatomy_templates(flag)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(stage,sys.argv[2:]))

# The routes are authored solid witness tubes for the two nasal hemiretinal
# decussations and two temporal ipsilateral routes. They are separate detail
# layers because placing them over the opaque chiasm would duplicate tissue solids.
def unit(v):
    length=sqrt(sum(x*x for x in v))
    if length<1e-12:
        raise ValueError("Zero length direction")
    return tuple(x/length for x in v)

def vcross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])

def vsub(a,b):
    return tuple(x-y for x,y in zip(a,b))

def fibre_path(side,kind):
    sign=SIDES[side]
    if kind=="nasal":
        # Two offset transverse tracks within the chiasm illustrate H-like crossing.
        anterior_offset=0 if side=="right" else -.00145
        elevation=-.00183 if side=="right" else -.00344
        entry=[(sign*(x-.00045),y+.00036,z) for z,x,y,_,_ in PRE[:-1]]
        crossing=[(sign*.00610,-.0023 if side=="right" else -.00305,-.05268),
          (sign*.00435,elevation,-.05535+anterior_offset),
          (sign*.00315,elevation,-.05648+anterior_offset),
          (sign*.00145,elevation,-.05663+anterior_offset),(0.,elevation,-.05665+anterior_offset),
          (-sign*.00145,elevation,-.05673+anterior_offset),(-sign*.0033,elevation,-.05705+anterior_offset),
          (-sign*.00485,elevation,-.05820+anterior_offset),(-sign*.00575,-.00257 if side=="right" else -.00330,-.06160)]
        departure=[(-sign*(x-.00046),y+(.00032 if side=="right" else -.00025),z) for z,x,y,_,_ in POST]
    else:
        entry=[(sign*(x+.0005),y-.00037,z) for z,x,y,_,_ in PRE]
        crossing=[(sign*.00680,-.00294,-.05453),(sign*.00706,-.00303,-.05740),
                  (sign*.00637,-.00204 if side=="right" else -.00363,-.05940),
                  (sign*.00545,-.00205 if side=="right" else -.00358,-.06105),
                  (sign*.00453,-.00236 if side=="right" else -.00328,-.06262),
                  (sign*.00450,-.00264 if side=="right" else -.00302,-.06296)]
        departure=[(sign*.00580,-.00246 if side=="right" else -.00334,-.06321),
                   (sign*.00615,-.00241 if side=="right" else -.00335,-.06420),
                   (sign*.00649,-.00251 if side=="right" else -.00332,-.06480),
                   (sign*.01012 if side=="right" else sign*.00912,-.00218 if side=="right" else -.00305,-.067)]
        departure += [(sign*(x+.00055),y+(.00032 if side=="right" else -.00033),z) for z,x,y,_,_ in POST[3:]]
    return entry+crossing+departure

def route_rings(points,radius,segments=20):
    rings=[]
    for j,c in enumerate(points):
        a=points[max(0,j-1)]
        b=points[min(len(points)-1,j+1)]
        forward=unit(vsub(b,a))
        u=unit(vcross((0.,1.,0.),forward))
        v=vcross(u,forward)
        rings.append([tuple(round(c[i]+radius*(cos(2*pi*k/segments)*u[i]+sin(2*pi*k/segments)*v[i]),9)
                 for i in range(3)) for k in range(segments)])
    return rings

def pathways():
    rows=HEADER.copy()
    outputs={}
    parts=[]
    for side in SIDES:
        for kind in ("nasal","temporal"):
            var=f"{side}_{kind}_physical_bundle"
            points=fibre_path(side,kind)
            rows.append(loft(var,route_rings(points,.00030 if kind=="nasal" else .00012)))
            rows.append(invoke(var+"_asset","manifold.compile_10d",f'{{mesh:{var},entity_iri:"{ASSET}#{side}-{kind}-hemiretinal-route"}}'))
            outputs[var.replace("_","-")+".10d"]=var+"_asset"
            parts.append(var)
    rows.append(invoke("array","manifold.sweep_assembly_profile","{parts:["+','.join(
       f'{{key:"{part}",mesh:{part},shading:"smooth"}}' for part in parts)+"]}"))
    rows.append(invoke("full_routes","manifold.compile_10d",f'{{mesh:array.mesh,entity_iri:"{ASSET}#hemiretinal-decussation-dissection"}}'))
    outputs["registered-physical-nasal-and-temporal-bundle-dissection.10d"]="full_routes"
    run=HERE/"native-pathways-sheath-fit"
    execute_vibe(run,source(rows,outputs),"optic-pathway-dissection.hmc")
    out=run/"preview"
    if not out.exists():
        native(["preview","--asset",run/"export"/"registered-physical-nasal-and-temporal-bundle-dissection.10d","--out",out],run/"preview.log")

if __name__=="__main__" and sys.argv[1]=="pathways":
    pathways()

def normalise(plane):
    n=sqrt(sum(v*v for v in plane[:3]))
    return tuple(v/n for v in plane)

def local_plane(side,plane):
    # Convert the audited right source coordinates to the exact global half-chart.
    a,b,c,d=normalise(plane)
    sign=SIDES[side]
    return (-sign*a,b,c,d+IPD/2*a)

BASE_SECTIONS={
 "axial-bilateral-globes-optic-chiasm":("aqueous",(-.13,.14,1.,-.0085-.0004*sqrt(1.+.13**2+.14**2)),(0.,1.,0.,.0017),"aqueous-oblique"),
 "coronal-retrobulbar-optic-nerves":("vitreous",(0.,0.,1.,.003),(0.,0.,1.,.0125),"vitreous-offset"),
 "sagittal-globe-lacrimal-axis":("lacrimal",(1.,.06,.66,-.0198),(1.,0.,0.,.020),"medial-lacrimal-oblique"),
}
def section_plan():
    return HERE/os.environ.get("W73_EYE_SECTION_PLAN","section-plan.json")

def section_assignments():
    overrides_path=section_plan()
    overrides=json.loads(overrides_path.read_bytes()).get("ducts",{}) if overrides_path.exists() else {}
    rows={}
    for name,(scope,local,_,terrain) in BASE_SECTIONS.items():
        for side in SIDES:
            slot=side+"-"+scope+("-repaired" if scope=="lacrimal" else "")
            override=overrides.get(side,{}) if scope=="lacrimal" else {}
            key=name+"-"+override.get("label",side+"-"+terrain)
            rows[key]=(override.get("sourceKey",slot),scope,override.get("planeABCD",local_plane(side,local)),name,side)
    return rows

def leaf(key):
    return HERE/("seal-"+key)/"export"/(key+"-section-source.10d")

def active_cut_root():
    policy=section_plan()
    return HERE/("native-cut-selected-"+sha(policy)[:12] if policy.exists() else "native-cut-descriptors-repaired")

def cuts(ready_only=False):
    rows=HEADER.copy()
    resources={}
    inputs=[]
    for key,(slot,scope,plane,_,_) in section_assignments().items():
        if ready_only and not leaf(slot).exists():
            continue
        handle=key.replace("-","_")
        rows.append(invoke(handle,"manifold.configure_interactive_cutaway",
            "{source:"+sq(slot+".10d")+",plane_abcd:"+json.dumps(plane)+"}"))
        resources["sections/"+key+".json"]=handle+".descriptor"
        inputs.append((slot+".10d","10d",leaf(slot)))
    execute_vibe((HERE/"native-cut-probe") if ready_only else active_cut_root(),source(rows,resources),"bilateral-native-cuts.hmc",inputs)

def open_context():
    rows,mesh=anatomical_blocks(tuple(SIDES),True,repair=True)
    resources={}
    targets={name:plane for name,(_,_,plane,_) in BASE_SECTIONS.items()}
    for name,(scope,plane,_,label) in BASE_SECTIONS.items():
        targets[name+"-right-"+label]=local_plane("right",plane)
        targets[name+"-left-"+label]=local_plane("left",plane)
    for name,plane in targets.items():
        normal=plane[:3]
        origin=[-plane[3]*v for v in normal]
        config="{mesh:"+mesh+",plane_origin:"+json.dumps(origin)+",plane_normal:"+json.dumps(normal)+",clear_outer:true,fill_cap:false}"
        handle=name.replace("-","_")
        rows.append(invoke("cut_"+handle,"manifold.bisect_plane",config))
        rows.append(invoke("open_"+handle,"manifold.compile_10d",f'{{mesh:cut_{handle},entity_iri:"{ASSET}#{name}-open-display"}}'))
        resources[name+".10d"]="open_"+handle
    run=HERE/"native-open-context-repaired"
    execute_vibe(run,source(rows,resources),"ocular-cardinal-and-companion-context.hmc")
    for key in BASE_SECTIONS:
        out=run/key
        if not out.exists():
            native(["preview","--asset",run/"export"/(key+".10d"),"--out",out],run/(key+".log"))

if __name__=="__main__" and sys.argv[1]=="context":
    open_context()

SEED_LOCAL={"aqueous":(0.,0.,.010),"vitreous":(0.,0.,0.),"lacrimal":(.0147,-.009,.0080)}
OUTLET_LOCAL=(.0138,-.0225,.0044)
METROLOGY={
 "right":{"corneal-apex":(-.032,0.,.01304),"optic-tail":(-.0264,-.0034,-.023),"optic-canal":(-.0183,-.002,-.043),"lacrimal-distal-outlet":(-.01885,-.0236,.0037)},
 "left":{"corneal-apex":(.032,0.,.01304),"optic-tail":(.0264,-.0034,-.023),"optic-canal":(.0183,-.002,-.043),"lacrimal-distal-outlet":(.01885,-.0236,.0037)},
}

def global_point(side,point):
    x,y,z=point
    return (SIDES[side]*(IPD/2-x),y,z)

def check_cuts():
    audit={}
    for name,(key,scope,plane,datum,side) in section_assignments().items():
        ref=leaf(key)
        path=active_cut_root()/"export/sections"/(name+".json")
        doc=json.loads(path.read_bytes())
        polygons=section_contours(decode_geometry(ref),plane)
        lumen_contours=[v for v in polygons if v["enclosedPositiveContour"]]
        groups={str(v["surface_region"]):v["iri"] for v in doc["pick_groups"]}
        comparison=None
        if scope=="lacrimal":
            repaired=leaf(side+"-lacrimal-repaired")
            traced=[c for c in section_contours(decode_geometry(repaired),plane) if c["enclosedPositiveContour"]]
            comparison=dict(repairedWall=pin(repaired),positiveContours=traced)
            if len(lumen_contours)==1 and traced:
                actual=lumen_contours[0]
                def bounds_residual(candidate):
                    return max(abs(x-y) for a,b in zip(candidate["boundsM"],actual["boundsM"]) for x,y in zip(a,b))
                matched=min(traced,key=bounds_residual)
                comparison["registeredMatchedContour"]=matched
                comparison["areaRelativeError"]=abs(matched["areaM2"]-actual["areaM2"])/matched["areaM2"]
                comparison["boundsResidualM"]=bounds_residual(matched)
        topology=(len(lumen_contours)==1 and groups.get("2")==CAVITIES[scope] and groups.get("1")==WALL and
                  doc["source_sha256"]==sha(ref) and doc["cut_wall_triangles"]>=200 and doc["lumen_triangles"]>=350 and
                  (comparison is None or (comparison.get("areaRelativeError",1.)<=.005 and comparison.get("boundsResidualM",1.)<=.000035)))
        audit[name]={"pass":topology,"source":pin(ref),"descriptor":pin(path),"physicalLumenContours":lumen_contours,
             "planeABCD":plane,"exactAnatomicalControl":datum,"side":side,
             "normalAngleToExactDegrees":degrees(acos(abs(sum(a*b for a,b in zip(plane[:3],BASE_SECTIONS[datum][2][:3]))))),
             "wallTriangles":doc["cut_wall_triangles"],"lumenTriangles":doc["lumen_triangles"],
             "pickIris":groups,"cavityScope":scope,"registeredRepairedWallComparison":comparison}
    save(HERE/"bilateral-cut-audit.json",audit)
    admitted={name:row for name,row in audit.items() if row["pass"]}
    if {r["cavityScope"] for r in admitted.values()}!=set(CAVITIES):
        raise RuntimeError("The three named cavity scopes do not each have an accepted native cut")
    return admitted

def near_inside(seed,shape,points,sign,metres):
    center=points(seed)
    if sign(center)>0:
        return center
    from itertools import product
    choices=[]
    for delta in product(range(-2,3),repeat=3):
        p=tuple(a+b for a,b in zip(center,delta))
        if all(0<=v<n for v,n in zip(p,shape)) and sign(p)>0:
            choices.append((dist(metres(p),seed),p))
    if not choices or min(choices)[0]>.00125:
        raise RuntimeError(f"No nearby tissue-specific positive seed at {seed}")
    return min(choices)[1]


def epithelial_occupancy_casts(side):
    rows=HEADER.copy()
    meshes={
      "aqueous":list(section_rings([(z,x,y,rx*.94,ry*.94,a) for z,x,y,rx,ry,a in AQUEOUS_PROFILE],"z",72,.041)),
      "vitreous":list(section_rings([(z,x,y,rx*.95,ry*.95,a) for z,x,y,rx,ry,a in VITREOUS_PROFILE],"z",48,0.)),
    }
    outputs={}
    for scope,rings in meshes.items():
        rows.append(loft(scope,place(rings,side)))
        entity=CAVITIES[scope]+"-"+side+"-physical-fluid-cast"
        rows.append(invoke("signed_"+scope,"manifold.seal_sdf_brick_10d",
             f'{{mesh:{scope},entity_iri:"{entity}",wall_iri:"{CAVITIES[scope]}",lumen_iri:"{NEUTRAL}",resolution:48,padding:0.003,narrow_band_voxels:4.0}}'))
        base=side+"-"+scope+"-fluid-domain"
        outputs[base+".10d"]="signed_"+scope+".asset"
        outputs[base+".sdfb"]="signed_"+scope+".field"
    path=HERE/"native-fluid-domains"/side
    execute_vibe(path,source(rows,outputs),side+"-registered-fluid-domains.hmc")

def fluid_leaf(side,scope):
    return HERE/"native-fluid-domains"/side/"export"/(side+"-"+scope+"-fluid-domain.10d")

def fluid_domains():
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(epithelial_occupancy_casts,SIDES))



def native_fields():
    observations={}
    for side in SIDES:
        for scope in CAVITIES:
            key=side+"-"+scope
            seed=global_point(side,SEED_LOCAL[scope])
            if scope=="lacrimal":
                ref=leaf(key+"-repaired")
                field=ref.parent/(key+"-repaired.sdfb")
                shape,spacing,signed,metres,index=decode_field(field)
                start=near_inside(seed,shape,index,signed,metres)
                outlet=global_point(side,OUTLET_LOCAL)
                end=near_inside(outlet,shape,index,signed,metres)
                def corridor(p):
                    x,y,z=p
                    local=IPD/2-SIDES[side]*x
                    return .0118<=local<=.0178 and -.0235<=y<=-.006 and .0027<=z<=.010
                route=flood_14(start,shape,signed,metres,permitted=corridor,target=end)
                unrestricted=flood_14(start,shape,signed,metres)
                if not route["reachedTarget"] or not unrestricted["boundaryEscape"]:
                    raise RuntimeError(f"Actual open nasolacrimal path failed: {side}")
                observations[key]=dict(source=pin(ref),field=pin(field),dimensions=shape,spacingM=spacing,
                  nominalSeedM=seed,actualSeedM=metres(start),nativeSeedDistanceM=signed(start),
                  restrictedRealDuctRoute=route,unrestrictedOpenField=unrestricted,
                  routeLengthM=sum(dist(a,b) for a,b in zip(route["pathM"],route["pathM"][1:])))
                continue
            ref=fluid_leaf(side,scope)
            field=ref.with_suffix(".sdfb")
            shape,spacing,native_sign,metres,index=decode_field(field)
            def fluid_inside(node):
                return -native_sign(node)
            start=near_inside(seed,shape,index,fluid_inside,metres)
            encl=flood_14(start,shape,fluid_inside,metres)
            if encl["boundaryEscape"]:
                raise RuntimeError(f"Enclosed fluid-domain sign reached native lattice boundary: {key}")
            bounds=inspect_leaf(ref)
            if len(bounds["shells"])!=1 or any(bounds[k] for k in ("boundaryEdges","nonmanifoldEdges","unbalancedEdges","degenerateFaces")):
                raise RuntimeError(f"Signed compartment is not a true native closed volume: {key}")
            raw_leaf=leaf(key)
            raw_field=raw_leaf.parent/(key+".sdfb")
            dims,steps,p,nodes,pick=decode_field(raw_field)
            rawstart=near_inside(seed,dims,pick,p,nodes)
            tolerance_control=flood_14(rawstart,dims,p,nodes)
            row=dict(source=pin(ref),field=pin(field),dimensions=shape,spacingM=spacing,
                 nominalSeedM=seed,actualSeedM=metres(start),nativeSeedDistanceM=native_sign(start),closure=encl,
                 fluidCastTopology=bounds,signedConvention="Inside fluid is negative in the native fluid-as-solid leaf. Connectivity reads that native inside sign.",
                 coarseSignedWallControl=dict(source=pin(raw_leaf),field=pin(raw_field),latticeDimensions=dims,rawPositiveRegion=tolerance_control))
            if scope=="aqueous":
                rear=global_point(side,(0.,0.,.00725))
                posterior=near_inside(rear,shape,index,fluid_inside,metres)
                route=flood_14(start,shape,fluid_inside,metres,target=posterior)
                if not route["reachedTarget"]:
                    raise RuntimeError("Closed aqueous cast fails anterior/posterior pupil communication")
                lens_idx=pick(global_point(side,(0.,0.,.00621)))
                if p(lens_idx)>=0:
                    raise RuntimeError("Native lens partition sample is not tissue")
                row["pupilCommunication"]=route
                row["retainedLensPartitionWallSample"]=dict(pointM=nodes(lens_idx),signedDistanceM=p(lens_idx))
            observations[key]=row
    full=leaf(PRIMARY_KEY)
    field=full.parent/(PRIMARY_KEY+".sdfb")
    dims,spacing,signed,metres,index=decode_field(field)
    whole={}
    separation={}
    for scope,seed in SEED_LOCAL.items():
        anchors={side:index(global_point(side,seed)) for side in SIDES}
        for side,addr in anchors.items():
            whole[side+"-"+scope]=dict(coordinateM=metres(addr),sampleM=signed(addr))
        if scope!="lacrimal" and all(signed(p)>0 for p in anchors.values()):
            raw=flood_14(anchors["right"],dims,signed,metres,target=anchors["left"])
            separation[scope]=dict(resolvedAtWholeLattice=not raw["reachedTarget"] and not raw.get("boundaryEscape",False),rawResult=raw)
    observations["wholeBilateralComponentSeparation"]=separation
    observations["wholeSigned56"]=dict(source=pin(full),field=pin(field),latticeDimensions=dims,spacingM=spacing,
       sampleCoordinates=whole,scope="Full-resolution physical identity chart. Thin tissue-wall saturation can join sampled positive spaces with exterior. Enclosure is verified on the mesh-matched native fluid-as-solid fields. Scored wall cuts use separately audited exact aperture footprints.")
    return observations

def closest_vertex_witness(vertices,target):
    location=min(vertices,key=lambda p:dist(p,target))
    return dict(authoringTargetM=target,nearestMeshVertexM=location,vertexDistanceM=dist(location,target))


def sheath_membership_samples(vertices):
    def radius_ratio(p, rows, sign, hub=False):
        x,y,z=p
        for a,b in zip(rows,rows[1:]):
            if a[0]<=z<=b[0]:
                t=(z-a[0])/(b[0]-a[0])
                center_x,center_y,rx,ry=(i+(j-i)*t for i,j in zip(a[1:],b[1:]))
                x0=x-(0. if hub else sign*center_x)
                y0=y-center_y
                if hub:
                    from math import atan2
                    theta=atan2(y0/ry,x0/rx)
                    ry*=.89+.11*cos(4*theta)
                return sqrt((x0/rx)**2+(y0/ry)**2)
        return None
    ratios=[]
    missed=[]
    gaps=[]
    for p in vertices:
        x,y,z=p
        sign=1 if x>=0. else -1
        candidates=[v for v in (radius_ratio(p,sorted(PRE),sign),
            radius_ratio(p,sorted(POST),sign),radius_ratio(p,CHIASM,sign,True)) if v is not None]
        if not candidates:
            gaps.append(p)
        elif min(candidates)>1.:
            missed.append((min(candidates),p))
        if candidates:
            ratios.append(min(candidates))
    return dict(actualVertices=len(vertices),withinTheRegisteredSectionEnvelope=len(vertices)-len(missed)-len(gaps),
        outsideEnvelopeAtCoveredStations=len(missed),inAxialSeamOrBeyondSheathEnds=len(gaps),
        largestSampledRelativeRadius=max(ratios),offEnvelopeWitnesses=sorted(missed,reverse=True)[:10],
        seamOrEndBoundsM=[min(p[2] for p in gaps),max(p[2] for p in gaps)] if gaps else None,
        method="Actual native fiber vertices mapped to linearly interpolated circumference controls of the actual native sheath source. End and seam gaps are recorded separately.")



def native_sheath_index(points,faces,z_ceiling=-.021):
    bins=defaultdict(list)
    step=.001
    for i,j,k in faces:
        a,b,c=points[i],points[j],points[k]
        if min(a[2],b[2],c[2])>z_ceiling:
            continue
        u,v=vsub(b,a),vsub(c,a)
        det=u[0]*v[2]-u[2]*v[0]
        if abs(det)<1e-18:
            continue
        for ix in range(int(min(a[0],b[0],c[0])//step),int(max(a[0],b[0],c[0])//step)+1):
            for iz in range(int(min(a[2],b[2],c[2])//step),int(max(a[2],b[2],c[2])//step)+1):
                bins[(ix,iz)].append((a,u,v,det))

    def plane_hits(p):
        x,y,z=p
        # A tiny unequal displacement avoids double-counting edge rays in the same coordinate frame.
        x+=.0000000013
        z+=.0000000019
        hits=[]
        for a,u,v,det in bins[(int(x//step),int(z//step))]:
            dx,dz=x-a[0],z-a[2]
            b=(dx*v[2]-dz*v[0])/det
            c=(u[0]*dz-u[2]*dx)/det
            if b>=0. and c>=0. and b+c<=1.:
                hits.append(a[1]+b*u[1]+c*v[1])
        return sorted(hits)

    return plane_hits

def verify_native_sheath(vertices,queries):
    in_exact=[]
    gaps=[]
    outside=[]
    for p in vertices:
        hits=queries(p)
        interior=sum(h>p[1] for h in hits)%2==1
        if interior:
            in_exact.append(p)
        elif -.053<=p[2]<=-.05278 or -.06318<=p[2]<=-.063 or p[2]<-.088 or p[2]>-.02315:
            gaps.append(p)
        else:
            outside.append((p,min((abs(h-p[1]) for h in hits),default=None)))
    return dict(actualNativeVertices=len(vertices),strictlyInsideWholeNativeTissue=len(in_exact),modelSeamOrEndBand=len(gaps),
       otherOutOfTissue=len(outside),outsideSampleM=outside[:40],
       seamBandZboundsM=[min(p[2] for p in gaps),max(p[2] for p in gaps)] if gaps else None,
       scope="Direct ray parity along superior axis on complete native physical tissue triangles, including both adjoining radiating parts. Vertical miss applies only when this projection crosses a physical triangle.")



def native_duct_terminal_witness(vertices,triangles):
    queries=native_sheath_index(vertices,triangles,z_ceiling=.013)
    normal=unit((.46,-.60,.65))
    u=unit((.65,0.,-.46))
    observations={}
    for side,sign in SIDES.items():
        def mapped(t,r):
            local=tuple(p+t*n+r*v for p,n,v in zip((.01315,-.0236,.0037),normal,u))
            return global_point(side,local)
        straight=[]
        for d in (-.0011,-.0009,-.0007,-.0005,-.0003,-.0001,.0001,.0003,.0005,.0007,.0009,.0011,.0013):
            p=mapped(d,0.)
            count=sum(hit>p[1] for hit in queries(p))
            straight.append(dict(stationM=d,pointM=p,nativeTissueCrossingParity=count%2))
        wall=[]
        for rad in (-.0015,.0015):
            p=mapped(-.00018,rad)
            wall.append(dict(pointM=p,nativeTissueCrossingParity=sum(hit>p[1] for hit in queries(p))%2))
        seam_fraction_hits=[]
        a,b=straight[0]["pointM"],straight[-1]["pointM"]
        direct=vsub(b,a)
        def dot(p,q):
            return sum(x*y for x,y in zip(p,q))
        for i,j,k in triangles:
            va,vb,vc=vertices[i],vertices[j],vertices[k]
            if any(max(va[n],vb[n],vc[n])<min(a[n],b[n]) or min(va[n],vb[n],vc[n])>max(a[n],b[n]) for n in range(3)):
                continue
            ab,ac=vsub(vb,va),vsub(vc,va)
            hh=vcross(direct,ac)
            denom=dot(ab,hh)
            if abs(denom)<1e-18:
                continue
            rel=vsub(a,va)
            loc_u=dot(rel,hh)/denom
            qq=vcross(rel,ab)
            loc_v=dot(direct,qq)/denom
            along=dot(ac,qq)/denom
            if 0.<=loc_u and 0.<=loc_v and loc_u+loc_v<=1. and 0.<=along<=1.:
                seam_fraction_hits.append(along)
        if seam_fraction_hits or any(p["nativeTissueCrossingParity"] for p in straight) or any(not p["nativeTissueCrossingParity"] for p in wall):
            raise RuntimeError(f"Native distal duct aperture ray or wall witness failed: {side} {[p['nativeTissueCrossingParity'] for p in straight]} {wall}")
        observations[side]=dict(axialAirRay=straight,segmentLengthM=dist(a,b),nativeTriangleIntersectionFractions=seam_fraction_hits,pairedTissueWallWitness=wall,intentionalOutletDatumM=mapped(0.,0.),
            scope="Undisturbed geometric outlet path crosses the physical open annulus into out-of-chart inferior-meatus direction.")
    return observations


def geometry_registration():
    from crossings import surface_pair_screen
    from itertools import product
    ref=leaf(PRIMARY_KEY)
    vertices,triangles=decode_geometry(ref)
    body_topology=inspect_leaf(ref)
    physical_probe_path=HERE/"native-uncut-terminal-repair/export/raw-bilateral-chart.10d"
    physical_screen=HERE/"native-uncut-terminal-repair/crossing-and-cut-probe.json"
    if physical_screen.exists() and sha_mesh(physical_probe_path)==sha_mesh(ref):
        crossing={**json.loads(physical_screen.read_bytes())["crossings"],"identicalPhysicalScreenSource":pin(physical_probe_path)}
    else:
        crossing=surface_pair_screen(vertices,triangles)
    if any(body_topology[k] for k in ("boundaryEdges","nonmanifoldEdges","unbalancedEdges","degenerateFaces")) or crossing["crossingPairs"]:
        raise RuntimeError(f"Main ocular chart native topology failed: {body_topology} {crossing}")
    size=.000025
    cells=defaultdict(list)
    def box(p):
        return tuple(int(v//size) for v in p)
    for i,p in enumerate(vertices):
        cells[box(p)].append((i,p))
    side_report={}
    for side in SIDES:
        v,f=decode_geometry(leaf(side+"-aqueous"))
        same_fields=all(sha_mesh(leaf(side+"-"+s))==sha_mesh(leaf(side+"-aqueous")) for s in ("aqueous","vitreous"))
        if not same_fields:
            raise RuntimeError(f"Local same-side source triangle meshes differ: {side}")
        max_delta=0.0
        distal=[]
        normal_length=sqrt(.46**2+.60**2+.65**2)
        t_end=(.46*13.15+.60*23.6+.65*3.7)*.001/normal_length
        for p in v:
            local_x=IPD/2-SIDES[side]*p[0]
            station=(.46*local_x-.60*p[1]+.65*p[2])/normal_length
            if station>=t_end-.0032:
                distal.append(p)
                continue
            cell=box(p)
            approximate=[q for d in product((-1,0,1),repeat=3) for _,q in cells.get(tuple(a+b for a,b in zip(cell,d)),[])]
            if not approximate:
                raise RuntimeError(f"Local structure has no registered full-primary partner {side} {p}")
            max_delta=max(max_delta,min(dist(p,q) for q in approximate))
        if max_delta>4e-6:
            raise RuntimeError(f"Source chart registration exceeds quantization {side} {max_delta}")

        repaired_duct=leaf(side+"-lacrimal-repaired")
        duct_vertices,_=decode_geometry(repaired_duct)
        duct_residual=0.0
        for p in duct_vertices:
            cell=box(p)
            neighbors=[q for d in product((-1,0,1),repeat=3) for _,q in cells.get(tuple(a+b for a,b in zip(cell,d)),[])]
            if not neighbors:
                raise RuntimeError(f"Repaired regional duct is not registered to whole geometry: {side} {p}")
            duct_residual=max(duct_residual,min(dist(p,q) for q in neighbors))
        if duct_residual>4e-6:
            raise RuntimeError(f"Repaired regional duct exceeds whole-fit quantization: {side} {duct_residual}")


        cast_registration={}
        for tissue_scope in ("aqueous","vitreous"):
            cast=fluid_leaf(side,tissue_scope)
            v_cast,f_cast=decode_geometry(cast)
            worst=0.
            for p in v_cast:
                approx=[q for d in product((-1,0,1),repeat=3) for _,q in cells.get(tuple(a+b for a,b in zip(box(p),d)),[])]
                if not approx:
                    raise RuntimeError(f"Fluid cast boundary absent from native physical shell {side} {tissue_scope} {p}")
                worst=max(worst,min(dist(p,q) for q in approx))
            if worst>4e-6:
                raise RuntimeError(f"Native signed fluid cast exceeds physical-shell registration tolerance {worst}")
            cast_registration[tissue_scope]=dict(nativeFluidCast=pin(cast),vertices=len(v_cast),triangles=len(f_cast),maxActualShellVertexResidualM=worst)

        side_report[side]={"localVertices":len(v),"localTriangles":len(f),"worstVertexResidualM":max_delta,
               "repairedDuctWholeExactRegistration":{"source":pin(repaired_duct),"vertices":len(duct_vertices),"worstResidualM":duct_residual},
               "changedDistalRimVerticesOutsideOcularSourceRoi":len(distal),
               "exactCavityCastToNativePhysicalBoundaryRegistration":cast_registration,
               "sourceMeshSectionSha256":sha_mesh(leaf(side+"-aqueous")),"exactMeshAcrossSameSideFieldEncodings":same_fields}
    pathway=HERE/"native-pathways-sheath-fit/export"
    combined=pathway/"registered-physical-nasal-and-temporal-bundle-dissection.10d"
    route_surface=surface_pair_screen(*decode_geometry(combined))
    if route_surface["crossingPairs"]:
        raise RuntimeError(f"Actual native fibre volumes interpenetrate: {route_surface}")
    route_report={}
    sheath_queries=native_sheath_index(vertices,triangles)
    for side in SIDES:
        for kind in ("nasal","temporal"):
            name=side+"-"+kind+"-physical-bundle"
            path=pathway/(name+".10d")
            vertices0,_=decode_geometry(path)
            controls=fibre_path(side,kind)
            signed=[p[0] for p in controls if abs(p[0])>1e-9]
            crossings=sum(a*b<0 for a,b in zip(signed,signed[1:]))
            if crossings!=(1 if kind=="nasal" else 0):
                raise RuntimeError(f"Invalid fibre target: {name}")
            ends=[closest_vertex_witness(vertices0,p) for p in (controls[0],controls[-1])]
            if any(item["vertexDistanceM"]>.00065 for item in ends):
                raise RuntimeError("Actual local tube does not reach its authored teaching endpoints")
            exact_fit=verify_native_sheath(vertices0,sheath_queries)
            if exact_fit["otherOutOfTissue"]:
                raise RuntimeError(f"Sheet outside the actual native optic tissue: {name}")
            route_report[name]=dict(source=pin(path),endpoints=ends,midlineTransitCount=crossings,
              samplesM=controls,sheathRegistration=sheath_membership_samples(vertices0),actualWholeSheath=exact_fit,startHemisphere=side,tractHemisphere=side if kind=="temporal" else next(v for v in SIDES if v!=side),
              measuredPolylineLengthM=sum(dist(a,b) for a,b in zip(controls,controls[1:])))
    return dict(primary=pin(ref),topology=body_topology,properCrossingScreen=crossing,sideRegistration=side_report,
         landmarks={side:{k:closest_vertex_witness(vertices,v) for k,v in value.items()} for side,value in METROLOGY.items()},
         repairedDuctOutletRayWitnesses=native_duct_terminal_witness(vertices,triangles),
         fibreDissection=pin(combined),fibreCrossingScreen=route_surface,actualFibreRoutes=route_report,
         laboratoryScope="Finite optic nerve/tract boundaries and modeled fiber paths. Physical axonal crossing is a teaching witness, not a patient reconstruction.",
         primaryOpticJoinScope="Nerve/tract shell chart boundaries at the chiasm have 0.22/0.18 mm axial registration seams. The internal teaching bundle meshes traverse these boundaries continuously; the per-route audit quantifies sheath exits around the boundaries.",
         ductOutletScope="Physiologic distal openings reach the inferior-meatus datum. The full nasal airway and mucosal valve at Hasner are outside chart.")

def native_rig(primary,run):
    raw=primary.read_bytes()
    table,count=unpack_from("<II",raw,56)
    chunks={}
    for entry in range(table,table+count*24,24):
        start,size=unpack_from("<II",raw,entry+4)
        chunks[raw[entry]]=raw[start:start+size]
    rig=chunks[16]
    major,_,num=unpack_from("<HHH",rig,4)
    expected=rig_entries()
    if rig[:4]!=b"SKL2" or major!=2 or num!=len(expected):
        raise ValueError("Invalid native ocular rig")
    cbl=[]
    for section in chunks.values():
        for target in re.finditer(b"CBLD",section):
            start=target.start()
            if start+16>len(section):
                continue
            version,_,size=unpack_from("<HHI",section,start+4)
            if version==1 and start+16+size<=len(section):
                value=read_cbor(io.BytesIO(section[start+16:start+16+size]))
                if isinstance(value,dict):
                    cbl.extend(value.get("nquins",[]))
    parent_predicate=q_hash("https://qualiadb.org/ontology/kinematics#parentJoint")
    slots={}
    for slot,row in enumerate(expected):
        name=row["iri"]
        hash_,parent=unpack_from("<QH",rig,32+slot*64)
        if hash_!=q_hash(name) or parent!=row.get("parent",65535) or name.encode() not in chunks[8]:
            raise ValueError(f"Native SLOT differs at {slot}")
        if parent!=65535 and not any(q[:3]==[hash_,parent_predicate,q_hash(expected[parent]["iri"])] for q in cbl):
            raise ValueError(f"Native CBLD lacks ocular parent fact {slot}")
        slots[name]=slot
    for stem in ("element",SLUG):
        found=sparql(run,run/(stem+".q42"),f"SELECT ?iri ?slot WHERE {{ ?iri {iri(NS+'skl2Slot')} ?slot }}",stem+"-rig-readback")
        if {r["?iri"]:int(r["?slot"]) for r in found}!=slots:
            raise RuntimeError(f"Native SKL2 and Q42 ocular slot set differ: {stem}")
    return dict(skl2=slots,cbldNQuinCount=len(cbl))


def iri(value):
    return "<"+value+">"

PREFIX=NOTICE+f"@prefix a: <{NS}> .\n@prefix dct: <http://purl.org/dc/terms/> .\n@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
REFERENCES={
 "human-optic-fibre-histology":"https://pubmed.ncbi.nlm.nih.gov/26567784/",
 "human-optic-fibre-diffusion":"https://pmc.ncbi.nlm.nih.gov/articles/PMC2735123/",
 "human-chiasm-histology-and-mri":"https://pubmed.ncbi.nlm.nih.gov/32141976/",
 "human-nasolacrimal-ct":"https://pubmed.ncbi.nlm.nih.gov/9381321/",
}
SCOPE="Registered adult bilateral eye and lacrimal engineering reference with separate ocular fluid spaces, duct routes, physical optic chiasm and hemiretinal tract witnesses."
OPEN_SCOPE="Procedural canonical adult geometry with separate registration seams and static teaching fiber routes. No subject-specific anatomy, deformable nerve response, tear flow, full inferior meatus, or clinical qualification."

def vergence():
    from math import atan
    rows=[]
    for target in (.25,.40,.15):
        angle=atan(IPD/2/target)
        admitted=all(abs(angle)<=row["swing_twist_rad"][0] for row in rig_entries() if row["iri"].endswith("-globe-vergence"))
        if not admitted:
            rows.append(dict(targetM=target,requiredRad=angle,admitted=False))
            continue
        eyes={}
        for side,sign in SIDES.items():
            cx=sign*IPD/2
            old=METROLOGY[side]["optic-tail"]
            canal=METROLOGY[side]["optic-canal"]
            yaw=-sign*angle
            x,y,z=old[0]-cx,old[1],old[2]
            disc=(cx+cos(yaw)*x+sin(yaw)*z,y,-sin(yaw)*x+cos(yaw)*z)
            direction=(sin(yaw),0.,cos(yaw))
            ray=(cx+target/direction[2]*direction[0],0.,target)
            samples=[tuple(a+(b-a)*i/8 for a,b in zip(disc,canal)) for i in range(9)]
            if abs(ray[0])>1e-12 or dist(samples[-1],canal)>1e-12:
                raise RuntimeError("Vergence focus or fixed optic-canal registration changed")
            eyes[side]=dict(yawRad=yaw,gazeIntersectionM=ray,opticInsertionM=disc,staticCanalM=canal,opticInsertionTravelM=dist(disc,old),compliantConnectorSamplesM=samples)
        rows.append(dict(targetM=target,requiredRad=angle,admitted=True,eyes=eyes))
    if [v["admitted"] for v in rows]!=[True,True,False]:
        raise RuntimeError("SKL2 vergence limit witness mismatch")
    return dict(scope="Stateless optical-axis and bounded connector reference test reading the native compile input limits. It does not infer tissue deformation or clinical ranges.",poses=rows)


def reference_ontology(run):
    data=Path("C:/github/ontology/biomedical")
    lookup={
        "FMA":(data/"FMA/fma.q42",{"fma12513":"eyeball","fma20289":"lacrimal sac","fma50863":"optic nerve"}),
        "UBERON":(data/"uberon/uberon.q42",{"UBERON_0002392":"nasolacrimal duct"}),
    }
    bases={"FMA":"http://purl.org/sig/ont/fma/","UBERON":"http://purl.obolibrary.org/obo/"}
    result={}
    for family,(vault,terms) in lookup.items():
        confirmed={}
        for term,hint in terms.items():
            address=bases[family]+term
            hits=sparql(run,vault,f"SELECT ?label WHERE {{ <{address}> <http://www.w3.org/2000/01/rdf-schema#label> ?label }}",term+"-reference")
            if not hits:
                raise RuntimeError(f"Ontology source cannot read {address}")
            confirmed[address]=dict(labels=hits,expectedStructureHint=hint)
        result[family]=dict(source=pin(vault),verified=confirmed)
    return result


def metadata(run, audited):
    graph=PREFIX+claim(ASSET,"a","a:BilateralOcularReference")
    graph+=claim(ASSET,"a:wall",iri(WALL))
    graph+=claim(ASSET,"a:engineeringScope",sq(SCOPE))
    graph+=claim(ASSET,"a:clinicalReleaseState",sq("held"))
    graph+=claim(ASSET,"dct:creator",sq("Timothy Charles Holborn"))
    graph+=claim(ASSET,"dct:rights",sq(RIGHTS["copyright"]))
    graph+=claim(ASSET,"dct:license",iri(RIGHTS["licenseUrl"]))
    skos="<http://www.w3.org/2004/02/skos/core#closeMatch>"
    fma="http://purl.org/sig/ont/fma/fma"
    uberon="http://purl.obolibrary.org/obo/UBERON_"
    chart= "urn:qualia:anatomy:medical-atlas:sensory:adult-reference:adult-right-ocular-globe-anterior-vitreous-chambers-optic-nerve-and-lacrimal-apparatus:r2"
    graph+=claim(ASSET,"a:previousNativeChart",iri(chart))
    for side in SIDES:
        globe=ASSET+"#"+side+"-globe-vergence"
        duct=ASSET+"#"+side+"-nasolacrimal-duct"
        sac=ASSET+"#"+side+"-lacrimal-sac"
        sheath=ASSET+"#"+side+"-intraorbital-optic-nerve"
        for part,ontology in ((globe,fma+"12513"),(duct,uberon+"0002392"),(sac,fma+"20289"),(sheath,fma+"50863")):
            graph+=claim(part,skos,iri(ontology))+claim(part,"a:partOf",iri(ASSET))
        for cavity,parent in (("vitreous",globe),("aqueous",globe),("lacrimal",duct)):
            chamber=CAVITIES[cavity]+"-"+side
            graph+=claim(CAVITIES[cavity],"a:hasSideComponent",iri(chamber))
            graph+=claim(chamber,"a:containedIn",iri(parent))
            if cavity!="lacrimal":
                cast=chamber+"-physical-fluid-cast"
                graph+=claim(chamber,"a:hasNativeEnclosureWitness",iri(cast))
                graph+=claim(cast,"a:signedInsideConvention",sq("Inside fluid is negative in the sealed geometric fluid domain."))
        graph+=claim(sac,"a:drainsInto",iri(duct))+claim(duct,"a:opensAt",iri(ASSET+"#"+side+"-nasolacrimal-outlet"))
        for hemiretina in ("nasal","temporal"):
            target=next(s for s in SIDES if s!=side) if hemiretina=="nasal" else side
            graph+=claim(ASSET+"#"+side+"-"+hemiretina+"-hemiretinal-route","a:continuesAs",iri(ASSET+"#"+target+"-optic-tract"))
    for key,source_uri in REFERENCES.items():
        graph+=claim(ASSET,"dct:source",iri(source_uri))+claim(source_uri,"a:referenceScope",sq(key))
    for cavity in CAVITIES.values():
        graph+=claim(cavity,"a","a:NamedOcularCavity")
        graph+=claim(ASSET,"a:registeredCavity",iri(cavity))
        graph+=claim(cavity,"a:registeredIn",iri(ASSET))
    for i,joint in enumerate(rig_entries()):
        graph+=claim(joint["iri"],"a:skl2Slot",str(i))
        if "parent" in joint:
            graph+=claim(joint["iri"],"a:skl2Parent",iri(rig_entries()[joint["parent"]]["iri"]))
    for key,row in audited.items():
        id_=ASSET+"#"+key
        graph+=claim(id_,"a:cutTarget",iri(CAVITIES[row["cavityScope"]]))
        graph+=claim(id_,"a:boundSourceSha256",sq(row["source"]["sha256"]))
        graph+=claim(id_,"a:boundDescriptorSha256",sq(row["descriptor"]["sha256"]))
        graph+=claim(id_,"a:effectiveLumenTriangleCount",str(row["lumenTriangles"]))
    shapes=PREFIX+'''a:BilateralEyeShape a sh:NodeShape ; sh:targetClass a:BilateralOcularReference ; sh:property a:NamedCavitySet .
a:NamedCavitySet a sh:PropertyShape ; sh:path a:registeredCavity ; sh:minCount 3 ; sh:maxCount 3 ; sh:class a:NamedOcularCavity .
'''
    write_doc(run,"element.n3",graph)
    write_doc(run,"authorship.n3",PREFIX+claim(ASSET,"dct:creator",sq("Timothy Charles Holborn"))+claim(ASSET,"dct:license",iri(RIGHTS["licenseUrl"]))+claim(ASSET,"dct:rights",sq(RIGHTS["copyright"])))
    write_doc(run,"element.shacl.ttl",shapes)
    write_doc(run,"element.shex",NOTICE+f"PREFIX a: <{NS}>\n<BilateralEye> {{ a:registeredCavity IRI {{3}} }}\n")
    labels=["Signed aqueous, vitreous and duct geometry","Bilateral native SKL2 datum and bounded vergence","Geometric compartments, qualitative tissue transport","Outside chart","Adult reference with separate teaching fiber routes","Outside chart","Outside chart"]
    strata=("L0","L1","L2","L3","L4","L5","L6QuantumPhysics")
    write_doc(run,"manifest.q42.yaml",NOTICE+"schema: yaml-ld-q42/v2\nid: "+sq(ASSET)+"\nstrata:\n"+"".join(f"  {k}: {sq(v)}\n" for k,v in zip(strata,labels)))
    links="".join("\n- ["+key.replace("-"," ")+"]("+value+")" for key,value in REFERENCES.items())
    write_doc(run,"species.md",f"""# Bilateral ocular, visual and lacrimal anatomy

{RIGHTS["copyright"]}  
{RIGHTS["license"]} {RIGHTS["licenseUrl"]}

{SCOPE} {OPEN_SCOPE}

The primary uses metres with +X toward left, +Y superior and +Z anterior. Globe centers are 64 mm apart in this reference. The exact cardinal displays provide anatomical orientation. Registered side fields explicitly resolve the aqueous, vitreous, and nasolacrimal lumens. Side cuts document both eyes. The left medial oblique isolates the registered sac and proximal duct. The right segment uses a separate, same-coordinate transverse plane through the measured sac centre. The exact sagittal regional view is retained as an anatomical control.

Four native optic teaching volumes run along the registered prechiasmatic and postchiasmatic neighborhoods. Nasal paths traverse the midline and temporal paths remain ipsilateral. Fine continuous pathway volumes are a dissection layer for the gross optic nerve, chiasm and tract context. The modeled bounded vergence test preserves a fixed optic-canal endpoint.

The intentionally open duct proceeds toward the inferior nasal meatus. The meatus itself, nasal airway and tear flow are outside the fixture.
{links}
""")
    vaults={}
    for name in ("element",SLUG):
        vault=run/(name+".q42")
        if not vault.exists():
            native(["compile","--source",run/"element.n3","--out",vault,"--format","n3"],run/("compile-"+name+".log"))
        targets=sparql(run,vault,f"SELECT ?value WHERE {{ <{ASSET}> <{NS}registeredCavity> ?value }}",name+"-cavities")
        licenses=sparql(run,vault,f"SELECT ?license WHERE {{ <{ASSET}> <http://purl.org/dc/terms/license> ?license }}",name+"-rights")
        if {row["?value"] for row in targets}!=set(CAVITIES.values()) or [row["?license"] for row in licenses]!=[RIGHTS["licenseUrl"]]:
            raise RuntimeError("Native Q42 cavity or rights readback differs")
        vaults[name]=dict(vault=pin(vault),targets=targets,rights=licenses)
    vaults["referenceTerms"]=reference_ontology(run)
    save(run/"ontology-verification.json",vaults)
    return graph,shapes

def validate_model(run,primary,graph,shapes):
    positions,_=decode_geometry(primary)
    extent=max(max(p[k] for p in positions)-min(p[k] for p in positions) for k in range(3))
    fields=[("height_or_length_m",extent,"Derived"),("body_mass_kg","Unknown","Unknown"),
      ("cortical_bmd_g_cm3","Unknown","Unknown"),("kinematic_solver_regime","Bounded model of paired ocular vergence","ModelAssumption"),
      ("joint_swing_twist_limits",[.16,.16,-.16,.16],"ModelAssumption"),
      ("musculotendon_actuation_pathways","Unknown","Unknown"),
      ("multiscale_strata_l0_l6",["L0","L1","L2","L3","L4","L5","L6QuantumPhysics"],"Derived")]
    payload=dict(subject_class="HumanAnatomy",asset_10d_path=str(primary),
      fields=[dict(name=key,value=value,claim_basis=basis) for key,value,basis in fields],shapes_ttl=shapes)
    master=ASSET
    link=claim(ASSET,"a:registeredCavity",iri(CAVITIES["aqueous"]))
    wrong=claim(ASSET,"a:registeredCavity",sq(CAVITIES["aqueous"]))
    duplicated=claim(ASSET,"a:registeredCavity",iri(NEUTRAL))
    variants={2:graph,3:graph.replace(link,"",1),4:graph.replace(link,wrong,1),5:graph+duplicated}
    messages=[
      dict(jsonrpc="2.0",id=1,method="initialize",params={"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":PRODUCER,"version":"1"}}),
      dict(jsonrpc="2.0",method="notifications/initialized")]
    for key,variant in variants.items():
        messages.append(dict(jsonrpc="2.0",id=key,method="tools/call",
            params={"name":"synth_validate_model","arguments":dict(payload,data_ttl=variant)}))
    env=dict(os.environ,SYNTH_INPUT_ROOT=r"C:\github",SYNTH_OUTPUT_ROOT=str(HERE))
    proc=subprocess.run([str(SYNTH),"mcp"],cwd=HERE,env=env,input="".join(json.dumps(m)+"\n" for m in messages),
         capture_output=True,encoding="utf-8",check=True,timeout=180)
    write_doc(run,"native-model.log",proc.stdout+"\n"+proc.stderr)
    reports={}
    for line in proc.stdout.splitlines():
        if line.startswith("{"):
            doc=json.loads(line)
            if doc.get("id") in variants:
                rep=doc["result"]
                reports[doc["id"]]=rep.get("structuredContent") or json.loads(rep["content"][0]["text"])
    if reports[2]["status"]!="pass" or not reports[2]["shacl_extension_validation"]["conforms"]:
        raise RuntimeError("Actual positive graph failed native model validation")
    rejected={}
    for test,key in (("missing",3),("mistyped-literal",4),("extra-cavity",5)):
        outcome=reports[key]["shacl_extension_validation"]
        if outcome["conforms"] or not any(master in row["focus_node"] for row in outcome["results"]):
            raise RuntimeError(f"Native SHACL accepted invalid ocular binding: {test}")
        rejected[test]=outcome
    return dict(model=reports[2],nativeRejections=rejected)


def final():
    run=HERE/os.environ.get("W73_EYE_CANONICAL_RUN","canonical")
    run.mkdir(exist_ok=True)
    geometry=geometry_registration()
    save(HERE/"physical-chart-registration.json",geometry)
    connectivity=native_fields()
    save(HERE/"native-field-connectivity.json",connectivity)
    cuts()
    sections=check_cuts()
    exact={}
    roots=HERE/"native-open-context-repaired"
    for key,(_,_,plane,_) in BASE_SECTIONS.items():
        exact[key]=dict(planeABCD=plane,openNativeContext=pin(roots/"export"/(key+".10d")),
            allPhysicalContours=section_contours(decode_geometry(leaf(PRIMARY_KEY)),plane),
            scope="Untyped exact control. Native display preserves morphology without assigning a shared cavity pick to the plane.")
    save(HERE/"exact-anatomical-controls.json",exact)
    save(HERE/"bounded-vergence.json",vergence())
    save(HERE/"native-chart-provenance.json",dict(priorChartVerification=pin(PRIOR/"canonical/cut-verification.json"), priorChartSources=pin(PRIOR/"canonical/source-register.json"), adaptedControls=pin(HERE/"source_chart.py"), references=REFERENCES))
    graph,shapes=metadata(run,sections)
    source_dir=leaf(PRIMARY_KEY).parent
    pairs=[(SLUG+extension,extension[1:],source_dir/(SLUG+extension)) for extension in (".10d",".sdfb")]
    for side in SIDES:
        for scope in CAVITIES:
            base_key=side+"-"+scope
            keys=(base_key+"-repaired",) if scope=="lacrimal" else (base_key,)
            if scope!="lacrimal":
                cast=fluid_leaf(side,scope)
                pairs.extend(((cast.name,"10d",cast),(cast.with_suffix(".sdfb").name,"sdfb",cast.with_suffix(".sdfb"))))
            for key in keys:
                ref=leaf(key)
                pairs.extend(((ref.name,"10d",ref),(key+".sdfb","sdfb",ref.parent/(key+".sdfb"))))
    bound={name for name,_,_ in pairs}
    for selected,row in sections.items():
        src=Path(row["source"]["path"])
        if src.name not in bound:
            field=src.parent/(src.name.removesuffix("-section-source.10d")+".sdfb")
            pairs.extend(((src.name,"10d",src),(field.name,"sdfb",field)))
            bound.add(src.name)
    for key in sections:
        rel="sections/"+key+".json"
        pairs.append((rel,"json",active_cut_root()/"export"/rel))
    for name in ("element.n3","element.shacl.ttl","element.shex","authorship.n3","element.q42",SLUG+".q42","manifest.q42.yaml","ontology-verification.json","species.md"):
        pairs.append((name,"text" if name.endswith(".md") else name.rsplit(".",1)[-1],run/name))
    audit_names=("physical-chart-registration.json","native-field-connectivity.json","bilateral-cut-audit.json","exact-anatomical-controls.json","bounded-vergence.json","native-chart-provenance.json",section_plan().name)
    for name in audit_names:
        pairs.append(("verification/"+name,"json",HERE/name))
    if "transverse" in section_plan().stem:
        evidence=HERE/"right-duct-geometry-sweep/right-lacrimal-local-sac.json"
        pairs.append(("verification/independent-right-sac-axis-transverse-native-replay.json","json",evidence))
        pairs.append(("verification/right_duct_scan.py","text",HERE/"right_duct_scan.py"))
    for name in ("author.py","source_chart.py","crossings.py"):
        pairs.append(("verification/"+name,"text",HERE/name))
    retained_sources={HERE/("seal-"+PRIMARY_KEY)/"source.vibe", active_cut_root()/"source.vibe",
                      roots/"source.vibe", HERE/"native-pathways-sheath-fit/source.vibe"}
    for side in SIDES:
        retained_sources.add(HERE/("seal-"+side+"-lacrimal-repaired")/"source.vibe")
        pairs.append(("authoring/"+side+"-fluid-domains.vibe","vibe",HERE/"native-fluid-domains"/side/"source.vibe"))
    retained_sources.update(Path(row["source"]["path"]).parent.parent/"source.vibe" for row in sections.values())
    for source_path in sorted(retained_sources):
        pairs.append(("authoring/"+source_path.parent.name+".vibe","vibe",source_path))
    for path in sorted((roots/"export").glob("*.10d")):
        if path.stem not in BASE_SECTIONS and "aqueous-oblique" in path.stem:
            continue
        pairs.append(("supplementary/open-sections/"+path.name,"10d",path))
    for path in sorted(roots.glob("*/*-view-assumed.png")):
        pairs.append(("supplementary/open-sections/"+path.parent.name+"/"+path.name,"png",path))
    path_root=HERE/"native-pathways-sheath-fit"
    for path in sorted((path_root/"export").glob("*.10d")):
        pairs.append(("supplementary/optic-fiber/"+path.name,"10d",path))
    for path in sorted((path_root/"preview").glob("*-view-assumed.png")):
        pairs.append(("supplementary/optic-fiber/"+path.name,"png",path))
    members=bind(run,pairs)
    bundle=run/(SLUG+".hmc")
    save(run/"member-verification.json",verify_hmc_members(bundle,run/"export",members))
    strict=run/"strict"
    strict.mkdir(exist_ok=True)
    replay=strict/bundle.name
    if not replay.exists():
        native(["produce","--reopen",bundle,"--out",replay,"--export-dir",strict/"export"],run/"reopen.log")
    if sha(bundle)!=sha(replay):
        raise RuntimeError("Strict reopen differs")
    primary=run/"export"/(SLUG+".10d")
    if not (run/"preview").exists():
        native(["preview","--asset",primary,"--out",run/"preview","--hmc",bundle,"--asset-key",MEMBER],run/"preview.log")
    verify=native(["verify-outputs",run/"export"],run/"verify.log")
    if json.loads(verify.stdout)["overall_technical_status"]!="pass":
        raise RuntimeError("Native output verification failed")
    topology=inspect_leaf(primary)
    if topology["meshTriangles"]<5500 or not all(topology[key] for key in ("hasHolo","hasSdfb","hasCbld","hasSkl2")):
        raise RuntimeError("Primary triangle or native section minimum failed")
    save(run/"native-model-validation.json",validate_model(run,primary,graph,shapes))
    save(run/"native-rig-q42-parity.json",native_rig(primary,run))
    proofs=[pin(HERE/name) for name in audit_names]
    if "transverse" in section_plan().stem:
        proofs.append(pin(HERE/"right-duct-geometry-sweep/right-lacrimal-local-sac.json"))
    proofs.extend(pin(run/name) for name in ("member-verification.json","native-model-validation.json","native-rig-q42-parity.json","ontology-verification.json"))
    files={key:pin(path) for key,path in {"leaf":primary,"field":primary.with_suffix(".sdfb"),"bundle":bundle,
         "elementVault":run/"element.q42","structureVault":run/(SLUG+".q42")}.items()}
    views={label:pin(run/"preview"/(stem+"-view-assumed.png")) for label,stem in (("front","front"),("side","side"),("threeQuarter","three-quarter"))}
    metadata_row=dict(job=JOB,assetId=ASSET,producer=PRODUCER,scope=SCOPE,openScope=OPEN_SCOPE)
    selection=HERE/"selection.json"
    save(selection,dict(rows=[dict(**metadata_row,mode="repaired",packageRoot=HERE.as_posix(),files=files,threeViews=views,strictHmc=pin(replay),reviewEvidence=proofs)]))
    artifacts={path for path in run.rglob("*") if path.is_file() and "strict/export" not in path.as_posix() and not path.name.endswith(".lock")}
    artifacts.update(Path(p["path"]) for p in proofs)
    artifacts.update((selection,HERE/"author.py",HERE/"source_chart.py",HERE/"crossings.py"))
    save(HERE/"producer-handoff.json",dict(**metadata_row,canonicalSlug=SLUG,candidateRun=run.as_posix(),
         package=pin(bundle),strict=pin(replay),reopenMatch=True,primary=topology,cutaways=sections,
         cavityIriGate={"pass":True},artifacts=[pin(path) for path in sorted(artifacts)]))


def physical_probe():
    rows,mesh=anatomical_blocks(tuple(SIDES),True,repair=True)
    rows.append(invoke("probe","manifold.compile_10d",f'{{mesh:{mesh},entity_iri:"{ASSET}"}}'))
    run=HERE/"native-uncut-terminal-repair"
    execute_vibe(run,source(rows,{"raw-bilateral-chart.10d":"probe"}),"raw-bilateral-chart.hmc")
    p=run/"export/raw-bilateral-chart.10d"
    from crossings import surface_pair_screen
    v,f=decode_geometry(p)
    results={name:section_contours((v,f),plane) for name,(_,_,plane,_,_) in section_assignments().items()}
    save(run/"crossing-and-cut-probe.json",dict(topology=inspect_leaf(p),crossings=surface_pair_screen(v,f),contours=results))


if __name__=="__main__" and sys.argv[1] in {"final","geometry","fields","cuts","vergence","physical","cut-probe","fluid-domains"}:
    commands={"final":final,"geometry":geometry_registration,"fields":native_fields,"cuts":lambda:(cuts(),check_cuts()),"vergence":vergence,"physical":physical_probe,"cut-probe":lambda:cuts(True),"fluid-domains":fluid_domains}
    result=commands[sys.argv[1]]()
    if result is not None:
        print(json.dumps(result))
