# shared/bl shared/finish.py [quick] : car.blend + spec.json of the current folder -> game/<id>.glb, game/<id>_lo.glb, game/<id>.json
# Joins the parts, bakes how much sky each vertex sees (Cycles), thins a light version, and writes small files: 16 bit positions and normals (8 bits show as blocks in the reflections of flat panels). "quick" bakes roughly.
import bpy, json, math, os, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import load, parts, places
from mathutils import Matrix
from mathutils.kdtree import KDTree
quick = 'quick' in sys.argv; S = load(); ID = os.path.basename(os.getcwd()); sc = bpy.context.scene; os.makedirs('game', exist_ok=True); warn = []
LIMIT = {'body_hi': 120000, 'body_lo': 21000, 'wheel_hi': 9000, 'wheel_lo': 1700, 'caliper': 1200}
tris = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)

def solid(objs):                                                                        # copies with modifiers applied, in world space, triangles only
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); me.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0: me.flip_normals()
        c = bpy.data.objects.new(o.name, me); sc.collection.objects.link(c)
        for i, s in enumerate(o.material_slots):                                        # materials linked to the object instead of the mesh
            if i < len(me.materials): me.materials[i] = s.material
        if len(me.polygons): out.append(c)
    return out
def thin(objs, limit):                                                                  # every part on its own; small parts lose less than big ones
    n = [tris(o) for o in objs]; lo, hi = 0., 1.
    for _ in range(30):
        k = (lo + hi) / 2; t = sum(min(a, max(12, k * a ** .82 * 6)) for a in n)
        lo, hi = (lo, k) if t > limit * .93 else (k, hi)
    for o, a in zip(objs, n):
        r = min(1, max(12, lo * a ** .82 * 6) / a)
        if r < .99 and not any(m and m.name.startswith('m_Plate') for m in o.data.materials): m = o.modifiers.new('thin', 'DECIMATE'); m.ratio = r; m.use_collapse_triangulate = True
    new = solid(objs)
    for o in objs: bpy.data.objects.remove(o)
    return new
def join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = o.data.name = name; o.data.validate()
    return o

def bake(o, helpers, rays=24 if quick else 128, reach=1.6):                             # sky seen from every vertex, with the ground and the wheels in place
    me = o.data
    for a in [a for a in me.color_attributes]: me.color_attributes.remove(a)
    a = me.color_attributes.new('ao', 'FLOAT_COLOR', 'POINT'); me.color_attributes.active_color = a
    for h in sc.objects: h.hide_render = h != o and h not in helpers
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = rays; sc.render.threads_mode = 'FIXED'; sc.render.threads = 6
    if not sc.world: sc.world = bpy.data.worlds.new('w')
    sc.world.light_settings.distance = reach; bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
    v = np.empty(len(me.vertices) * 4, np.float32); a.data.foreach_get('color', v); v = v.reshape(-1, 4)[:, 0]
    e = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); s, n = v.copy(), np.ones(len(v))      # one round of smoothing takes out the grain
    np.add.at(s, e[:, 0], v[e[:, 1]]); np.add.at(s, e[:, 1], v[e[:, 0]]); np.add.at(n, e.ravel(), 1); return np.clip(s / n, 0, 1)

def raw(name, co, tri, mat=None, no=None, mats=()):                                      # a mesh from plain arrays
    me = bpy.data.meshes.new(name); n = len(tri); me.vertices.add(len(co)); me.loops.add(n * 3); me.polygons.add(n); me.vertices.foreach_set('co', np.asarray(co, np.float32).ravel()); me.loops.foreach_set('vertex_index', np.asarray(tri, np.int32).ravel()); me.polygons.foreach_set('loop_start', np.arange(0, n * 3, 3, dtype=np.int32))
    for m in mats: me.materials.append(m)
    if mat is not None: me.polygons.foreach_set('material_index', np.asarray(mat, np.int32))
    me.polygons.foreach_set('use_smooth', np.full(n, no is not None)); me.update(calc_edges=True)
    if no is not None: me.normals_split_custom_set(no.reshape(-1, 3).tolist())
    return me
