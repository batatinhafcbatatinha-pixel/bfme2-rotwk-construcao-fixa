from sage_map import *
def scriptheader(data,ver):
    r=Reader(data);names=[r.string() for _ in range(4)];flags=r.read(6)
    if ver>=2:r.read(4)
    if ver==5:r.read(5)
    if ver>=3:r.read(7);r.string()
    if ver>=4:r.string()
    if ver>=6:r.read(6)
    return data[:r.p],names,flags,data[r.p:]
def walk(m,chunk,path=''):
    idx,ver,data=chunk;name=m.names[idx]
    if name=='Script':
        head,names,flags,sub=scriptheader(data,ver);path+='/'+names[0]
    elif name=='ScriptGroup':
        r=Reader(data);path+='/'+r.string();r.read(2 if ver>=2 else 1);sub=data[r.p:]
    elif name in ('PlayerScriptsList','ScriptList','OrCondition'):sub=data
    else:
        if name in ('ScriptAction','ScriptActionFalse','Condition'):
            r=Reader(data);typ=r.u32();internal=''
            if ver>=(4 if name=='Condition' else 2):
                key=r.u32();internal=m.names[key>>8]
            args=[]
            for _ in range(r.u32()):
                t=r.u32()
                if t==16:args.append((t,r.unpack('fff')))
                else:args.append((t,*r.unpack('if'),r.string()))
            yield path,name,ver,typ,internal,args
        return
    for subc in chunks(sub):yield from walk(m,subc,path)
def props(r,m):
    out=[]
    for _ in range(r.u16()):
        key=r.u32();t=key&255;n=m.names[key>>8]
        if t==0:val=r.read(1)[0]
        elif t==1:val=r.unpack('i')[0]
        elif t==2:val=r.unpack('f')[0]
        elif t in (3,5):val=r.string()
        elif t==4:val=r.read(r.u16()*2).decode('utf-16le')
        else:raise ValueError(t)
        out.append((n,t,val))
    return out
def objects(m):
    out=[]
    for c in chunks(m.chunk('ObjectsList')[2]):
        r=Reader(c[2]);xyz=r.unpack('fff');angle=r.unpack('f')[0];road=r.u32();typ=r.string();p=props(r,m);assert r.p==len(r.data)
        out.append((typ,xyz,angle,p,c))
    return out
if __name__=='__main__':
    from build_prototype import VFS
    import json
    v=VFS('RotWK');results=[]
    for name in v.files:
        if name.startswith('libraries/') and name.endswith('.map'):
            try:
                m=Map(v.read(name))
                for x in walk(m,m.chunk('PlayerScriptsList')):
                    if any(s in x[4].lower() for s in ('foundation','reference','credit','buildable','control','object_type','objecttype','command_button')):results.append([name,*x])
            except Exception as e:print(name,type(e).__name__,str(e))
    Path('work/script_samples.json').write_text(json.dumps(results,indent=2));print(len(results),'samples')
    for name in ('maps/map mp fords of isen/map mp fords of isen.map','maps/map mp fords of isen ii/map mp fords of isen ii.map'):
        m=Map(v.read(name));obs=objects(m)
        Path('work/'+Path(name).stem+'_objects.json').write_text(json.dumps([(t,xyz,a,p) for t,xyz,a,p,c in obs],indent=2))
        print(name,[(t,xyz,p) for t,xyz,a,p,c in obs if t in ('Waypoint','OutpostFlag','EconomyPlotFlag','SignalFire','CaptureFlag','FarmTemplate') or 'Outpost' in t])
