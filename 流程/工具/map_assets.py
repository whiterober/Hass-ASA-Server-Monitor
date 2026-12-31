# -*- coding: utf-8 -*-
# 新增地图·底图素材一键生成（底图 → 三件套 webp + R2 三张源图 jpg 并上传校验）
# 用法: python 流程\工具\map_assets.py <地图Id> <底图图片路径> <宣传图KeyArt路径> [--no-upload]
#   例: python 流程\工具\map_assets.py Dra tmp\_src_dra_map.png tmp\_src_dra_keyart.jpg
# 产物:
#   tmp\_map_assets\<low>.webp (2048x2048) / <low>_s.webp (1024x1024) / <low>_promo.webp (1280x720)  ← 随 CF Pages 打包 maps/
#   R2 ASA/misc/<low>.jpg / <low>_s.jpg / <Cap>_compressed.jpg（回读 md5 + HTTP 200 校验）
import io, os, sys, hashlib, time, shutil
from urllib.request import Request, urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ASSETS = os.path.join(ROOT, 'tmp', '_map_assets')
R2TMP = os.path.join(ROOT, 'tmp', '_tmp_map_r2')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    no_upload = '--no-upload' in sys.argv
    if len(args) < 3:
        print('[用法] python 流程\\工具\\map_assets.py <地图Id> <底图图片路径> <宣传图KeyArt路径> [--no-upload]')
        return
    mid, mapp, artp = args[0].strip(), args[1].strip(), args[2].strip()
    low = mid.lower()
    cap = mid[:1].upper() + mid[1:]
    for p in (mapp, artp):
        if not os.path.isfile(p):
            print('[错误] 文件不存在: ' + p)
            return
    from PIL import Image
    os.makedirs(ASSETS, exist_ok=True)
    os.makedirs(R2TMP, exist_ok=True)
    ts = time.strftime('%Y%m%d_%H%M%S')

    im = Image.open(mapp).convert('RGB')
    if im.size != (2048, 2048):
        print('[提示] 底图原尺寸 %s → resize 到 2048x2048' % (im.size,))
        im = im.resize((2048, 2048), Image.LANCZOS)
    im_s = im.resize((1024, 1024), Image.LANCZOS)
    ka = Image.open(artp).convert('RGB').resize((1280, 720), Image.LANCZOS)

    outs = [(os.path.join(ASSETS, low + '.webp'), im, 'WEBP', {'quality': 70, 'method': 6}),
            (os.path.join(ASSETS, low + '_s.webp'), im_s, 'WEBP', {'quality': 70, 'method': 6}),
            (os.path.join(ASSETS, low + '_promo.webp'), ka, 'WEBP', {'quality': 70, 'method': 6})]
    for p, img, fmt, kw in outs:
        if os.path.isfile(p):
            shutil.copy2(p, p + '.bak_' + ts)
        img.save(p, fmt, **kw)
        print('WEBP %-22s %dB' % (os.path.basename(p), os.path.getsize(p)))

    jobs = [(os.path.join(R2TMP, low + '.jpg'), im, {'quality': 90, 'optimize': True}, 'ASA/misc/%s.jpg' % low),
            (os.path.join(R2TMP, low + '_s.jpg'), im_s, {'quality': 88, 'optimize': True}, 'ASA/misc/%s_s.jpg' % low),
            (os.path.join(R2TMP, cap + '_compressed.jpg'), ka, {'quality': 88, 'optimize': True}, 'ASA/misc/%s_compressed.jpg' % cap)]
    for p, img, kw, key in jobs:
        img.save(p, 'JPEG', **kw)
        print('JPG  %-22s %dB -> %s' % (os.path.basename(p), os.path.getsize(p), key))
    if no_upload:
        print('[--no-upload] 跳过 R2 上传')
        return
    os.environ['ACCOUNTS_FILE'] = os.path.join(ROOT, '独立后端', 'accounts.json')
    sys.path.insert(0, os.path.join(ROOT, '独立后端'))
    import dino_backend as db
    for p, img, kw, key in jobs:
        data = io.open(p, 'rb').read()
        want = hashlib.md5(data).hexdigest()
        ok = False
        for attempt in range(2):
            try:
                db._r2_upload(key, data, 'image/jpeg')
                back = db._r2_download(key)
                ok = hashlib.md5(back).hexdigest() == want
                if ok:
                    break
            except Exception as e:
                print('  上传第 %d 次失败: %r' % (attempt + 1, e))
                time.sleep(2)
        print('R2 %-28s 回读校验=%s' % (key, 'OK' if ok else 'FAIL'))
        try:
            req = Request('https://img.whiterober.ccwu.cc/' + key, headers={'User-Agent': UA})
            with urlopen(req, timeout=15) as r:
                r.read(16)
                print('   HTTP %s %s' % (r.status, r.headers.get('content-type', '')))
        except Exception as e:
            print('   HTTP 校验失败: %r' % (e,))


if __name__ == '__main__':
    main()