def orient(o, wall, clear, least):
    # Blender draws both sides of a face, the game only the front. Turns every patch that shows more of its back, and gives sheets seen from both sides a second side, 3 mm behind the first.
    # wall: what stands behind (the ground, the car beside a wheel); clear: one can look through the glass; least: share of open sky from which a back gets its second side
    me = o.data; me.calc_loop_triangles(); T = len(me.loop_triangles); get = lambda c, k, n, t: (lambda a: (c.foreach_get(k, a), a)[1])(np.empty(n, t))
    co = get(me.vertices, 'co', len(me.vertices) * 3, np.float32).reshape(-1, 3); vi = get(me.loops, 'vertex_index', len(me.loops), np.int32); tl = get(me.loop_triangles, 'loops', T * 3, np.int32).reshape(-1, 3); mat = get(me.loop_triangles, 'material_index', T, np.int32); no = get(me.corner_normals, 'vector', len(me.loops) * 3, np.float32).reshape(-1, 3)[tl]; tri = vi[tl]
    x = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]]); size = np.linalg.norm(x, axis=1); ok = size > 1e-10; tri, mat, no, x, size = tri[ok], mat[ok], no[ok], x[ok] / size[ok, None], size[ok]; T = len(tri)
    names = [m.name.split('.')[0] if m else 'm_Black' for m in me.materials] or ['m_Black']; glass = np.isin(mat, [i for i, n in enumerate(names) if n in ('m_Glass', 'm_Lens')])
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]).astype(np.int64); f = np.tile(np.arange(T), 3); V = len(co); key = np.sort(e, 1) @ [V, 1]; way = e[:, 0] < e[:, 1]; i = np.lexsort((way, key)); k = key[i]; twin = np.flatnonzero((k[1:] == k[:-1]) & (way[i][1:] != way[i][:-1])); full = np.unique(k, return_counts=True); two = np.isin(k[twin], full[0][full[1] == 2]); A, B = f[i][twin[two]], f[i][twin[two] + 1]
    patch = np.arange(T)                                                                # patches: triangles that meet in an edge and wind the same way round
    while True:
        low = np.minimum(patch[A], patch[B]); new = patch.copy(); np.minimum.at(new, patch[A], low); np.minimum.at(new, patch[B], low); new = new[new]; new = new[new]
        if (new == patch).all(): break
        patch = new
    mid = co[tri].mean(1); side = np.where(np.abs(x[:, :1]) < .7, [[1., 0, 0]], [[0, 1., 0]]); u = np.cross(x, side); u /= np.linalg.norm(u, axis=1, keepdims=True); w = np.cross(x, u); dots = []
    for s in (1, -1): c = mid + x * s * .001; dots.append(np.stack([c + u * .0004, c + (w * s - u) * .0004, c - (w * s + u) * .0004], 1))            # a speck on each side of every triangle measures how much sky it sees
    d = bpy.data.objects.new('dots', raw('dots', np.concatenate(dots).reshape(-1, 3), np.arange(T * 6).reshape(-1, 3))); body = bpy.data.objects.new('body', raw('body', co, tri[~glass] if clear else tri))
    for q in (d, body): sc.collection.objects.link(q)
    v = bake(d, [body, wall], 32, 12.).reshape(-1, 3).mean(1); front, back = v[:T], v[T:]; [bpy.data.objects.remove(q) for q in (d, body)]
    turn = (np.bincount(patch, size * back, T) > np.bincount(patch, size * front, T) * 1.05 + 1e-9)[patch]; tri[turn] = tri[turn][:, ::-1]; no[turn] = -no[turn][:, ::-1]; back = np.where(turn, front, back)
    more = back > least; pane = mid[mat == names.index('m_Glass')][:, 2] if clear and 'm_Glass' in names else []
    if len(pane): more |= (mid[:, 2] > (min(pane) + max(pane)) / 2) & (back > 0)         # roof and pillars always, one sees them through the windows
    grow = lambda m: (lambda g: (np.logical_or.at(g, A, m[B]), np.logical_or.at(g, B, m[A]), g)[2])(m.copy())
    for _ in range(6): more = grow(more)                                                # grown and shrunk again: closes the gaps between them
    for _ in range(5): more = ~grow(~more)
    more &= ~glass
    t2 = tri[more]; n2 = no[more]; used, inv = np.unique(t2, return_inverse=True); vn = np.zeros((len(co), 3)); np.add.at(vn, t2.ravel(), n2.reshape(-1, 3)); vn = vn[used] / (np.linalg.norm(vn[used], axis=1, keepdims=True) + 1e-9)
    mats = list(me.materials) or [bpy.data.materials.get('m_Black') or bpy.data.materials.new('m_Black')]; dark = next((i for i, n in enumerate(names) if n == 'm_Black'), None)
    if dark is None: mats.append(bpy.data.materials.get('m_Black') or bpy.data.materials.new('m_Black')); dark = len(mats) - 1
    m2 = np.where(np.isin(mat[more], [i for i, n in enumerate(names) if n == 'm_Paint']), dark, mat[more]); seen = size[turn].sum() / size.sum()
    o.data = raw(o.name, np.concatenate([co, co[used] - vn * .003]), np.concatenate([tri, inv.reshape(-1, 3)[:, ::-1] + len(co)]), np.concatenate([mat, m2]), np.concatenate([no, -n2[:, ::-1]]), mats)
    print(f'{o.name}: turned {len(np.unique(patch[turn]))} of {len(np.unique(patch))} patches ({seen:.0%} of the surface), second side for {more.sum()} of {T} triangles')

