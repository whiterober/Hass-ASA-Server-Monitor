# -*- coding: utf-8 -*-
# 反向补进 Eagle 图库（对账 + 回填）：R2（img.whiterober.ccwu.cc）新增图 → Eagle 图库条目
# 背景：补新生物/新地图时图片是直传 CF R2，绕过了 Eagle 图库（用户的素材库/索引）→ 必须反向补录
# 用法:
#   python 流程\工具\eagle_backfill.py --check                 # 只读对账（R2 ASA/ vs Eagle 图库 hub 索引）→ 列缺口，有缺口退出码 1
#   python 流程\工具\eagle_backfill.py --apply                 # 对缺口逐条回填（Eagle 本地 API 41595 addFromPath + 回读校验 + 刷新协作索引）
#   python 流程\工具\eagle_backfill.py --check --url <URL>...   # 只查指定 R2 URL 是否已在 Eagle
#   python 流程\工具\eagle_backfill.py --apply --url <URL>... [--folder 方舟/生物] [--name 256px-XXX]
# 结果文件: 流程\工具\_last_eagle_backfill.txt
import io, os, re, sys, json, time, subprocess
from urllib.request import Request, urlopen
from urllib.parse import quote, unquote, urlencode

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, '_last_eagle_backfill.txt')
TOOLS = os.path.join(os.environ.get('USERPROFILE', ''), '.copilot', 'tools')
EAGLE_API = 'http://localhost:41595'
CDN = 'https://img.whiterober.ccwu.cc/'

# R2 前缀（小写）→ Eagle 文件夹 path（实测 2026-12-31 全量 5672 条映射）
PREFIX_FOLDER = {
    'asa/gui': '方舟/界面', 'asa/ammo': '方舟/弹药', 'asa/armor': '方舟/护甲', 'asa/attached': '方舟/附件',
    'asa/biology': '方舟/生物', 'asa/consumables': '方舟/消耗品', 'asa/drops': '方舟/战利品', 'asa/eggs': '方舟/卵',
    'asa/emote': '方舟/表情', 'asa/facility': '方舟/设施', 'asa/illustrations': '方舟/立绘', 'asa/keys': 'ASA按键',
    'asa/misc': '方舟/杂项', 'asa/resources': '方舟/资源', 'asa/saddles': '方舟/鞍具', 'asa/skins': '方舟/皮肤时装',
    'asa/status': '方舟/状态', 'asa/structures': '方舟/建筑', 'asa/tools': '方舟/工具', 'asa/units': '方舟/单元',
    'asa/weapons': '方舟/武器',
}

L = []
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def w(s):
    L.append(s)
    print(s)


def dump():
    try:
        io.open(OUT, 'w', encoding='utf-8', newline='').write('\n'.join(L) + '\n')
    except Exception:
        pass


def folder_of_url(url):
    """R2 url → Eagle 目标文件夹 path（未知前缀返回 ''）"""
    u = str(url or '')
    if u.lower().startswith(CDN.lower()):
        u = u[len(CDN):]
    p = unquote(u).split('/')
    if len(p) < 3:
        return ''
    return PREFIX_FOLDER.get((p[0] + '/' + p[1]).lower(), '')


def hub_items():
    """经协作中心 hub API 分页取 Eagle 索引全量 live 条目（collab_eagle.py 同源）"""
    sys.path.insert(0, TOOLS)
    import collab_lib as Lb
    hc = Lb.hub_client_cfg()
    if not hc:
        raise RuntimeError('hub 未配置（collab_lib.hub_client_cfg 空）')
    items = []
    off = 0
    while True:
        q = {'action': 'search', 'q': '', 'limit': 500, 'offset': off}
        r = Lb.hub_http_json('/api/ui/eagle?' + urlencode(q), timeout=60, hc=hc)
        if not r.get('ok'):
            raise RuntimeError('hub eagle search 失败: %s' % str(r)[:200])
        its = r.get('items') or []
        items.extend(its)
        off += len(its)
        if not its or off >= (r.get('total') or 0):
            break
    return items


