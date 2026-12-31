# -*- coding: utf-8 -*-
# 新增地图·一键体检（输入地图 ID，如 Dra）—— 前后端地图表 / 底图三件套 / R2 源图 / mapwiki 数据 一表出
# 用法: python 流程\工具\map_preflight.py Dra
# 结果文件: 流程\工具\_last_map_preflight.txt
import io, os, re, sys, json, time
from urllib.request import Request, urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, '_last_map_preflight.txt')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

L = []
MISS = []


def w(s):
    L.append(s)
    print(s)


def dump():
    try:
        io.open(OUT, 'w', encoding='utf-8', newline='').write('\n'.join(L) + '\n')
    except Exception:
        pass


def read(p):
    try:
        return io.open(p, 'r', encoding='utf-8', errors='ignore').read()
    except Exception:
        return ''


def seg_of(text, start_marker, end_marker='}'):
    i = text.find(start_marker)
    if i < 0:
        return ''
    j = text.find(end_marker, i)
    return text[i:j + len(end_marker)] if j >= 0 else text[i:i + 4000]


def http_probe(url, timeout=10):
    try:
        req = Request(url, headers={'User-Agent': UA})
        with urlopen(req, timeout=timeout) as r:
            r.read(64)
            return 'HTTP %s %s' % (r.status, r.headers.get('content-type', ''))
    except Exception as e:
        return 'FAIL %r' % (e,)


def img_size(p):
    try:
        from PIL import Image
        with Image.open(p) as im:
            return im.size
    except Exception:
        return None


def front_tables(mid):
    """从 app_data.js / app_ui.js / app_core.js 取该地图的前端配置"""
    out = {'slug': '', 'name': '', 'mapinfo': '', 'img': ''}
    ad = read(os.path.join(ROOT, 'app_data.js'))
    seg = seg_of(ad, 'var LB_MW_SLUGS = {')
    m = re.search(r"['\"]?%s['\"]?\s*:\s*'([^']+)'" % re.escape(mid), seg)
    if m:
        out['slug'] = m.group(1)
    au = read(os.path.join(ROOT, 'app_ui.js'))
    seg = seg_of(au, 'var LB_MW_NAMES = {')
    m = re.search(r"['\"]?%s['\"]?\s*:\s*'([^']+)'" % re.escape(mid), seg)
    if m:
        out['name'] = m.group(1)
    ac = read(os.path.join(ROOT, 'app_core.js'))
    seg = seg_of(ac, 'var LB_MAP_INFO = {', '};')
    m = re.search(r"^\s*%s\s*:\s*\{([^}]*)\}" % re.escape(mid), seg, re.M)
    if m:
        out['mapinfo'] = m.group(1).strip()
        m2 = re.search(r"img\s*:\s*'([^']+)'", out['mapinfo'])
        if m2:
            out['img'] = m2.group(1)
    return out


def backend_tables(mid):
    """从 独立后端/dino_backend.py 取 _MW_SLUGS / _MW_NAMES / _MW_ARK_PAGES"""
    out = {'slug': '', 'name': '', 'ark': ''}
    t = read(os.path.join(ROOT, '独立后端', 'dino_backend.py'))
    seg = seg_of(t, '_MW_SLUGS = {')
    m = re.search(r"'%s'\s*:\s*'([^']+)'" % re.escape(mid), seg)
    if m:
        out['slug'] = m.group(1)
    seg = seg_of(t, '_MW_NAMES = {')
    m = re.search(r"'%s'\s*:\s*u?'([^']+)'" % re.escape(mid), seg)
    if m:
        out['name'] = m.group(1)
    seg = seg_of(t, '_MW_ARK_PAGES = {')
    m = re.search(r"'%s'\s*:\s*'([^']+)'" % re.escape(mid), seg)
    if m:
        out['ark'] = m.group(1)
    return out


def mapwiki_index():
    try:
        req = Request('https://data.whiterober.ccwu.cc/api/mapwiki/index?t=%d' % int(time.time() * 1000),
                      headers={'User-Agent': UA})
        with urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode('utf-8', 'replace'))
    except Exception as e:
        return {'_err': repr(e)}


