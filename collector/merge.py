# 이전 광고 누적: 새로 만든 사이트 데이터(new)에 이전 사이트 데이터(prev)의 광고를 합칩니다.
# 사용: python3 merge.py <prev_site_dir> <new_site_dir>   (new_site_dir 안의 data/, img/ 를 덮어씀)
# - 오늘 수집된 광고: last_seen = 오늘
# - 오늘 안 보인 이전 광고: 그대로 보관(last_seen, 게재 일수는 마지막 확인 시점 값 유지)
# - 마지막 확인 후 KEEP_DAYS(기본 180일) 지난 광고는 정리
import json, os, sys, glob, datetime

KEEP_DAYS = int(os.environ.get('KEEP_DAYS', '180'))
prev_dir, new_dir = sys.argv[1], sys.argv[2]


def load_site(d):
    p = os.path.join(d, 'data', 'ads.json')
    if not os.path.exists(p):
        return None, {}
    data = json.load(open(p))
    imgs = {}
    for f in glob.glob(os.path.join(d, 'img', '*.json')):
        m = json.load(open(f))
        if os.path.basename(f) == '_kw.json':
            for k, v in m.items():
                imgs.setdefault(k, {}).update(v)
        else:
            imgs.setdefault(os.path.basename(f)[:-5], {}).update(m)
    return data, imgs


prev, pimg = load_site(prev_dir)
new, nimg = load_site(new_dir)
today = new['summary']['today']
td = datetime.date.fromisoformat(today)

for a in new['ads']:
    a['last_seen'] = today
    a.setdefault('first_seen', today)

ads = list(new['ads'])
brands = {b['key']: b for b in new['brands']}
kept = 0
if prev:
    ptoday = prev['summary']['today']
    pfirst = {a['id']: a.get('first_seen') for a in prev['ads']}
    for a in new['ads']:
        if pfirst.get(a['id']):
            a['first_seen'] = pfirst[a['id']]
    seen = {a['id'] for a in new['ads']}
    for a in prev['ads']:
        if a['id'] in seen:
            continue
        a.setdefault('last_seen', ptoday)
        a.setdefault('first_seen', a['last_seen'])
        if (td - datetime.date.fromisoformat(a['last_seen'])).days > KEEP_DAYS:
            continue
        ads.append(a)
        kept += 1
    for b in prev['brands']:
        if b['key'] not in brands:
            brands[b['key']] = dict(b, n=0, n_long=0, max_days=0, n_oy=0, top_appeals=b.get('top_appeals', []))

# 브랜드별 누적 광고 수
cnt = {}
for a in ads:
    cnt[a['brand']] = cnt.get(a['brand'], 0) + 1
blist = [b for b in brands.values() if cnt.get(b['key'])]
for b in blist:
    b['n_all'] = cnt[b['key']]
order = {b['key']: i for i, b in enumerate(new['brands'])}
blist.sort(key=lambda b: order.get(b['key'], 10 ** 6))

new['ads'] = ads
new['brands'] = blist
new['summary']['n_archive'] = kept
new['summary']['n_total'] = len(ads)

# 이미지: 등록 브랜드는 img/<key>.json, 키워드 계정(p+숫자)은 img/_kw.json
allimg = {}
for src in (pimg, nimg):
    for k, m in src.items():
        allimg.setdefault(k, {}).update(m)
need = {}
for a in ads:
    u = allimg.get(a['brand'], {}).get(a['id'])
    if u:
        need.setdefault(a['brand'], {})[a['id']] = u
for f in glob.glob(os.path.join(new_dir, 'img', '*.json')):
    os.remove(f)
kw = {}
for k, m in need.items():
    if k.startswith('p') and k[1:].isdigit():
        kw[k] = m
    else:
        json.dump(m, open(os.path.join(new_dir, 'img', k + '.json'), 'w'))
json.dump(kw, open(os.path.join(new_dir, 'img', '_kw.json'), 'w'))
json.dump(new, open(os.path.join(new_dir, 'data', 'ads.json'), 'w'), ensure_ascii=False)
print(f'오늘 {len(new["ads"]) - kept}개 + 이전 광고 {kept}개 = 누적 {len(ads)}개 (이미지 {sum(len(m) for m in need.values())}개)')
