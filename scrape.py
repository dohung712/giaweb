#!/usr/bin/env python3
"""Quet gia thegioididong.com va dienmayxanh.com bang chinh API cong khai cua hai trang.
Chi dung thu vien co san cua Python, khong can token, khong ton phi.
Ket qua: data/tgdd.json, data/dmx.json (ban moi nhat) va data/hist/<ngay>-<site>.json.gz (lich su).
Chay:  python scrape.py            (ca hai trang)
       python scrape.py --only tgdd --limit 5   (thu nhanh: 5 muc danh muc dau)
"""
import argparse, concurrent.futures, threading, datetime, gzip, json, os, re, sys, time, urllib.request

SITES = {
    'tgdd': {'api': 'https://api.thegioididong.com/gw/bus-tgdd-tmdt/api', 'web': 'https://www.thegioididong.com'},
    'dmx': {'api': 'https://api.dienmayxanh.com/gw/bus-dmx-tmdt/api', 'web': 'https://www.dienmayxanh.com'},
}
PROVINCE = int(os.environ.get('PROVINCE_ID', '1020'))  # 1020 = Da Nang (1027 = TP.HCM)
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
SKIP = re.compile(r'khuyen-mai|chuong-trinh|flashsale|bao-hanh|hoi-dap|thong-tin|dich-vu|tien-ich|sim-so-dep|the-cao|ve-may-bay|tra-gop|tra-cham|he-thong|kinh-nghiem|lien-he|b2b|tin-tuc|tuyen-dung|danh-muc|sam-do|esim|dat-ve|thanh-toan|nap-|may-doi-tra|sieu-thi|qua-tang|-ldp$|^gia-soc|hang-moi|moi-ve|uu-dai|sale|giam-gia|^tin|^video|^huong-dan|dieu-khoan|chinh-sach|quy-che|quy-dinh|noi-quy|chat-luong|thoa-thuan')
# Cac danh muc chinh luon quet (phong khi menu thay doi)
EXTRA = {
    'tgdd': ['dtdd', 'laptop', 'may-tinh-bang', 'dong-ho-thong-minh', 'dong-ho', 'phu-kien', 'sac-dtdd', 'sac-cap', 'tai-nghe', 'loa', 'chuot-may-tinh', 'ban-phim', 'the-nho', 'usb', 'pc-may-in', 'man-hinh-may-tinh', 'may-in', 'camera', 'op-lung-dien-thoai', 'mieng-dan-man-hinh'],
    'dmx': ['tivi', 'tu-lanh', 'may-giat', 'may-lanh', 'may-say-quan-ao', 'may-loc-nuoc', 'noi-com-dien', 'may-loc-khong-khi', 'bep-dien', 'quat', 'gia-dung', 'may-nuoc-nong', 'tu-dong', 'robot-hut-bui', 'laptop', 'dien-thoai', 'dong-ho', 'phu-kien', 'loa-ldp'],
}
VN = datetime.timezone(datetime.timedelta(hours=7))


def http(url, body=None, site=None, tries=4, timeout=40):
    web = SITES[site]['web']
    hdr = {'User-Agent': UA, 'Origin': web, 'Referer': web + '/', 'Accept': 'application/json, text/plain, */*'}
    data = None
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        hdr['Content-Type'] = 'application/json; charset=utf-8'
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:  # noqa
            last = e
            time.sleep(1.5 * (k + 1))
    raise RuntimeError(str(last))


def menu_urls(site):
    out = set(EXTRA[site])
    try:
        j = http(SITES[site]['api'] + '/Static/GetMenu', site=site)
        def walk(x):
            if isinstance(x, dict):
                u = x.get('url')
                if isinstance(u, str) and re.fullmatch(r'[a-z0-9\-]+', u) and not SKIP.search(u):
                    out.add(u)
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(j.get('data'))
    except Exception as e:  # noqa
        print('  menu loi:', e)
    return sorted(out)


def parse_sold(s):
    if not s:
        return 0
    m = re.search(r'([\d.,]+)\s*(k\b|tr\b)?', str(s), re.I)
    if not m:
        return 0
    num, k = m.group(1), m.group(2)
    if k:
        return int(round(float(num.replace(',', '.')) * (1000 if k.lower() == 'k' else 1000000)))
    return int(re.sub(r'\D', '', num) or 0)