def eagle_urls(items):
    s = set()
    for x in items:
        if x.get('is_deleted'):
            continue
        for k in ('cdn_url', 'url'):
            v = x.get(k)
            if v:
                s.add(unquote(str(v)).lower())
    return s


def r2_keys():
    os.environ.setdefault('ACCOUNTS_FILE', os.path.join(ROOT, '独立后端', 'accounts.json'))
    sys.path.insert(0, os.path.join(ROOT, '独立后端'))
    import dino_backend as db
    return db._r2_list('ASA/')


def eagle_folder_list():
    """Eagle 本地 API → {path: folderId}（需 Eagle 客户端在运行）"""
    try:
        r = json.loads(urlopen(EAGLE_API + '/api/folder/list', timeout=10).read().decode('utf-8', 'replace'))
    except Exception as e:
        raise RuntimeError('Eagle 本地 API 不可用（%r）—— 请确认 Eagle 客户端已启动（41595）' % (e,))
    out = {}

    def walk(nodes, prefix):
        for n in nodes or []:
            nm = n.get('name') or ''
            path = prefix + nm
            if n.get('id'):
                out[path] = n['id']
            walk(n.get('children') or [], path + '/')
    walk(r.get('data') or [], '')
    return out


def eagle_root():
    """当前端 Eagle 库根（eagle.yaml roots[本机] 优先，回退 F:\\Eagle.library）"""
    try:
        import yaml
        conf = yaml.safe_load(io.open(os.path.join(os.environ.get('USERPROFILE', ''), '.copilot', 'collab', 'eagle.yaml'), encoding='utf-8')) or {}
        roots = conf.get('roots') or {}
        me = ''
        try:
            sys.path.insert(0, TOOLS)
            import collab_lib as Lb
            me = Lb.self_hostname()
        except Exception:
            me = ''
        for k in ([me] if me else []) + list(roots):
            v = roots.get(k)
            if v and os.path.isdir(v):
                return v
    except Exception:
        pass
    return r'F:\Eagle.library'


def eagle_add(path, name, url, folder_id, wait_s=8.0):
    """Eagle 本地 API addFromPath → 返回 item id；随后回读 metadata 校验"""
    body = {'path': path, 'name': name, 'website': url, 'folderId': folder_id}
    req = Request(EAGLE_API + '/api/item/addFromPath', data=json.dumps(body).encode('utf-8'),
                  headers={'Content-Type': 'application/json'})
    r = json.loads(urlopen(req, timeout=30).read().decode('utf-8', 'replace'))
    if r.get('status') != 'success':
        return False, 'addFromPath 失败: %s' % str(r)[:160]
    iid = str(r.get('data') or '')
    mp = os.path.join(eagle_root(), 'images', iid + '.info', 'metadata.json')
    t0 = time.time()
    d = None
    while time.time() - t0 < wait_s:
        if os.path.isfile(mp):
            try:
                d = json.loads(io.open(mp, encoding='utf-8-sig').read())
                break
            except Exception:
                pass
        time.sleep(0.4)
    if not d:
        return True, 'id=%s (metadata 尚未落盘，稍后复查)' % iid
    ok = (d.get('name') == name and d.get('url') == url and folder_id in (d.get('folders') or [])
          and not d.get('isDeleted'))
    return ok, 'id=%s %s %sx%s folder=%s' % (iid, 'OK' if ok else 'MISMATCH', d.get('width'), d.get('height'),
                                              ','.join(d.get('folders') or []))


def do_check(urls):
    items = hub_items()
    es = eagle_urls(items)
    if urls:
        for u in urls:
            ok = unquote(u).lower() in es
            w('  %s  ->  Eagle: %s' % (u, '有' if ok else '缺'))
        return 0 if all(unquote(u).lower() in es for u in urls) else 1
    keys = r2_keys()
    w('[R2] ASA/ 对象 %d 条；[Eagle] live %d 条（hub 索引）' % (len(keys), len(items)))
    missing = [k for k in keys if (CDN + k).lower() not in es]
    w('[缺口] R2 有 / Eagle 无：%d 条' % len(missing))
    for k in missing[:80]:
        u = CDN + k
        w('   %-50s -> %s' % (k, folder_of_url(u) or '(未知前缀，需 --folder)'))
    if len(missing) > 80:
        w('   … 还有 %d 条' % (len(missing) - 80))
    if not missing:
        w('[结论] Eagle 图库与 R2 一致（无缺口）')
    else:
        w('[结论] 有缺口 → 跑 python 流程\\工具\\eagle_backfill.py --apply 回填')
    return 1 if missing else 0


