# resolve Poly Haven file URLs -> "url<TAB>path" list for parallel curl
import json,sys,urllib.request,concurrent.futures as cf
UA={'User-Agent':'Mozilla/5.0 asset-fetch'}
def files(a): return json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/files/{a}',headers=UA)))
tex=['aerial_grass_rock','marble_cliff_05','marble_cliff_04','coast_sand_rocks_02','asphalt_02','asphalt_track','clean_asphalt','asphalt_04','asphalt_01','worn_asphalt','gravel_road','aerial_rocks_02','rocky_terrain_02','concrete_wall_008']
mod=['jacaranda_tree','island_tree_01','island_tree_02','searsia_lucida','searsia_burchellii','wild_rooibos_bush','grass_medium_01','rock_face_01','rock_face_02','boulder_01','namaqualand_cliff_02','coast_rocks_05']
out=[]
def t(a):
    try: f=files(a)
    except Exception as e: return [f'#fail {a} {e}']
    r=[]
    for k,n in (('Diffuse','diff'),('nor_gl','nor'),('arm','arm'),('Rough','rough')):
        if k in f: r.append(f[k]['1k' if n!='diff' else '2k']['jpg']['url']+f'\ttex/{a}_{n}.jpg')
    return r
def m(a):
    try: g=files(a)['gltf']['1k']['gltf']
    except Exception as e: return [f'#fail {a} {e}']
    r=[g['url']+f'\tmod/{a}/{a}.gltf']
    return r+[v['url']+f'\tmod/{a}/{k}' for k,v in g['include'].items()]
with cf.ThreadPoolExecutor(8) as ex:
    for r in list(ex.map(t,tex))+list(ex.map(m,mod)): out+=r
print('\n'.join(out))
