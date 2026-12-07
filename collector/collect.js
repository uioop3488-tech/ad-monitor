// Meta Ad Library collector: node collect.js <brands.json> <outdir> [brandKey...]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const [brandsFile, outDir, ...only] = process.argv.slice(2);
const brands = JSON.parse(fs.readFileSync(brandsFile, 'utf8')).filter(b => !only.length || only.includes(b.key));
fs.mkdirSync(path.join(outDir, 'raw'), { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms));
function walk(o, f) { if (o && typeof o === 'object') { if (o.ad_archive_id && o.snapshot) { f.push(o); return; } for (const v of Object.values(o)) walk(v, f); } }
const ymd = d => d.toISOString().slice(0, 10);
const longCut = ymd(new Date(Date.now() - 30 * 864e5));
function url(br, long) {
  let u = `https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=KR&q=${encodeURIComponent(br.q || br.name)}&search_type=keyword_unordered&media_type=all`;
  if (long) u += `&start_date%5Bmin%5D=2015-01-01&start_date%5Bmax%5D=${longCut}`;
  return u;
}
function thumb(s) {
  const c = s.cards || [], i = s.images || [], v = s.videos || [];
  return (i[0] && (i[0].resized_image_url || i[0].original_image_url)) ||
    (v[0] && v[0].video_preview_image_url) ||
    (c[0] && (c[0].resized_image_url || c[0].original_image_url || c[0].video_preview_image_url)) ||
    ((s.extra_images || [])[0] || {}).resized_image_url || null;
}
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ locale: 'ko-KR', viewport: { width: 1400, height: 1000 }, userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36' });
  const p = await ctx.newPage();
  await p.route(/\.(mp4|webm)|video-|scontent|cdninstagram/, r => r.abort());
  let rl = false;
  p.on('response', async r => { if (r.url().includes('/api/graphql')) { try { if ((await r.text()).includes('1675004')) rl = true; } catch (e) {} } });
  // resume: keep brands already collected today (lets a run continue bit by bit)
  const outFile = path.join(outDir, 'raw', 'ads.json');
  let prev = null; try { prev = JSON.parse(fs.readFileSync(outFile, 'utf8')); } catch (e) {}
  const sameDay = prev && prev.collected_at && (Date.now() - Date.parse(prev.collected_at)) < 12 * 3600e3; // 12시간 안이면 이어받기 (UTC 자정을 넘겨도 유지)
  const out = sameDay ? prev.ads : [], log = sameDay ? prev.log : [];
  const done = new Set(sameDay ? prev.done || [] : []);
  const { execFileSync } = require('child_process');
  const save = () => fs.writeFileSync(outFile, JSON.stringify({ collected_at: sameDay ? prev.collected_at : new Date().toISOString(), updated_at: new Date().toISOString(), long_cutoff: longCut, log, done: [...done], ads: out }));
  async function load(u, mustHave) {
    for (let attempt = 0; attempt < (mustHave ? 3 : 1); attempt++) {
      try {
        rl = false;
        await p.goto(u, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await p.waitForTimeout(9000);
        const html = await p.content(); const f = [];
        for (const m of html.matchAll(/<script[^>]*type="application\/json"[^>]*>([\s\S]*?)<\/script>/g))
          if (m[1].includes('ad_archive_id')) { try { walk(JSON.parse(m[1]), f); } catch (e) {} }
        if (f.length || (!rl && !mustHave)) return f;
      } catch (e) { log.push('err ' + e.message.slice(0, 80)); }
      if (mustHave && attempt < 2) { log.push('retry ' + u.slice(-40)); await sleep(90000 * (attempt + 1)); }
    }
    return null;
  }
  // keyword phase: Olive Young sale / 오특 ads from any beauty advertiser
  let kws = []; try { kws = JSON.parse(fs.readFileSync(path.join(path.dirname(brandsFile), 'keywords.json'), 'utf8')); } catch (e) {}
  const byPid = Object.fromEntries(JSON.parse(fs.readFileSync(brandsFile, 'utf8')).map(b => [b.page_id, b.key]));
  const isBeauty = a => (a.snapshot.page_categories || []).some(c => /beauty|cosmetic|skin|health|personal care|뷰티|화장품/i.test(c));
  for (const kw of (only.length ? [] : kws)) {
    if (done.has('kw:' + kw)) continue;
    const f = await load(`https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=KR&q=${encodeURIComponent(kw.split('|')[0])}&search_type=keyword_unordered&media_type=${kw.split('|')[1] || 'all'}`, true);
    let n = 0;
    for (const a of f || []) {
      if (out.some(x => x.id === a.ad_archive_id)) continue;
      const known = byPid[a.page_id];
      // any account (retailer, creator, media) is kept: their 올영세일 ads are useful references too
      const s = a.snapshot, t = thumb(s), card0 = (s.cards || [])[0] || {};
      const body = (s.body && s.body.text && !s.body.text.includes('{{')) ? s.body.text : (card0.body || (s.body && s.body.text) || '');
      const rec = { id: a.ad_archive_id, brand: known || ('p' + a.page_id), brand_name: a.page_name, via_kw: kw, page_name: a.page_name, start: a.start_date, end: a.end_date, active: a.is_active,
        format: s.display_format, variants: a.collation_count || 1, platforms: a.publisher_platform || [], body, title: s.title || card0.title || '', link_desc: s.link_description || card0.link_description || '',
        cta: s.cta_text || card0.cta_text || '', link: s.link_url || card0.link_url || '', caption: s.caption || '', cards: (s.cards || []).length, img: t ? `raw/${a.ad_archive_id}.jpg` : null, thumb_url: t,
        has_video: !!((s.videos || []).length || (s.cards || []).some(c => c.video_preview_image_url)), profile_uri: s.page_profile_uri || '', byline: s.byline || '', branded: !!s.branded_content, categories: s.page_categories || [], beauty: isBeauty(a) };
      if (t) { try { execFileSync('curl', ['-sf', '--max-time', '30', '-o', path.join(outDir, rec.img), t]); } catch (e) { rec.img = null; } }
      out.push(rec); n++;
    }
    for (let i = log.length - 1; i >= 0; i--) if (log[i].startsWith('키워드 ' + kw + ':')) log.splice(i, 1);
    log.push(`키워드 ${kw}: ${f === null ? '실패' : n + '개 추가'}`); console.log(log[log.length - 1]);
    if (f !== null) done.add('kw:' + kw);
    save();
    await sleep(80000 + Math.random() * 30000);
  }
  for (const br of (process.env.KW_ONLY ? [] : brands)) {
    if (done.has(br.key)) continue;
    for (let i = out.length - 1; i >= 0; i--) if (out[i].brand === br.key) out.splice(i, 1);
    for (let i = log.length - 1; i >= 0; i--) if (log[i].startsWith(br.key + ':')) log.splice(i, 1);
    const seen = new Map(); let fail = 0;
    for (const long of (process.env.SKIP_LONG ? [false] : [false, true])) {
      const f = await load(url(br, long), !long);
      if (f === null && !long) fail++;
      console.log(`  ${br.key} ${long ? 'long' : 'recent'}: ${f === null ? 'fail' : f.length + ' found, ' + f.filter(a => a.page_id === br.page_id).length + ' own, oldest ' + (f.length ? new Date(Math.min(...f.map(a => a.start_date)) * 1000).toISOString().slice(0, 10) : '-')}${rl ? ' (rate-limited)' : ''}`);
      for (const a of f || []) if (a.page_id === br.page_id && !seen.has(a.ad_archive_id)) seen.set(a.ad_archive_id, a);
      await sleep(80000 + Math.random() * 30000);
    }
    log.push(`${br.key}: ${seen.size} ads${fail ? ' (' + fail + ' load failed)' : ''}`);
    console.log(log[log.length - 1]);
    for (const a of seen.values()) {
      const s = a.snapshot, t = thumb(s);
      const img = t ? `raw/${a.ad_archive_id}.jpg` : null;
      const card0 = (s.cards || [])[0] || {};
      const body = (s.body && s.body.text && !s.body.text.includes('{{')) ? s.body.text : (card0.body || (s.body && s.body.text) || '');
      out.push({ id: a.ad_archive_id, brand: br.key, page_name: a.page_name, start: a.start_date, end: a.end_date, active: a.is_active,
        format: s.display_format, variants: a.collation_count || 1, platforms: a.publisher_platform || [],
        body, title: s.title || card0.title || '', link_desc: s.link_description || card0.link_description || '', cta: s.cta_text || card0.cta_text || '',
        link: s.link_url || card0.link_url || '', caption: s.caption || '', cards: (s.cards || []).length, thumb_url: t, has_video: !!((s.videos || []).length || (s.cards || []).some(c => c.video_preview_image_url)),
        profile_uri: s.page_profile_uri || '', byline: s.byline || '', branded: !!s.branded_content, img });
      const a2 = out[out.length - 1];
      if (a2.thumb_url) { try { execFileSync('curl', ['-sf', '--max-time', '30', '-o', path.join(outDir, a2.img), a2.thumb_url]); } catch (e) { a2.img = null; } }
    }
    if (!fail) done.add(br.key);
    save();
  }
  save();
  await b.close();
})();
