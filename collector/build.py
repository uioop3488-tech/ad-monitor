# python3 build.py <brands.json> <rundir> <sitedir>
import json, sys, os, re, io, base64, datetime, collections
brands_f, run, site = sys.argv[1:4]
brands = json.load(open(brands_f, encoding='utf-8'))
raw = json.load(open(os.path.join(run, 'raw', 'ads.json'), encoding='utf-8'))
try:
    from PIL import Image
except Exception:
    Image = None
KST = datetime.timezone(datetime.timedelta(hours=9))
today = datetime.datetime.now(KST).date()

APPEALS = [
 ('할인·프로모션', r'할인|%\s*OFF|\d+\s*%|세일|특가|증정|1\+1|쿠폰|혜택|무료\s*배송|최저가|기획\s*세트|딜|이벤트가'),
 ('장벽·보습', r'장벽|보습|수분|세라마이드|건조|속당김|유수분|촉촉'),
 ('진정·민감', r'진정|민감|저자극|붉|홍조|시카|자극\s*없|순한|약산성'),
 ('트러블·모공', r'트러블|여드름|피지|모공|블랙헤드|각질|좁쌀'),
 ('미백·톤', r'미백|잡티|기미|톤업|광채|브라이트닝|비타민\s*C|맑은\s*피부|피부\s*톤|투명'),
 ('탄력·안티에이징', r'주름|탄력|리프팅|노화|레티놀|콜라겐|펩타이드|안티\s*에이징|처짐|볼륨'),
 ('성분·기술', r'성분|특허|기술|함유|PDRN|엑소좀|히알루론|나이아신|판테놀|어성초|병풀|ppm|원료|포뮬러'),
 ('임상·전문가', r'임상|피부과|더마|전문의|인체\s*적용|효능\s*입증|연구|테스트\s*완료|입증|의사|약국'),
 ('랭킹·리뷰', r'1위|판매|리뷰|후기|누적|만족|어워즈|베스트|재구매|랭킹|인기|품절|\d+만\s*개'),
 ('시즌·이벤트', r'올영세일|올리브영\s*세일|블프|블랙\s*프라이데이|연말|겨울|크리스마스|홀리데이|시즌|환절기|선물'),
 ('신제품', r'NEW|신제품|출시|런칭|새롭게|첫\s*선|리뉴얼'),
 ('사용법·루틴', r'루틴|사용법|바르|단계|레이어링|팩|마스크|세안|사용\s*전후|비포|애프터'),
 ('가족·영유아', r'아기|유아|베이비|온\s*가족|어린이|키즈|임산부'),
]
APPEALS_C = [(n, re.compile(p, re.I)) for n, p in APPEALS]
OY = [('오특', re.compile(r'오특|오늘의\s*특가|오늘만\s*특가|올영\s*오특|오늘의\s*딜', re.I)),
      ('올영라이브', re.compile(r'올영\s*라이브|올리브영\s*라이브|올영\s*라방|올영\s*LIVE|올리브영\s*LIVE|올라이브', re.I)),
      ('올영세일', re.compile(r'올영\s*세일|올리브영\s*세일|올영\s*SALE|올리브영\s*SALE|#올영세일', re.I)),
      ('올영 기타', re.compile(r'올리브영|올영|oliveyoung', re.I))]
def oy_tags(txt, a):
    t = [n for n, r in OY[:3] if r.search(txt)]
    if not t and (OY[3][1].search(txt) or 'oliveyoung' in (a['link'] + a['caption']).lower()): t = ['올영 기타']
    return t
FMT = {'IMAGE': '이미지', 'VIDEO': '영상', 'DCO': '다이내믹(DCO)', 'CAROUSEL': '캐러셀', 'MULTI_IMAGES': '멀티 이미지', 'DPA': '카탈로그(DPA)'}

def creative(a, br):
    f = FMT.get(a['format'], a['format'] or '기타')
    if a['format'] in ('DCO', 'DPA') and a['has_video']: f = f
    tags = [f]
    slug = br.get('_slug')
    if a['branded'] or a['byline'] or (a['profile_uri'] and slug and slug.lower() not in a['profile_uri'].lower()):
        tags.append('파트너십/크리에이터')
    if a['variants'] and a['variants'] > 1: tags.append('다중 버전 테스트')
    if a['cards'] > 1: tags.append('다중 카드')
    return tags

def dest(a):
    s = (a['link'] + ' ' + a['caption']).lower()
    for k, v in [('oliveyoung', '올리브영'), ('smartstore', '네이버 스마트스토어'), ('brand.naver', '네이버 브랜드스토어'), ('coupang', '쿠팡'), ('musinsa', '무신사'), ('kakao', '카카오'), ('29cm', '29CM'), ('amorepacific', '아모레몰'), ('instagram', '인스타그램')]:
        if k in s: return v
    return '자사몰/기타' if s.strip() else '없음'

bmap = {b['key']: b for b in brands}
# brands found only through the 올영세일/오특 keyword search
for a in raw['ads']:
    if a['brand'] not in bmap:
        nm = a.get('brand_name') or a['page_name']
        if re.search(r'올리브영|olive\s*young', nm, re.I): g = '올리브영 공식'
        elif (set(a.get('categories') or []) & {'Community', 'Community Center', 'Magazine', 'Media/news company', 'App page', 'Blogger'}) \
             or re.search(r'리뷰|꿀팁|꿀템|폴더|리스트|오늘의\s*팁|진심인\s*편|알려주는|요애모|챌린저스|fromyou|점보네스트', nm, re.I):
            g = '큐레이션·매체 계정'
        else: g = '키워드 발견 브랜드'
        b = {'key': a['brand'], 'name': nm, 'group': g, 'page_id': a['brand'][1:]}
        brands.append(b); bmap[b['key']] = b
