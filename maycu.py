# -*- coding: utf-8 -*-
"""Doc may cu Dien May Xanh con hang tai Da Nang (lay tu tool Radar Uu Dai, gop vao Phan tich gia 01/01/2027).
Ket qua: data/may-cu.json. Chi co gia cong khai tren web, khong luu so IMEI.
  python maycu.py                 quet tat ca nganh (bo qua neu hom nay da quet du)
  python maycu.py --force         quet lai
  python maycu.py --nganh tivi    chi quet mot nganh, cac nganh khac giu so cu
Nganh nao loi thi giu so lan truoc cua nganh do va ghi ngay cu."""
import argparse, concurrent.futures as cf, datetime, json, os, re, sys, threading, time, urllib.request

API = 'https://api.dienmayxanh.com/gw/mwg-utilities/api/used-product/'
TINH = 1020  # Da Nang
NGANH = [('dien-thoai', 'Điện thoại'), ('laptop', 'Laptop'), ('may-tinh-bang', 'Máy tính bảng'), ('phu-kien', 'Phụ kiện'),
         ('tivi', 'Tivi'), ('tu-lanh', 'Tủ lạnh'), ('may-giat', 'Máy giặt'), ('may-lanh', 'Máy lạnh'), ('may-say-quan-ao', 'Máy sấy quần áo'),
         ('tu-dong', 'Tủ đông, tủ mát'), ('may-loc-nuoc', 'Máy lọc nước'), ('may-nuoc-nong', 'Máy nước nóng'), ('may-rua-chen', 'Máy rửa chén'),
         ('dien-gia-dung', 'Điện gia dụng'), ('noi-com-dien', 'Nồi cơm điện'), ('noi-chien-khong-dau', 'Nồi chiên không dầu'), ('bep-tu', 'Bếp từ'),
         ('bep-hong-ngoai', 'Bếp hồng ngoại'), ('bep-ga', 'Bếp ga'), ('binh-dun-sieu-toc', 'Ấm siêu tốc'), ('may-xay-sinh-to', 'Máy xay sinh tố'),
         ('may-ep-trai-cay', 'Máy ép trái cây'), ('quat', 'Quạt'), ('quat-dieu-hoa', 'Quạt điều hòa')]
LOAI = {2: 'Đã sử dụng', 4: 'Hàng thu mua', 7: 'Trưng bày', 8: 'Thanh lý'}
VN = datetime.timezone(datetime.timedelta(hours=7))
GIU = 45  # so ngay giu lich su gia cua mot may
HET = time.time() + 25 * 60  # qua 25 phut thi thoi, nganh chua xong giu so cu


T0 = time.time()


def goi(duong, body):
    d = json.dumps(body).encode()
    for lan in range(3):
        if time.time() > HET:
            raise RuntimeError('het gio')
        try:
            r = urllib.request.Request(API + duong, data=d, headers={
                'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0', 'os': 'WebDMX', 'siteid': '2', 'platform': '1',
                'provinceid': str(TINH), 'deviceid': 'radar-public-web'})
            with urllib.request.urlopen(r, timeout=30) as f:
                j = json.loads(f.read().decode('utf-8'))
            if j.get('code') != 0 or not j.get('data'):
                raise RuntimeError('nguon khong tra du lieu')
            return j['data']
        except Exception as e:  # noqa
            if lan == 2:
                raise RuntimeError(str(e)[:120])
            time.sleep(1.5 * (lan + 1))


def nhom_may(nganh):
    """Cac model co may cu trong mot nganh: {(ma nganh con, ma model)}"""
    ra = set()
    for t in range(101):
        d = goi('category/by-url', {'provinceId': TINH, 'wardId': 0, 'type': -1, 'curl': nganh, 'o': 4, 'pi': t, 'ps': 20})
        L = d.get('items')
        if not isinstance(L, list) or not isinstance(d.get('remain'), (int, float)):
            raise RuntimeError('nguon doi cach tra danh muc')
        for p in L:
            m = str(p.get('modelCode') or '')
            if m.isdigit():
                ra.add((str((p.get('category') or {}).get('categoryCode') or d.get('cateCode')), m))
        if d['remain'] <= 0:
            return ra
        if not L:
            raise RuntimeError('danh muc doc chua du')
    raise RuntimeError('danh muc qua dai')


def may_cua(cate, model):
    ra = []
    for t in range(101):
        d = goi('imei-list', {'provinceId': TINH, 'wardId': 0, 'type': -1, 'cateCode': cate, 'modelCode': model, 'productCode': None,
                              'colorIds': [], 'isHavePromotion': False, 'pi': t})
        L, n, co = d.get('items'), d.get('total'), d.get('pageSize')
        if not isinstance(L, list) or not isinstance(n, (int, float)) or not co:
            raise RuntimeError('nguon doi cach tra danh sach may')
        ra += L
        if n - (t + 1) * co <= 0:
            return ra
        if not L:
            raise RuntimeError('danh sach may doc chua du')
    raise RuntimeError('danh sach may qua dai')


def so(x):
    try:
        x = float(x)
        return int(round(x)) if 0 < x < 1e10 else 0
    except (TypeError, ValueError):
        return 0


