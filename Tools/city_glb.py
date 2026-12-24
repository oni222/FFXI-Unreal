from pathlib import Path
import os
import struct,json,collections,sys
d=Path(__file__).resolve().parents[1]/'Saved'/os.getenv('RILL_REGION','Sandy')
v=[];uv=[];faces=collections.defaultdict(list)
for line in open(d/'City.obj'):
    if line.startswith('v '):
        x,y,z=map(float,line.split()[1:])
        v.append((x,-y,-z))
    elif line.startswith('vt '):
        a,b=map(float,line.split()[1:3]);uv.append((a,1-b))
    elif line.startswith('usemtl'): mat=line[7:].strip()
    elif line.startswith('f '): faces[mat].extend(int(i.split('/')[0])-1 for i in line.split()[1:])
print('bounds',[(min(c),max(c)) for c in zip(*v)])
files={x.stem.strip():x for x in d.glob('*.png')}
g=dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(name='Sandy',mesh=0)],meshes=[dict(name='Sandy',primitives=[])],accessors=[],bufferViews=[],materials=[],textures=[],images=[])
buf=bytearray()
def view(data):
    idx=len(g['bufferViews'])
    g['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(data)))
    buf.extend(data);buf.extend(b'\0'*(-len(buf)%4))
    return idx
def acc(data,kind,n,ct=5126,**kw):
    idx=len(g['accessors'])
    g['accessors'].append(dict(bufferView=view(data),componentType=ct,type=kind,count=n,**kw))
    return idx
for name,idx in faces.items():
    if name not in files:
        print(name,len(idx));continue
    j=len(g['materials']);stem=name.split()[-1] if d.name=='Sandy' else 'ZoneTex'+str(j)
    g['images'].append(dict(name='T_'+stem,bufferView=view(files[name].read_bytes()),mimeType='image/png'))
    g['textures'].append(dict(source=j))
    g['materials'].append(dict(name='M_'+stem,doubleSided=True,alphaMode='MASK',alphaCutoff=.4,pbrMetallicRoughness=dict(baseColorTexture=dict(index=j),metallicFactor=0,roughnessFactor=.85)))
    # Keep full collision and render detail on SM5. Avoid quadratic mesh rebuilds.
    stride=15000 if d.name=='West' else len(idx)
    all_indices=idx
    for offset in range(0,len(all_indices),stride):
        idx=all_indices[offset:offset+stride]
        keys=dict.fromkeys(idx); keys={k:i for i,k in enumerate(keys)}
        points=[v[i] for i in keys]
        pos=acc(b''.join(struct.pack('<3f',*p) for p in points),'VEC3',len(keys),min=list(map(min,zip(*points))),max=list(map(max,zip(*points))))
        tex=acc(b''.join(struct.pack('<2f',*uv[i]) for i in keys),'VEC2',len(keys))
        ix=acc(b''.join(struct.pack('<I',keys[i]) for i in idx),'SCALAR',len(idx),5125)
        g['meshes'][0]['primitives'].append(dict(attributes=dict(POSITION=pos,TEXCOORD_0=tex),indices=ix,material=j))
prims=g['meshes'][0]['primitives']
g['meshes']=[dict(name='Part_'+str(i),primitives=[p]) for i,p in enumerate(prims)]
g['nodes']=[dict(name='Part_'+str(i),mesh=i) for i in range(len(prims))]
g['scenes'][0]['nodes']=list(range(len(prims)))
surfaces=[n for n in faces if n in files]
(d/'parts.json').write_text(json.dumps([surfaces[p['material']] for p in prims]))
g['buffers']=[dict(byteLength=len(buf))]
s=json.dumps(g).encode();s+=b' '*(-len(s)%4)
(d/'District.glb').write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(s)+len(buf),len(s),b'JSON')+s+struct.pack('<I4s',len(buf),b'BIN\0')+buf)