def compact(p, site):
    pps = [x for x in (p.get('productPrices') or []) if x.get('price')]
    if not pps or p.get('hiddenPrice'):
        return None
    pp = pps[0]
    promo = ''
    try:
        pr = pp.get('promotions') or {}
        box = pr.get('boxTitle') or ''
        gift = ''
        for g in pr.get('giftPromotions') or []:
            for it in g.get('lstGift') or []:
                gift = it.get('displayName') or it.get('name') or ''
                break
            if gift:
                break
        promo = (box + (' \u00b7 ' if box and gift else '') + gift)[:140]
    except Exception:  # noqa
        pass
    end = (pp.get('endDate') or '')[:10]
    br = (p.get('brand') or {}).get('brandName') or ''
    im = str(p.get('avatar') or '').replace('https://cdn.tgdd.vn/', '')
    row = {
        'i': str(p.get('id')), 'c': p.get('productPEId') or '', 'n': p.get('name') or p.get('modelName') or '',
        'u': p.get('url') or '', 'b': br, 'g': p.get('cateName') or '',
        'p': int(pp.get('price') or 0), 'l': int(pp.get('sysPrice') or pp.get('price') or 0),
        'd': int(pp.get('discountPercent') or 0), 'st': pp.get('stock'), 'ok': 1 if pp.get('isCanBuy') else 0,
        'sd': parse_sold(p.get('totalSold')), 'r': p.get('rate') or 0, 'rn': p.get('totalRate') or 0,
        'q': promo, 'e': end,
    }
    if im and row['p'] >= 500000:
        row['im'] = im
    return row


def scan_site(site, limit=0, delay=0.15, workers=6):
    api = SITES[site]['api'] + '/Cate/GetproductCateV2'
    # do nhanh: bi chan thi bao ngay, khong cho het tung danh muc
    probe = {'pageIndex': 1, 'pageSize': 5, 'provinceId': PROVINCE, 'urlCate': EXTRA[site][0], 'cateId': '',
             'filters': [{'filterId': 1, 'filterTypeId': 6, 'sortName': 'FEATURED_PRODUCTS', 'url': ''}]}
    t0 = time.time()
    try:
        http(api, probe, site, tries=2, timeout=20)
    except Exception as e:  # noqa
        raise RuntimeError(f'khong ket noi duoc sau {time.time() - t0:.0f}s ({e}); may chu nay co the bi chan')
    cats = menu_urls(site)
    if limit:
        cats = cats[:limit]
    print(f'[{site}] {len(cats)} danh muc')
    items, seen, ok_cats = {}, set(), [0]
    lock = threading.Lock()

    # Web chi tra mot phan phien ban moi lan hoi, nen hoi 2 cach (noi bat + mac dinh) roi gop lai.
    noi_bat = [{'filterId': 1, 'filterTypeId': 6, 'sortName': 'FEATURED_PRODUCTS', 'url': ''}]

    def do_cate(cate):
        got_cate = 0
        for loc in (noi_bat, []):
            trong = 0
            for page in range(1, 60):
                body = {'pageIndex': page, 'pageSize': 100, 'provinceId': PROVINCE, 'urlCate': cate, 'cateId': '', 'filters': loc}
                try:
                    j = http(api, body, site, tries=3)
                except Exception as e:  # noqa
                    print(f'  {cate} trang {page}: loi {str(e)[:80]}')
                    break
                prods = ((j or {}).get('data') or {}).get('products') or []
                if not prods:
                    break
                new = mua = 0
                with lock:
                    for p in prods:
                        key = f"{p.get('id')}-{p.get('productPEId') or ''}"
                        c = compact(p, site)
                        mua += bool(c and c['ok'])
                        if key in seen:
                            if c and c['ok'] and not (items.get(key) or {}).get('ok'):
                                items[key] = dict(c, i=key)
                            continue
                        seen.add(key)
                        new += 1
                        if c:
                            items[key] = dict(c, i=key)
                            got_cate += 1
                trong = 0 if mua else trong + 1
                if new == 0 or (not loc and trong >= 2):
                    break
                time.sleep(delay)
        if got_cate:
            with lock:
                ok_cats[0] += 1
                print(f'  {cate}: +{got_cate} (tong {len(items)})', flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(do_cate, cats))
    print(f'[{site}] xong: {len(items)} san pham, {sum(1 for w in items.values() if w["ok"])} dang ban, {ok_cats[0]} danh muc co hang')
    return list(items.values())


MIN_TON = 2000000
BO_TON = {'Đồng hồ thời trang'}