def gon(p, nganh):
    """Mot may cu, bo het phan khong can (IMEI, nguoi chup anh...)"""
    i, m, slug, loai = str(p.get('oldId') or ''), str(p.get('modelCode') or ''), str(p.get('productUrl') or ''), p.get('inventoryStatusId')
    if not i.isdigit() or not m.isdigit() or not re.fullmatch(r'[a-z0-9-]+', slug) or p.get('provinceId') != TINH or p.get('siteId') != 2:
        return None
    if not so(p.get('quantity')) or p.get('isLocking') is True or loai not in LOAI or not p.get('storeId'):
        return None
    gia = so(p.get('priceAfterPromotion'))
    if not gia:
        return None
    anh = str(p.get('representImage') or '')
    return {'i': i, 'g': nganh, 'n': str(p.get('modelName') or p.get('productName') or 'Máy cũ').strip()[:160],
            'h': str((p.get('brand') or {}).get('brandName') or p.get('manufacturerName') or '').strip()[:40],
            'k': str((p.get('category') or {}).get('categoryName') or '').strip()[:60], 'm': m, 'u': slug, 'l': loai,
            't': str(p.get('status') or '').strip()[:120], 'b': str(p.get('warrantyInfo') or p.get('warrantyStatus') or '').strip()[:80],
            'p': gia, 'o': so(p.get('productPrice')), 's': str(p['storeId']),
            'a': anh if re.match(r'https://(cdn|cdnv2)\.tgdd\.vn/', anh) else '',
            '_st': [str(p.get('storeName') or '').strip()[:80], str(p.get('storeAddress') or '').strip()[:200]]}


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--out', default='data')
    a.add_argument('--force', action='store_true')
    a.add_argument('--nganh', default='')
    a.add_argument('--luong', type=int, default=3)
    a = a.parse_args()
    f = os.path.join(a.out, 'may-cu.json')
    try:
        cu = json.load(open(f, encoding='utf-8'))
    except (OSError, ValueError):
        cu = {}
    nay = datetime.datetime.now(VN)
    ngay = nay.strftime('%Y-%m-%d')
    NG = cu.get('nganh') or {}
    if not a.force and not a.nganh and cu and all((NG.get(k) or {}).get('d') == ngay for k, _ in NGANH):
        print('may cu: hom nay da quet du, bo qua')
        return 0
    lam = [k for k, _ in NGANH if (not a.nganh or k == a.nganh) and (a.force or a.nganh or (NG.get(k) or {}).get('d') != ngay)]
    loi, moi, khoa = {}, {}, threading.Lock()
    with cf.ThreadPoolExecutor(a.luong) as ex:
        viec = {}
        for k, r in [(k, ex.submit(nhom_may, k)) for k in lam]:
            try:
                for c, m in r.result():
                    viec[ex.submit(may_cua, c, m)] = k
                moi.setdefault(k, {})
            except Exception as e:  # noqa
                loi[k] = str(e)
        print(f'may cu: {len(viec)} model, {len(loi)} nganh loi, {int(time.time() - T0)} giay', flush=True)
        for r in cf.as_completed(viec):
            k = viec[r]
            try:
                for p in r.result():
                    x = gon(p, k)
                    if x:
                        with khoa:
                            moi[k][x['i']] = x
            except Exception as e:  # noqa
                loi[k] = str(e)
    # Mot nganh chi duoc thay khi doc du. Dang co may ma lan nay ra 0 thi coi la loi nguon
    dem = {}
    for p in cu.get('items') or []:
        dem[p['g']] = dem.get(p['g'], 0) + 1
    for k in list(moi):
        if k not in loi and not moi[k] and dem.get(k, 0) >= 5:
            loi[k] = 'nguon tra 0 may'
        if k in loi:
            del moi[k]
    if not moi:
        print('may cu LOI, giu so cu:', '; '.join(f'{k}: {v}' for k, v in loi.items())[:300])
        return 1
    ST, LS, TR = dict(cu.get('st') or {}), dict(cu.get('ls') or {}), dict(cu.get('tr') or {})
    giu = {}
    for k in [x for x, _ in NGANH]:  # mot may nam o nhieu nganh (gia dung / noi com) thi chi giu mot
        for p in (moi[k].values() if k in moi else [x for x in cu.get('items') or [] if x['g'] == k]):
            if k in moi:
                ST[p['s']] = p.pop('_st')
                ls = [x for x in LS.get(p['i'], []) if x[0] != ngay]
                if not ls or ls[-1][1] != p['p']:
                    ls.append([ngay, p['p']])
                LS[p['i']] = ls[-8:]
                TR[p['i']] = ngay
            c = giu.get(p['i'])
            giu[p['i']] = dict(p, g=p['g']) if not c or c['g'] == 'dien-gia-dung' else c
    lim = (nay - datetime.timedelta(days=GIU)).strftime('%Y-%m-%d')
    LS = {i: v for i, v in LS.items() if i in giu or TR.get(i, v[-1][0]) >= lim}
    TR = {i: v for i, v in TR.items() if i in LS and i not in giu}
    ban = {p['s'] for p in giu.values()}
    for k in moi:
        NG[k] = {'d': ngay, 'n': len(moi[k])}
    d = {'v': 1, 'at': nay.isoformat(timespec='seconds'), 'date': ngay, 'tu': cu.get('tu') or ngay,
         'ten': dict(NGANH), 'nganh': NG, 'loi': sorted(loi), 'st': {k: v for k, v in ST.items() if k in ban},
         'items': sorted(giu.values(), key=lambda p: (p['g'], p['i'])), 'ls': LS, 'tr': TR}
    with open(f + '.tam', 'w', encoding='utf-8') as o:
        json.dump(d, o, ensure_ascii=False, separators=(',', ':'))
    os.replace(f + '.tam', f)
    print(f"may cu xong: {len(giu)} may, {len(d['st'])} sieu thi, {len(moi)} nganh, loi {len(loi)}, {int(time.time() - T0)} giay, {os.path.getsize(f) // 1024} KB" + (' LOI ' + '; '.join(f'{k}: {v}' for k, v in loi.items())[:200] if loi else ''))
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main())