def do_apply(urls, folder, name_opt):
    items = hub_items()
    es = eagle_urls(items)
    if urls:
        targets = [(u, u) for u in urls]
    else:
        keys = r2_keys()
        targets = [(CDN + k, CDN + k) for k in keys if (CDN + k).lower() not in es]
    todo = [(u, u) for u, _ in targets if unquote(u).lower() not in es]
    w('[回填] 目标 %d 条' % len(todo))
    if not todo:
        w('[结论] 无缺口，无需回填')
        return 0
    fmap = eagle_folder_list()
    os.environ.setdefault('ACCOUNTS_FILE', os.path.join(ROOT, '独立后端', 'accounts.json'))
    sys.path.insert(0, os.path.join(ROOT, '独立后端'))
    import dino_backend as db
    tmpdir = os.path.join(ROOT, 'tmp', '_tmp_eagle_backfill')
    os.makedirs(tmpdir, exist_ok=True)
    okn = 0
    for u, _ in todo:
        key = unquote(u[len(CDN):]) if u.lower().startswith(CDN.lower()) else ''
        fpath = folder or folder_of_url(u)
        fn = key.rsplit('/', 1)[-1]
        nm = name_opt or fn.rsplit('.', 1)[0]
        fid = fmap.get(fpath) or ''
        if not key or not fid:
            w('  %-34s SKIP（folder=%r 不存在 或 key 非法）' % (fn, fpath))
            continue
        try:
            data = db._r2_download(key)
        except Exception as e:
            w('  %-34s FAIL 下载: %r' % (fn, e))
            continue
        lp = os.path.join(tmpdir, fn)
        io.open(lp, 'wb').write(data)
        try:
            ok, msg = eagle_add(lp, nm, CDN + key, fid)
        except Exception as e:
            ok, msg = False, 'ERR %r' % (e,)
        w('  %-34s %s -> %s  %s' % (fn, 'OK ' if ok else 'BAD', fpath, msg))
        okn += 1 if ok else 0
    w('[回填结果] %d/%d 成功' % (okn, len(todo)))
    if okn:
        w('[索引] 刷新协作中心 Eagle 索引（collab_eagle.py --refresh）...')
        try:
            r = subprocess.run([sys.executable, os.path.join(TOOLS, 'collab_eagle.py'), '--refresh'],
                               capture_output=True, timeout=180)
            w('  ' + (r.stdout or b'').decode('utf-8', 'replace').strip()[:300])
        except Exception as e:
            w('  WARN 刷新失败 %r（手动跑 collab_eagle.py --refresh）' % (e,))
    return 0 if okn == len(todo) else 1


def main():
    args = sys.argv[1:]
    urls = []
    folder = ''
    name_opt = ''
    i = 0
    while i < len(args):
        if args[i] == '--url' and i + 1 < len(args):
            urls.append(args[i + 1]); i += 2
        elif args[i] == '--folder' and i + 1 < len(args):
            folder = args[i + 1]; i += 2
        elif args[i] == '--name' and i + 1 < len(args):
            name_opt = args[i + 1]; i += 2
        else:
            i += 1
    if '--check' not in args and '--apply' not in args:
        print('[用法] python eagle_backfill.py --check | --apply   [--url <R2 URL> ...] [--folder 方舟/生物] [--name 名]')
        return 2
    w('[时间] ' + time.strftime('%Y-%m-%d %H:%M:%S'))
    try:
        rc = do_check(urls) if '--check' in args else do_apply(urls, folder, name_opt)
    except Exception as e:
        w('[错误] %r' % (e,))
        rc = 2
    dump()
    return rc


if __name__ == '__main__':
    sys.exit(main())
