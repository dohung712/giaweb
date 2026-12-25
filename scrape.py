#!/usr/bin/env python3
"""Quet gia thegioididong.com, dienmayxanh.com va topzone.vn bang chinh API cong khai cua ba trang.
Chi dung thu vien co san cua Python, khong can token, khong ton phi.
Ket qua: data/tgdd.json, data/dmx.json, data/tz.json (ban moi nhat), data/ton-dn.json (ton tung sieu thi o Da Nang, ca quay TopZone) va data/hist/<ngay>-<site>.json.gz (lich su).
Chay:  python scrape.py            (ca hai trang)
       python scrape.py --only tgdd --limit 5   (thu nhanh: 5 muc danh muc dau)
"""
import argparse, concurrent.futures, threading, datetime, gzip, json, os, re, sys, time, urllib.request

SITES = {
    'tgdd': {'api': 'https://api.thegioididong.com/gw/bus-tgdd-tmdt/api', 'web': 'https://www.thegioididong.com'},
    'dmx': {'api': 'https://api.dienmayxanh.com/gw/bus-dmx-tmdt/api', 'web': 'https://www.dienmayxanh.com'},
    'tz': {'api': 'https://api.topzone.vn/gw/bus-topzone-tmdt/api', 'web': 'https://www.topzone.vn'},
}
PROVINCE = int(os.environ.get('PROVINCE_ID', '1020'))  # 1020 = Da Nang (1027 = TP.HCM)
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
SKIP = re.compile(r'khuyen-mai|chuong-trinh|flashsale|bao-hanh|hoi-dap|thong-tin|dich-vu|tien-ich|sim-so-dep|the-cao|ve-may-bay|tra-gop|tra-cham|he-thong|kinh-nghiem|lien-he|b2b|tin-tuc|tuyen-dung|danh-muc|sam-do|esim|dat-ve|thanh-toan|nap-|may-doi-tra|sieu-thi|qua-tang|-ldp$|^gia-soc|hang-moi|moi-ve|uu-dai|sale|giam-gia|^tin|^video|^huong-dan|dieu-khoan|chinh-sach|quy-che|quy-dinh|noi-quy|chat-luong|thoa-thuan')
# Cac danh muc chinh luon quet (phong khi menu thay doi)
EXTRA = {
    'tgdd': ['dtdd', 'laptop', 'may-tinh-bang', 'dong-ho-thong-minh', 'dong-ho', 'phu-kien', 'sac-dtdd', 'sac-cap', 'tai-nghe', 'loa', 'chuot-may-tinh', 'ban-phim', 'the-nho', 'usb', 'pc-may-in', 'man-hinh-may-tinh', 'may-in', 'camera', 'op-lung-dien-thoai', 'mieng-dan-man-hinh'],
    'dmx': ['tivi', 'tu-lanh', 'may-giat', 'may-lanh', 'may-say-quan-ao', 'may-loc-nuoc', 'noi-com-dien', 'may-loc-khong-khi', 'bep-dien', 'quat', 'gia-dung', 'may-nuoc-nong', 'tu-dong', 'robot-hut-bui', 'laptop', 'dien-thoai', 'dong-ho', 'phu-kien', 'loa-ldp'],
    'tz': ['iphone', 'mac-apple', 'mac', 'imac', 'ipad', 'apple-watch', 'tai-nghe', 'loa', 'phu-kien', 'am-thanh', 'camera-hanh-trinh-hanh-dong', 'flycam', 'adapter-sac', 'sac-du-phong', 'airtag', 'phim-but', 'op-lung-iphone'],
}
# Ten nhom tren topzone.vn doi sang ten nhom cua thegioididong.com
NHOM_TZ = {'iPhone': '\u0110i\u1ec7n tho\u1ea1i', 'iPad': 'M\u00e1y t\u00ednh b\u1ea3ng', 'Mac': 'Laptop', 'MacBook': 'Laptop', 'iMac, Mac mini': 'M\u00e1y t\u00ednh \u0111\u1ec3 b\u00e0n', 'Watch': '\u0110\u1ed3ng h\u1ed3 th\u00f4ng minh', 'iMac': 'M\u00e1y t\u00ednh \u0111\u1ec3 b\u00e0n'}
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


def dang_ban(pps, luc=None):
    """Muc gia web dang hien. Muc dau la gia thuong; cac muc sau la chuong trinh online theo khung gio.
    Web hien muc chuong trinh dang chay (ke ca khi cao hon gia thuong), khong co thi hien gia thuong."""
    luc = luc or datetime.datetime.now(VN).strftime('%Y-%m-%dT%H:%M:%S')
    for x in pps[1:]:
        if x.get('isCanBuy') and (x.get('startDate') or '') <= luc <= (x.get('endDate') or '9'):
            return x
    return pps[0]


