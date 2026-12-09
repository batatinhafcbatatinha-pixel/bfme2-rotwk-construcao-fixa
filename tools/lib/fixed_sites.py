"""Fixed-site map objects and BFME-native AI script serialization."""
from sage_map import *
from script_map import objects, walk
import math

def chunk(m, name, version, data):
    return [m.nameid(name), version, data]

def content(m, name, typ, internal, args):
    # Use native BFME versions with internal names, before optional enabled flags.
    version = 4 if name == 'Condition' else 2
    data = struct.pack('<III', typ, (m.nameid(internal) << 8) | 3, len(args))
    for t, value in args:
        data += struct.pack('<Iif', t, value if isinstance(value, int) else 0, 0.)
        data += string(value if isinstance(value, str) else '')
    return chunk(m, name, version, data)

def script(m, name, conditions, actions, interval=8):
    header = string(name) + string('') * 3
    header += bytes([1, 0, 1, 1, 1, 0]) + struct.pack('<I', interval)
    header += bytes([0, 0]) + struct.pack('<iB', 0, 1) + string('') + string('ALL')
    conditions = chunk(m, 'OrCondition', 1, packchunks(conditions))
    return chunk(m, 'Script', 4, header + packchunks([conditions, *actions]))

def ai_library(v, factions):
    name = 'libraries/ai_men of the west/ai_men of the west.map'
    m = Map(v.read(name))
    lists = chunks(m.chunk('PlayerScriptsList')[2])
    assert len(lists) == 2 and m.names[lists[1][0]] == 'ScriptList'
    new = []
    def action(typ, internal, args): return content(m, 'ScriptAction', typ, internal, args)
    def condition(typ, internal, args): return content(m, 'Condition', typ, internal, args)
    for side, fac in factions.items():
        for i, building in enumerate(fac['AI_plan']):
            ref = 'FP_AI_' + side + '_' + str(i)
            plot = f'FP_{side}Plot{i}'
            new.append(script(m, ref + '_Find', [condition(3, 'CONDITION_TRUE', [])], [
                action(491, 'SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER',
                       [(61, plot), (11, '<This Player>'), (3, 'PlyrCivilian/teamPlyrCivilian'), (54, ref)])]))
            # The engine owns affordability, occupancy and build-time handling.
            # No object spawning, free construction or money manipulation.
            new.append(script(m, ref + '_Build', [
                condition(30, 'NAMED_OWNED_BY_PLAYER', [(14, ref), (11, '<This Player>')])], [
                action(386, 'BUILD_BUILDING_ON_FOUNDATION', [(15, building), (14, ref)])]))
    for i in range(8):
        ref = ('FP_Outpost' + str(i)) if i < 2 else ('FP_Settlement' + str(i - 2))
        new.append(script(m, 'FP_Claim_' + str(i), [
            condition(121, 'NAMED_BASE_UNPACKABLE_FOR_PLAYER', [(14, ref), (11, '<This Player>')])], [
            action(381, 'NAMED_BASE_UNPACK', [(14, ref), (54, 'FP_AI_Claimed' + str(i))])], 12))
    # Original combat/recruitment scripts remain byte-for-byte intact.
    lists[1][2] += packchunks(new)
    m.chunk('PlayerScriptsList')[2] = packchunks(lists)
    data = m.bytes()
    parsed = Map(data)
    assert len(list(walk(parsed, parsed.chunk('PlayerScriptsList')))) > len(new)
    return name, data, len(new)

def encode_props(m, values):
    data = struct.pack('<H', len(values))
    for name, typ, value in values:
        data += struct.pack('<I', m.nameid(name) << 8 | typ)
        if typ == 0: data += bytes([value])
        elif typ == 1: data += struct.pack('<i', value)
        elif typ == 2: data += struct.pack('<f', value)
        elif typ in (3, 5): data += string(value)
        elif typ == 4: data += struct.pack('<H', len(value)) + value.encode('utf-16le')
        else: raise ValueError(typ)
    return data