def main():
    args = [a for a in sys.argv[1:] if a.strip()]
    mid = args[0].strip() if args else ''
    if not mid:
        ad = read(os.path.join(ROOT, 'app_data.js'))
        seg = seg_of(ad, 'var LB_MW_SLUGS = {')
        ids = re.findall(r"(\w+)\s*:\s*'([^']+)'", seg)
        w('[用法] python map_preflight.py <地图ID，如 Dra>')
        w('已接入地图(%d): %s' % (len(ids), ', '.join('%s=%s' % (a, b) for a, b in ids)))
        dump()
        return

    low = mid.lower()
    cap = mid[:1].upper() + mid[1:]
    w('[输入] 地图ID=%s（小写=%s）' % (mid, low))
    w('[时间] ' + time.strftime('%Y-%m-%d %H:%M:%S'))

    # ① 前端三表
    w('--- ① 前端三表（app_data.js LB_MW_SLUGS / app_ui.js LB_MW_NAMES / app_core.js LB_MAP_INFO）---')
    ft = front_tables(mid)
    if ft['slug']:
        w('  LB_MW_SLUGS[%s] : OK  %s' % (mid, ft['slug']))
    else:
        w('  LB_MW_SLUGS[%s] : 缺（地图 Wiki 入口不显示）' % mid)
        MISS.append('front.LB_MW_SLUGS')
    if ft['name']:
        w('  LB_MW_NAMES[%s] : OK  %s' % (mid, ft['name']))
    else:
        w('  LB_MW_NAMES[%s] : 缺（标题会显示 ID）' % mid)
        MISS.append('front.LB_MW_NAMES')
    if ft['mapinfo']:
        w('  LB_MAP_INFO[%s] : OK  img=%s%s' % (mid, ft['img'] or '(无 img)', '' if any(k in ft['mapinfo'] for k in ('mult', 'shift')) else '（打点参数未配置 ⇒ lbWorldToPx 返回 bad，自动跳过打点）'))
        if not ft['img']:
            MISS.append('front.LB_MAP_INFO.img')
    else:
        w('  LB_MAP_INFO[%s] : 缺（基地 TAB 无底图）' % mid)
        MISS.append('front.LB_MAP_INFO')

    # ② 后端三表
    w('--- ② 后端三表（独立后端/dino_backend.py _MW_SLUGS / _MW_NAMES / _MW_ARK_PAGES）---')
    bt = backend_tables(mid)
    if bt['slug']:
        w('  _MW_SLUGS[%s] : OK  %s' % (mid, bt['slug']))
    else:
        w('  _MW_SLUGS[%s] : 缺（/api/mapwiki/%s 返回 unknown map id）' % (mid, mid))
        MISS.append('back._MW_SLUGS')
    if bt['name']:
        w('  _MW_NAMES[%s] : OK  %s' % (mid, bt['name']))
    else:
        w('  _MW_NAMES[%s] : 缺（index 名会显示 ID）' % mid)
        MISS.append('back._MW_NAMES')
    if bt['ark']:
        w('  _MW_ARK_PAGES[%s] : OK  %s' % (mid, bt['ark']))
    else:
        w('  _MW_ARK_PAGES[%s] : 缺（AI 素材少 ark.wiki.gg 英文源）' % mid)
        MISS.append('back._MW_ARK_PAGES')
    if ft['slug'] and bt['slug'] and ft['slug'] != bt['slug']:
        w('  !! 前后端 slug 不一致: front=%s back=%s' % (ft['slug'], bt['slug']))
        MISS.append('slug.mismatch')

    # ③ 底图三件套
    w('--- ③ 底图素材（tmp/_map_assets/ → 打包 maps/）---')
    want = [(low + '.webp', (2048, 2048)), (low + '_s.webp', (1024, 1024)), (low + '_promo.webp', (1280, 720))]
    for fn, wh in want:
        p = os.path.join(ROOT, 'tmp', '_map_assets', fn)
        if not os.path.isfile(p):
            w('  %-14s : 缺' % fn)
            MISS.append('asset.' + fn)
            continue
        sz = img_size(p)
        flag = 'OK' if sz == wh else '尺寸异常（期望 %dx%d）' % wh
        w('  %-14s : %s %s (%dB)' % (fn, flag, ('%dx%d' % sz) if sz else '?', os.path.getsize(p)))
        if sz != wh:
            MISS.append('asset.size.' + fn)

    # ④ R2 源图（HTTP 校验）
    w('--- ④ R2 源图（img.whiterober.ccwu.cc/ASA/misc/）---')
    for rn in (low + '.jpg', low + '_s.jpg', cap + '_compressed.jpg'):
        st = http_probe('https://img.whiterober.ccwu.cc/ASA/misc/' + rn)
        ok = st.startswith('HTTP 200')
        w('  %-22s -> %s' % (rn, st))
        if not ok:
            MISS.append('r2.' + rn)

    # ⑤ Eagle 图库收录（hub 索引）
    w('--- ⑤ Eagle 图库收录（协作中心 hub 索引）---')
    try:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import eagle_backfill as _EB
        _es = _EB.eagle_urls(_EB.hub_items())
        for rn in (low + '.jpg', low + '_s.jpg', cap + '_compressed.jpg'):
            u = 'https://img.whiterober.ccwu.cc/ASA/misc/' + rn
            ok_e = u.lower() in _es
            w('  %-22s -> Eagle: %s' % (rn, '有' if ok_e else '缺'))
            if not ok_e:
                MISS.append('eagle.' + rn)
        if MISS and any(m.startswith('eagle.') for m in MISS):
            w('  -> 回填: python 流程\\工具\\eagle_backfill.py --apply --url https://img.whiterober.ccwu.cc/ASA/misc/%s.jpg' % low)
    except Exception as _ex:
        w('  Eagle 索引查询失败: %r' % (_ex,))
        MISS.append('eagle.query')

    # ⑥ 后端 mapwiki 数据
    w('--- ⑥ 后端 mapwiki 数据（/api/mapwiki/index）---')
    idx = mapwiki_index()
    if '_err' in idx:
        w('  请求失败: %s' % idx['_err'])
        MISS.append('mapwiki.index')
    else:
        mp = (idx.get('maps') or {}).get(mid)
        if not mp:
            w('  index 无 %s（count=%s）' % (mid, idx.get('count')))
            MISS.append('mapwiki.index.missing')
        else:
            w('  %s: name=%s ready=%s avail=%s' % (mid, mp.get('name'), mp.get('ready'), ','.join(mp.get('avail') or []) or '-'))
            if not mp.get('ready'):
                w('  !! 未就绪 —— 需部署重启后端后调 GET /api/mapwiki/%s 触发抓取（wikily 需带 Referer，见 _wiki_fetch_page）' % mid)
                MISS.append('mapwiki.not_ready')

    # ⑦ 版本一致
    w('--- ⑦ 版本（dino-import.html LB_VERSION vs pwa/sw.js VER）---')
    h = read(os.path.join(ROOT, 'dino-import.html'))
    s = read(os.path.join(ROOT, 'pwa', 'sw.js'))
    v1 = (re.search(r"var LB_VERSION = '([^']+)'", h) or [None, '?'])[1]
    v2 = (re.search(r"var VER = '([^']+)'", s) or [None, '?'])[1]
    w('  LB_VERSION=%s | sw.js VER=%s | 一致: %s' % (v1, v2, v1 == v2))
    if v1 != v2:
        MISS.append('version.mismatch')

    # ⑧ 结论
    w('--- ⑧ 结论 ---')
    if not MISS:
        w('  体检通过（无缺项）')
    else:
        w('  缺项 %d 个: %s' % (len(MISS), ', '.join(MISS)))
    w('  [说明] 坐标打点参数（shift/mult）未配置不算缺项：lbWorldToPx 返回 bad → 打点自动跳过，不会错画。')
    w('  [依据] 流程见 流程\\添加新地图流程.md；skill 见 ~\\.copilot\\skills\\newmap\\SKILL.md')
    w('--- 完成 ---')
    dump()


if __name__ == '__main__':
    main()