def arrays(o, ao):                                                                      # one entry per vertex, normal and uv that differ; one index list per material
    me = o.data; me.calc_loop_triangles(); L, T = len(me.loops), len(me.loop_triangles)
    vi = np.empty(L, np.int32); me.loops.foreach_get('vertex_index', vi); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    no = np.empty(L * 3, np.float32); me.corner_normals.foreach_get('vector', no); no = no.reshape(-1, 3)
    tl = np.empty(T * 3, np.int32); me.loop_triangles.foreach_get('loops', tl); tm = np.empty(T, np.int32); me.loop_triangles.foreach_get('material_index', tm); tl = tl.reshape(-1, 3)
    p = co[vi]; a = tl.copy(); x = np.cross(p[a[:, 1]] - p[a[:, 0]], p[a[:, 2]] - p[a[:, 0]]); ok = np.linalg.norm(x, axis=1) > 1e-10; tl, tm = tl[ok], tm[ok]
    big = np.abs(no).argmax(1); uv = np.where((big == 0)[:, None], p[:, [1, 2]], np.where((big == 1)[:, None], p[:, [0, 2]], p[:, [0, 1]])) * 4                      # carbon weave: laid on from the nearest side, 4 repeats a metre
    names = [m.name.split('.')[0] if m else 'm_Black' for m in me.materials] or ['m_Black']
    for i, n in enumerate(names):                                                       # number plate: one picture across its whole face, read from behind
        if n != 'm_Plate': continue
        l = tl[tm == i].ravel()
        if len(l): q = p[l]; lo, hi = q.min(0), q.max(0); uv[l, 0] = (hi[0] - q[:, 0]) / max(1e-4, hi[0] - lo[0]); uv[l, 1] = 1 - (q[:, 2] - lo[2]) / max(1e-4, hi[2] - lo[2])
    uv = uv if any(n in ('m_Carbon', 'm_Plate') for n in names) else uv * 0
    for i, n in enumerate(names):
        if n not in ('m_Carbon', 'm_Plate'): uv[tl[tm == i].ravel()] = 0               # nobody looks at the others; equal values let vertices be shared
    key = np.column_stack([vi, np.round(no * 1000).astype(np.int32), np.round(uv * 1024).astype(np.int32)]); used = np.unique(tl); _, first, inv = np.unique(key[used], axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    to = np.zeros(L, np.int64); to[used] = inv; src = used[first]; groups = {}
    for i, n in enumerate(names):
        t = tl[tm == i]
        if len(t): groups.setdefault(n, []).append(to[t])
    g = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)                             # to the game's axes: up is y, the nose z
    return g(p[src]), g(no[src]), uv[src], ao[vi[src]], {n: np.concatenate(t) for n, t in groups.items()}

def order(ix, n):                                                                       # neighbouring triangles together, so the graphics card's vertex cache helps
    key = np.sort(ix, 1); return ix[np.lexsort((key[:, 1], key[:, 0]))]