def scan_stock(docs, workers=5):
    """Sieu thi nao o Da Nang con hang, theo tung ma (chi mon tu 2 trieu, tru dong ho thoi trang)."""
    codes = {}
    for site, items in docs.items():
        for w in items:
            if w['c'] and w['ok'] and w['p'] >= MIN_TON and w['g'] not in BO_TON:
                codes.setdefault(w['c'], site)
    stores, out, bad, lock = {}, {}, [0], threading.Lock()

    def one(kv):
        code, site = kv
        if bad[0] > 60:
            return
        try:
            j = http(SITES[site]['api'] + '/Store/GetStoreByDeliveryPolicy',
                     {'productCode': code, 'provinceId': PROVINCE, 'wardId': 0, 'haveStock': True, 'haveStore': True, 'siteId': 2},
                     site, tries=2, timeout=20)
            L = [x for x in ((j or {}).get('data') or {}).get('storeList') or [] if x.get('isStockAvailable')]
        except Exception:  # noqa
            with lock:
                bad[0] += 1
            return
        with lock:
            for x in L:
                stores[str(x['storeID'])] = [x.get('additionalInfoValue') or '', (x.get('webAddress') or '').split(', Th\u00e0nh ph\u1ed1')[0]]
            if L:
                out[code] = [x['storeID'] for x in L]
        time.sleep(0.05)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, codes.items()))
    me = [int(k) for k, v in stores.items() if '351 Nguy\u1ec5n H\u1eefu Th\u1ecd' in v[1] or '351 Nguy\u1ec5n H\u1eefu Th\u1ecd' in v[0]]
    print(f'[ton] xong: hoi {len(codes)} ma, {len(out)} ma con hang o Da Nang, {bad[0]} loi, 351 = {me}')
    if bad[0] > max(60, len(codes) * 0.1) or not out:
        raise RuntimeError('qua nhieu loi, giu ton cu')
    return {'min': MIN_TON, 'bo': sorted(BO_TON), 'me': me, 'stores': stores, 'items': out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', choices=list(SITES))
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'))
    ap.add_argument('--force', action='store_true', help='chay lai du hom nay da co du lieu')
    a = ap.parse_args()
    now = datetime.datetime.now(VN)
    today = now.strftime('%Y-%m-%d')
    os.makedirs(os.path.join(a.out, 'hist'), exist_ok=True)
    meta_p = os.path.join(a.out, 'index.json')
    meta = {'dates': [], 'at': ''}
    if os.path.exists(meta_p):
        meta = json.load(open(meta_p, encoding='utf-8'))
    if not a.force and not a.only and today in meta.get('dates', []) and meta.get('full') == today:
        print('Hom nay da quet xong, bo qua.')
        return 0
    bad = 0
    docs = {}
    for site in ([a.only] if a.only else SITES):
        try:
            items = scan_site(site, a.limit)
        except Exception as e:  # noqa
            print(f'[{site}] LOI: {e}')
            bad += 1
            continue
        old_p = os.path.join(a.out, site + '.json')
        old_n = 0
        if os.path.exists(old_p):
            try:
                old_n = len(json.load(open(old_p, encoding='utf-8')).get('items', []))
            except Exception:  # noqa
                pass
        if not items or (old_n and not a.limit and len(items) < old_n * 0.5):
            print(f'[{site}] chi duoc {len(items)} (truoc do {old_n}), giu du lieu cu')
            bad += 1
            continue
        docs[site] = items
        doc = {'v': 1, 'site': site, 'at': now.isoformat(timespec='seconds'), 'date': today, 'province': PROVINCE, 'items': items}
        raw = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
        open(old_p, 'w', encoding='utf-8').write(raw)
        with gzip.open(os.path.join(a.out, 'hist', f'{today}-{site}.json.gz'), 'wt', encoding='utf-8', compresslevel=9) as f:
            f.write(raw)
    if len(docs) == len(SITES) and not a.limit:
        try:
            ton = scan_stock(docs)
            ton.update({'v': 1, 'date': today, 'at': now.isoformat(timespec='seconds')})
            json.dump(ton, open(os.path.join(a.out, 'ton-dn.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        except Exception as e:  # noqa
            print(f'[ton] LOI: {e}')
    # chi muc luc + don lich su cu
    files = os.listdir(os.path.join(a.out, 'hist'))
    dates = sorted({f[:10] for f in files if re.match(r'\d{4}-\d{2}-\d{2}-', f)})
    cut = (now - datetime.timedelta(days=60)).strftime('%Y-%m-%d')
    for f in files:
        if f[:10] < cut:
            os.remove(os.path.join(a.out, 'hist', f))
    dates = [d for d in dates if d >= cut]
    meta = {'dates': dates, 'at': now.isoformat(timespec='seconds'), 'sites': list(SITES), 'full': today if (not a.only and not a.limit and not bad) else meta.get('full', '')}
    json.dump(meta, open(meta_p, 'w', encoding='utf-8'), ensure_ascii=False)
    return 1 if bad and not a.only else 0


if __name__ == '__main__':
    sys.exit(main())