def compact(p, site):
    pps = [x for x in (p.get('productPrices') or []) if x.get('price')]
    if not pps or p.get('hiddenPrice'):
        return None
    pp = dang_ban(pps)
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
    if int(pps[0]['price']) != row['p']:
        row['pt'] = int(pps[0]['price'])  # gia thuong, khi web dang hien gia online khac
    if im and row['p'] >= 500000:
        row['im'] = im
    return row


def scan_site(site, limit=0, delay=0.15, workers=6):
    api = SITES[site]['api'] + '/Cate/GetproductCateV2'
    # do nhanh: bi chan thi bao ngay, khong cho het tung danh muc
    probe = {'pageIndex': 0, 'pageSize': 5, 'provinceId': PROVINCE, 'urlCate': EXTRA[site][0], 'cateId': '',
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
    items, ok_cats = {}, [0]
    lock = threading.Lock()

    # Trang danh so tu 0. Hang dang ban nam o cac trang dau, het hang nam cuoi:
    # hai trang lien tiep khong con mon nao mua duoc thi dung.
    loc = [{'filterId': 1, 'filterTypeId': 6, 'sortName': 'FEATURED_PRODUCTS', 'url': ''}]

    def do_cate(cate):
        got_cate, trong, thay, hong = 0, 0, set(), 0
        for page in range(0, 80):
            body = {'pageIndex': page, 'pageSize': 100, 'provinceId': PROVINCE, 'urlCate': cate, 'cateId': '', 'filters': loc}
            try:
                j = http(api, body, site, tries=3)
            except Exception as e:  # noqa
                print(f'  {cate} trang {page}: loi {str(e)[:80]}')
                hong += 1  # mot trang loi thi qua trang sau, ba trang lien tiep loi moi dung
                if hong >= 3:
                    break
                continue
            hong = 0
            prods = ((j or {}).get('data') or {}).get('products') or []
            khoa = {f"{p.get('id')}-{p.get('productPEId') or ''}": p for p in prods}
            if not set(khoa) - thay:
                break
            thay |= set(khoa)
            mua = 0
            with lock:
                for key, p in khoa.items():
                    c = compact(p, site)
                    mua += bool(c and c['ok'])
                    if c and (key not in items or (c['ok'] and not items[key]['ok'])):
                        got_cate += key not in items
                        items[key] = dict(c, i=key)
            trong = 0 if mua else trong + 1
            if trong >= 2:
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
BO_TON = {'\u0110\u1ed3ng h\u1ed3 th\u1eddi trang'}
# Hang ban o quay TopZone (ma 10341), web thegioididong khong tinh vao ton cua 351
HANG_TZ = re.compile(r'apple|macbook|iphone|ipad|airpods|shokz|dji|marshall|garmin|insta360|pitaka|alpha works|ugreen|jbl|harman|bose|sony|beats|belkin|anker', re.I)


def scan_stock(docs, workers=5):
    """Sieu thi nao o Da Nang con hang, theo tung ma (chi mon tu 2 trieu, tru dong ho thoi trang).
    Hoi rieng quay TopZone 351 (siteId 16) cho cac hang ban o quay do."""
    codes, tz = {}, set()
    for site in ('tgdd', 'dmx', 'tz'):
        for w in docs.get(site) or []:
            if not (w['c'] and w['ok']) or w['g'] in BO_TON:
                continue
            if site != 'tz' and w['p'] >= MIN_TON:
                codes.setdefault(w['c'], site)
            if 'tz' in docs and (w['p'] >= 500000 if site == 'tz' else w['p'] >= MIN_TON and HANG_TZ.search(w['b'] + ' ' + w['n'])):
                tz.add(w['c'])
    stores, out, bad, tzx, lock = {}, {}, {2: 0, 16: 0}, [], threading.Lock()

    def one(job):
        code, site, sid = job
        if bad[sid] > 60:
            if sid == 16:
                tzx.append(code)
            return
        try:
            j = http(SITES[site]['api'] + '/Store/GetStoreByDeliveryPolicy',
                     {'productCode': code, 'provinceId': PROVINCE, 'wardId': 0, 'haveStock': True, 'haveStore': True, 'siteId': sid},
                     site, tries=2, timeout=20)
            L = [x for x in ((j or {}).get('data') or {}).get('storeList') or [] if x.get('isStockAvailable')]
        except Exception:  # noqa
            with lock:
                bad[sid] += 1
                if sid == 16:
                    tzx.append(code)
            return
        with lock:
            for x in L:
                stores[str(x['storeID'])] = [x.get('additionalInfoValue') or '', (x.get('webAddress') or '').split(', Th\u00e0nh ph\u1ed1')[0]]
            if L:
                out[code] = sorted(set(out.get(code, [])) | {x['storeID'] for x in L})
        time.sleep(0.05)

    def nhom(jobs, n):
        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as ex:
            list(ex.map(one, jobs))

    luong = [threading.Thread(target=nhom, args=([(c, s, 2) for c, s in codes.items() if s == k], workers)) for k in ('tgdd', 'dmx')]
    luong.append(threading.Thread(target=nhom, args=([(c, 'tz', 16) for c in sorted(tz)], 4)))
    for x in luong:
        x.start()
    for x in luong:
        x.join()
    dc = '351 Nguy\u1ec5n H\u1eefu Th\u1ecd'
    me = [int(k) for k, v in stores.items() if dc in v[1] or dc in v[0]]
    ctz = sum(1 for L in out.values() if 10341 in L)
    print(f'[ton] xong: hoi {len(codes)} ma, {len(out)} ma con hang o Da Nang, {bad[2]} loi, 351 = {me}; quay TopZone: hoi {len(tz)} ma, con {ctz}, {bad[16]} loi')
    if bad[2] > max(60, len(codes) * 0.1) or not out:
        raise RuntimeError('qua nhieu loi, giu ton cu')
    return {'min': MIN_TON, 'bo': sorted(BO_TON), 'me': me, 'tz': int(bool(ctz) and bad[16] <= 60), 'tzx': tzx, 'tzq': sorted(c for c in tz if c not in out or 10341 not in out[c]), 'stores': stores, 'items': out}


def ghi_gon(thu_muc, homnay):
    """Lich su gon cho tool: hist/<ngay>-gon.json.gz = {site: {ma: [gia ban, gia goc, da ban]}}, nhe hon ban day du khoang 8 lan."""
    ten = set(os.listdir(thu_muc))
    for d in sorted({f[:10] for f in ten if f.endswith(('-tgdd.json.gz', '-dmx.json.gz'))}):
        ra = f'{d}-gon.json.gz'
        if d != homnay and ra in ten:
            continue
        g = {}
        for s in ('tgdd', 'dmx'):
            if f'{d}-{s}.json.gz' in ten:
                with gzip.open(os.path.join(thu_muc, f'{d}-{s}.json.gz'), 'rt', encoding='utf-8') as f:
                    g[s] = {w['i']: [w['p'], w['l'], w['sd']] for w in json.load(f)['items']}
        if len(g) == 2:
            with gzip.open(os.path.join(thu_muc, ra), 'wt', encoding='utf-8', compresslevel=9) as f:
                json.dump(g, f, separators=(',', ':'))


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
    def quet(site):
        try:
            return scan_site(site, a.limit)
        except Exception as e:  # noqa
            print(f'[{site}] LOI: {e}')

    ds = [a.only] if a.only else list(SITES)
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(ds)) as ex:
        kq = dict(zip(ds, ex.map(quet, ds)))
    for site, items in kq.items():
        old_p = os.path.join(a.out, site + '.json')
        ban = lambda L: sum(1 for w in L if w.get('ok'))  # noqa
        old_n = 0
        if os.path.exists(old_p):
            try:
                old_n = ban(json.load(open(old_p, encoding='utf-8')).get('items', []))
            except Exception:  # noqa
                pass
        if not items or (old_n and not a.limit and ban(items) < old_n * 0.5):
            print(f'[{site}] chi duoc {ban(items or [])} (truoc do {old_n}), giu du lieu cu')
            bad += site != 'tz'
            continue
        if site == 'tz':
            for w in items:
                w['g'] = NHOM_TZ.get(w['g'], w['g'])
        docs[site] = items
        doc = {'v': 1, 'site': site, 'at': now.isoformat(timespec='seconds'), 'date': today, 'province': PROVINCE, 'items': items}
        raw = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
        open(old_p, 'w', encoding='utf-8').write(raw)
        if site == 'tz':
            continue
        with gzip.open(os.path.join(a.out, 'hist', f'{today}-{site}.json.gz'), 'wt', encoding='utf-8', compresslevel=9) as f:
            f.write(raw)
    if 'tgdd' in docs and 'dmx' in docs and not a.limit:
        try:
            ton = scan_stock(docs)
            ton.update({'v': 1, 'date': today, 'at': now.isoformat(timespec='seconds')})
            json.dump(ton, open(os.path.join(a.out, 'ton-dn.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        except Exception as e:  # noqa
            print(f'[ton] LOI: {e}')
    try:
        ghi_gon(os.path.join(a.out, 'hist'), today)
    except Exception as e:  # noqa
        print(f'[gon] LOI: {e}')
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