def terrain_candidates(m, obs):
    """Fallback for scenario maps without EA farm-placement markers."""
    _,version,data=m.chunk('HeightMapData');r=Reader(data)
    width,height,border,count=r.unpack('IIII')
    r.read(count*(16 if version>=6 else 8));area=r.u32();assert area==width*height
    heights=r.data[r.p:];stride=2 if version>=5 else 1;scale=.0390625 if stride==2 else .625
    _,blendversion,blend=m.chunk('BlendTileData')
    size=4 if 14<=blendversion<24 else 2
    bits=blend[4+area*(2+3*size):];bitstride=(width+7)//8
    def value(x,y):
        ix=round(x/10)+border;iy=round(y/10)+border
        if not (0<=ix<width and 0<=iy<height):return None
        if bits[iy*bitstride+ix//8] & (1<<(ix%8)):return None
        return int.from_bytes(heights[(iy*width+ix)*stride:(iy*width+ix+1)*stride],'little')*scale
    anchors=[xyz for t,xyz,a,p,c in obs if not t.startswith('*') and any(k in t.lower() for k in ('wall','tower','keep','fortress','lair','rock','outpost','inn','shipwright'))]
    candidates=[]
    for x in range(300,(width-2*border)*10-300,180):
        for y in range(300,(height-2*border)*10-300,180):
            vals=[value(x+dx,y+dy) for dx in (-230,-115,0,115,230) for dy in (-230,-115,0,115,230)]
            if any(h is None for h in vals) or max(vals)-min(vals)>14:continue
            if any(math.hypot(x-p[0],y-p[1])<300 for p in anchors):continue
            candidates.append((float(x),float(y),0.))
    return candidates

def add_sites(data, mapname=''):
    m = Map(data); obs = objects(m)
    starts = [xyz for t, xyz, a, props, c in obs if any(n == 'waypointName' and 'Start' in str(v) and 'Player_' in str(v) for n, _, v in props)]
    farms = [(xyz, props, c) for t, xyz, a, props, c in obs if t == 'FarmTemplate']
    assert len(starts)>=2,mapname
    placement='native farm marker'
    if not farms:
        placement='terrain passability and slope fallback'
        sample=next((p,c) for t,xyz,a,p,c in obs if not t.startswith('*'))
        properties=[('objectInitialHealth',1,100),('objectEnabled',0,1),('objectIndestructible',0,0),('objectUnsellable',0,0),('objectPowered',0,1),('objectRecruitableAI',0,1),('objectTargetable',0,0),('objectBasePriority',1,40),('objectBasePhase',1,1),('originalOwner',3,'PlyrNeutral/teamPlyrNeutral')]
        farms=[(p,properties,sample[1]) for p in terrain_candidates(m,obs)]
    dist = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1])
    if 'fords of isen' in mapname and len(starts) == 2:
        targets = [(1200, 450), (2620, 2820), (700, 1200), (1730, 230), (2050, 2720), (3220, 1800), (1250, 1450), (2640, 1650)]
    elif 'fords of isen' in mapname and len(starts)==4:
        targets = [(1735, 263), (4107, 2851), (980, 865), (4255, 1673), (2297, 425), (3529, 2833), (2797, 935), (2557, 1799)]
    else:
        targets=None
    selected = []; added = []; site_manifest = []
    for i in range(8):
        candidates = [(xyz, props, c) for xyz, props, c in farms
                      if min(dist(xyz, p) for p in starts) >= 620
                      and all(dist(xyz, p) >= 430 for p in selected)]
        if not candidates:break
        if targets:
            xyz, props, original=min(candidates,key=lambda row:dist(row[0],targets[i]))
        elif i<2:
            xyz,props,original=max(candidates,key=lambda row:min(dist(row[0],p) for p in starts+selected))
        else:
            target=starts[(i-2)%len(starts)]
            xyz,props,original=min(candidates,key=lambda row:dist(row[0],target))
        selected.append(xyz)
        name = f'FP_Outpost{i}' if i < 2 else f'FP_Settlement{i-2}'
        typ = f'FP_OutpostFlag{i}' if i < 2 else 'FP_SettlementFlag'
        props = [(n, t, v) for n, t, v in props if n not in ('uniqueID', 'objectName', 'objectLayer')]
        props += [('uniqueID', 3, name), ('objectName', 3, name), ('objectLayer', 3, 'Fixed construction sites')]
        added.append(chunk(m, 'Object', original[1], struct.pack('<ffffI', *xyz, 0., 0) + string(typ) + encode_props(m, props)))
        site_manifest.append({'name': name, 'type': typ, 'position': xyz, 'placement':placement, 'nearest_start_distance': min(dist(xyz, p) for p in starts)})
    before = m.chunk('ObjectsList')[2]
    m.chunk('ObjectsList')[2] = before + packchunks(added)
    result = m.bytes()
    assert len(objects(Map(result))) == len(obs) + len(added)
    return result, site_manifest