def write(path, meshes):
    J = {'asset': {'version': '2.0', 'generator': 'apex coast'}, 'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'], 'scene': 0, 'scenes': [{'nodes': []}], 'nodes': [], 'meshes': [], 'materials': [], 'accessors': [], 'bufferViews': [], 'buffers': []}; B = bytearray()
    def view(b, target, stride=None):
        while len(B) % 4: B.append(0)
        J['bufferViews'].append({'buffer': 0, 'byteOffset': len(B), 'byteLength': len(b), 'target': target, **({'byteStride': stride} if stride else {})}); B.extend(b); return len(J['bufferViews']) - 1
    def acc(**k): J['accessors'].append(k); return len(J['accessors']) - 1
    for name, (p, n, uv, ao, groups) in meshes.items():
        mid, half = (p.max(0) + p.min(0)) / 2, float((p.max(0) - p.min(0)).max() / 2); used = np.unique(np.concatenate([g.ravel() for g in groups.values()])); prim = []
        for m, ix in groups.items():                                                    # vertices sorted by first use inside each material
            u, inv = np.unique(ix, return_inverse=True); ix = order(inv.reshape(-1, 3), len(u)); seen, at = np.unique(ix.ravel(), return_index=True); rank = np.empty(len(u), np.int64); rank[seen[np.argsort(at)]] = np.arange(len(u)); ix = rank[ix]; u = u[seen[np.argsort(at)]]; N = len(u)
            q = np.zeros((N, 4), np.int16); q[:, :3] = np.round((p[u] - mid) / half * 32767); d = n[u] / (np.linalg.norm(n[u], axis=1, keepdims=True) + 1e-9); k = np.zeros((N, 4), np.int16); k[:, :3] = np.round(d * 32767); a = np.zeros((N, 4), np.uint8); a[:, 0] = np.round(ao[u] * 255)
            at = {'POSITION': acc(bufferView=view(q.tobytes(), 34962, 8), componentType=5122, normalized=True, count=N, type='VEC3', min=q[:, :3].min(0).tolist(), max=q[:, :3].max(0).tolist()), 'NORMAL': acc(bufferView=view(k.tobytes(), 34962, 8), componentType=5122, normalized=True, count=N, type='VEC3'),
                  '_AO': acc(bufferView=view(a.tobytes(), 34962, 4), componentType=5121, normalized=True, count=N, type='SCALAR'), 'TEXCOORD_0': acc(bufferView=view(uv[u].astype(np.float32).tobytes(), 34962, 8), componentType=5126, count=N, type='VEC2')}
            t = np.uint16 if N < 65536 else np.uint32; i = acc(bufferView=view(ix.astype(t).tobytes(), 34963), componentType=5123 if N < 65536 else 5125, count=ix.size, type='SCALAR')
            if m not in [x['name'] for x in J['materials']]: J['materials'].append({'name': m})
            prim.append({'attributes': at, 'indices': i, 'material': [x['name'] for x in J['materials']].index(m)})
        J['meshes'].append({'name': name, 'primitives': prim}); J['nodes'].append({'name': name, 'mesh': len(J['meshes']) - 1, 'translation': mid.tolist(), 'scale': [half] * 3}); J['scenes'][0]['nodes'].append(len(J['nodes']) - 1)
    while len(B) % 4: B.append(0)
    J['buffers'] = [{'byteLength': len(B)}]; j = json.dumps(J, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    with open(path, 'wb') as f: f.write(struct.pack('<4sIII4s', b'glTF', 2, 20 + len(j) + 8 + len(B), len(j), b'JSON') + j + struct.pack('<I4s', len(B), b'BIN\0') + B)
    print(f'WROTE {path} {os.path.getsize(path) / 1e6:.2f} MB')

src = {c: parts(c) for c in ('body', 'wheel', 'caliper')}; whole = solid(src['body']); light = solid(parts('light')) if 'light' in bpy.data.collections else thin(solid([o for o in src['body'] if not o.name.lower().startswith('interior')]), LIMIT['body_lo'])
wheel = solid(src['wheel']); wlo = thin(solid(src['wheel']), LIMIT['wheel_lo']); cal = solid(src['caliper'])
M = {'body_hi': join(whole, 'body_hi'), 'body_lo': join(light, 'body_lo'), 'wheel_hi': join(wheel, 'wheel_hi'), 'wheel_lo': join(wlo, 'wheel_lo'), 'caliper': join(cal, 'caliper')}
plane = lambda name, p: (lambda q: (sc.collection.objects.link(q), q)[1])(bpy.data.objects.new(name, raw(name, np.array(p, np.float32), np.array([[0, 1, 2], [0, 2, 3]]))))
ground = plane('ground', [(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)])
for k, o in M.items():
    if k[:4] == 'body': wall = ground
    else: x = min(v.co.x for v in o.data.vertices) - .002; wall = plane('wall', [(x, -9, -9), (x, 9, -9), (x, 9, 9), (x, -9, 9)])
    orient(o, wall, k == 'body_hi', .02 if k == 'body_hi' else .12)
for k, o in M.items():
    n = tris(o); print(f'{k}: {n} triangles, {len(o.data.vertices)} vertices, size', [round(v, 3) for v in o.dimensions])
    if n > LIMIT[k]: warn.append(f'{k} has {n} triangles, the limit is {LIMIT[k]}')
lo, hi = np.array(M['body_hi'].bound_box).min(0), np.array(M['body_hi'].bound_box).max(0)
if abs(hi[1] - lo[1] - S['length']) > .06: warn.append(f'body is {hi[1] - lo[1]:.3f} m long, spec.json says {S["length"]}')
if abs(hi[0] + lo[0]) > .03: warn.append(f'body is not centred: x from {lo[0]:.3f} to {hi[0]:.3f}')
if lo[2] < .02: warn.append(f'body reaches down to z={lo[2]:.3f}, below the usual ground clearance')
w = np.array(M['wheel_hi'].bound_box); r = max(w[:, 1].max(), w[:, 2].max())
if abs(r - S['front']['r']) > .006: warn.append(f'the wheel has a radius of {r:.3f}, spec.json says {S["front"]["r"]}')

turned = []
for P, end, s in places(S): c = bpy.data.objects.new('w', M['wheel_lo'].data); sc.collection.objects.link(c); c.matrix_world = P; turned.append(c)
bpy.context.view_layer.update(); out = {}
def copy(o, full, shade):                                                                # the light version takes its shade from the nearest vertices of the full one that face the same way
    t = KDTree(len(full.data.vertices)); no = [v.normal for v in full.data.vertices]
    for i, v in enumerate(full.data.vertices): t.insert(v.co, i)
    t.balance(); r = np.empty(len(o.data.vertices))
    for i, v in enumerate(o.data.vertices):
        near = t.find_n(v.co, 12); same = [k for _, k, _ in near if no[k].dot(v.normal) > .5] or [near[0][1]]; r[i] = shade[same[:5]].mean()
    return r
for a, b in (('body_hi', 'body_lo'), ('wheel_hi', 'wheel_lo'), ('caliper', None)):
    v = bake(M[a], [ground, *turned] if b == 'body_lo' else []); out[a] = arrays(M[a], v)
    if b: out[b] = arrays(M[b], copy(M[b], M[a], v))
write(f'game/{ID}.glb', {k: out[k] for k in ('body_hi', 'wheel_hi', 'caliper')}); write(f'game/{ID}_lo.glb', {k: out[k] for k in ('body_lo', 'wheel_lo')})
G = {k: S[k] for k in ('name', 'length', 'width', 'height', 'wheelbase', 'front', 'rear')}; json.dump({'id': ID, **G, 'lamps': [[x0, x1, h, -y, t] for x0, x1, h, y, t in S['lamps']], 'exhaust': [[x, z, -y] for x, y, z in S['exhaust']]}, open(f'game/{ID}.json', 'w'))
for k in ('body_hi', 'body_lo'): a = out[k][3]; print(f'{k}: shade from {a.min():.2f} to {a.max():.2f}, mean {a.mean():.2f}; materials {sorted(out[k][4])}')
print('PROBLEMS\n' + '\n'.join(warn) if warn else 'FINISHED without problems')