# official profile slug per brand = most common profile_uri among its ads
for b in brands:
    c = collections.Counter(a['profile_uri'] for a in raw['ads'] if a['brand'] == b['key'] and a['profile_uri'])
    if c:
        m = re.search(r'facebook\.com/([^/?]+)', c.most_common(1)[0][0]); b['_slug'] = m.group(1) if m else None

ads, thumbs = [], collections.defaultdict(dict)
for a in raw['ads']:
    br = bmap[a['brand']]
    txt = ' '.join([a['body'], a['title'], a['link_desc']])
    start = datetime.datetime.fromtimestamp(a['start'], KST).date()
    rec = dict(id=a['id'], brand=a['brand'], start=start.isoformat(), days=(today - start).days + 1,
               format=FMT.get(a['format'], a['format'] or '기타'), creative=creative(a, br),
               appeals=[n for n, r in APPEALS_C if r.search(txt)], variants=a['variants'] or 1,
               platforms=a['platforms'], body=a['body'][:600], title=a['title'][:120], link_desc=a['link_desc'][:120],
               cta=a['cta'], dest=dest(a), oy=oy_tags(txt, a), has_video=a['has_video'],
               url='https://www.facebook.com/ads/library/?id=' + a['id'], img=False, via_kw=a.get('via_kw'))
    p = os.path.join(run, a['img']) if a['img'] else None
    if p and os.path.exists(p):
        try:
            if Image:
                im = Image.open(p).convert('RGB'); im.thumbnail((420, 420))
                bio = io.BytesIO(); im.save(bio, 'JPEG', quality=68, optimize=True); data = bio.getvalue()
            else:
                data = open(p, 'rb').read()
            thumbs[a['brand']][a['id']] = 'data:image/jpeg;base64,' + base64.b64encode(data).decode()
            rec['img'] = True
        except Exception:
            pass
    ads.append(rec)

# aggregates
comp = [x for x in ads if bmap[x['brand']]['group'] != '자사']
def share(items, key):
    c = collections.Counter(t for x in items for t in (x[key] if isinstance(x[key], list) else [x[key]]))
    return [{'k': k, 'n': n, 'pct': round(100 * n / max(1, len(items)))} for k, n in c.most_common()]
brand_spread = {}
for n, _ in APPEALS:
    bs = {x['brand'] for x in comp if n in x['appeals']}
    brand_spread[n] = len(bs)
nb = len({x['brand'] for x in comp})
long_ads = [x for x in comp if x['days'] >= 30]
summary = {
  'collected_at': raw['collected_at'], 'today': today.isoformat(), 'long_cutoff_days': 30,
  'n_ads': len(ads), 'n_comp_ads': len(comp), 'n_comp_brands': nb,
  'appeal_share': share(comp, 'appeals'), 'appeal_brand_spread': [{'k': k, 'brands': v, 'of': nb} for k, v in sorted(brand_spread.items(), key=lambda kv: -kv[1])],
  'creative_share': share(comp, 'creative'), 'format_share': share(comp, 'format'), 'dest_share': share(comp, 'dest'),
  'long_appeal_share': share(long_ads, 'appeals'), 'long_creative_share': share(long_ads, 'creative'), 'n_long': len(long_ads),
  'log': raw['log'], 'n_oy': sum(1 for x in ads if set(x['oy']) & {'오특', '올영세일', '올영라이브'}),
  'oy_brands': len({x['brand'] for x in comp if set(x['oy']) & {'오특', '올영세일', '올영라이브'}}),
  'oy_appeal_share': share([x for x in comp if set(x['oy']) & {'오특', '올영세일', '올영라이브'}], 'appeals'),
}
os.makedirs(os.path.join(site, 'data'), exist_ok=True); os.makedirs(os.path.join(site, 'img'), exist_ok=True)
bl = []
for b in brands:
    mine = [x for x in ads if x['brand'] == b['key']]
    bl.append({k: b.get(k) for k in ('key', 'name', 'group', 'recommended', 'page_id')} | {
        'n': len(mine), 'n_long': sum(x['days'] >= 30 for x in mine), 'max_days': max([x['days'] for x in mine] or [0]), 'n_oy': sum(1 for x in mine if set(x['oy']) & {'오특', '올영세일', '올영라이브'}),
        'top_appeals': share(mine, 'appeals')[:3]})
json.dump({'summary': summary, 'brands': bl, 'ads': sorted(ads, key=lambda x: -x['days'])},
          open(os.path.join(site, 'data', 'ads.json'), 'w', encoding='utf-8'), ensure_ascii=False)
# registered brands: one image file each; accounts found by keyword search: one shared file (img/_kw.json)
kw = {}
for k, m in thumbs.items():
    if k in {x['key'] for x in json.load(open(brands_f, encoding='utf-8'))}:
        json.dump(m, open(os.path.join(site, 'img', k + '.json'), 'w'))
    else:
        kw[k] = m
json.dump(kw, open(os.path.join(site, 'img', '_kw.json'), 'w'))
print(json.dumps({'ads': len(ads), 'with_img': sum(x['img'] for x in ads), 'long': len(long_ads)}, ensure_ascii=False))
