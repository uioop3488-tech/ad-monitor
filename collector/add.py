# 추가 수집분 더하기: 지금 사이트 데이터(base)에 별도로 모은 광고(extra)만 더합니다. 통계·인사이트는 base 유지.
# 사용: python3 add.py <base_site_dir> <extra_site_dir>   (base_site_dir 의 data/ads.json, img/*.json 을 덮어씀)
import json, os, sys, glob
base_dir, extra_dir = sys.argv[1], sys.argv[2]
B = json.load(open(os.path.join(base_dir, 'data', 'ads.json')))
E = json.load(open(os.path.join(extra_dir, 'data', 'ads.json')))
today = E['summary']['today']
have = {a['id'] for a in B['ads']}
bkeys = {b['key']: b for b in B['brands']}
added = []
for a in E['ads']:
    if a['id'] in have:
        continue
    a['last_seen'] = a['first_seen'] = today
    B['ads'].append(a); added.append(a)
    if a['brand'] not in bkeys:
        nb = next(b for b in E['brands'] if b['key'] == a['brand'])
        nb = dict(nb, n=0); B['brands'].append(nb); bkeys[a['brand']] = nb
    bkeys[a['brand']]['n'] = bkeys[a['brand']].get('n', 0) + 1
cnt = {}
for a in B['ads']:
    cnt[a['brand']] = cnt.get(a['brand'], 0) + 1
for b in B['brands']:
    b['n_all'] = cnt.get(b['key'], 0)
B['summary']['n_total'] = len(B['ads'])
def load_imgs(d):
    m = {}
    for f in glob.glob(os.path.join(d, 'img', '*.json')):
        j = json.load(open(f))
        if f.endswith('_kw.json'):
            for k, v in j.items(): m.setdefault(k, {}).update(v)
        else:
            m.setdefault(os.path.basename(f)[:-5], {}).update(j)
    return m
bi, ei = load_imgs(base_dir), load_imgs(extra_dir)
for a in added:
    u = ei.get(a['brand'], {}).get(a['id'])
    if u: bi.setdefault(a['brand'], {})[a['id']] = u
kw = {}
for k, m in bi.items():
    if k.startswith('p') and k[1:].isdigit(): kw[k] = m
    else: json.dump(m, open(os.path.join(base_dir, 'img', k + '.json'), 'w'))
json.dump(kw, open(os.path.join(base_dir, 'img', '_kw.json'), 'w'))
json.dump(B, open(os.path.join(base_dir, 'data', 'ads.json'), 'w'), ensure_ascii=False)
from collections import Counter
print(f'새 광고 {len(added)}개 추가 (태그: {dict(Counter(t for a in added for t in a["oy"]))}) → 전체 {len(B["ads"])}개')
