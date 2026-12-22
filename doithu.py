#!/usr/bin/env python3
"""Lay gia cong khai cua doi thu cellphones.com.vn roi ghep voi ma san pham cua minh.
Chi doc trang danh muc cong khai (robots.txt cho phep, khong dung duong dan co dau ?), doc cham, moi ngay mot lan.
Ket qua: data/cps.json {v,at,date,n,m:{ma13so:[gia,gia_goc,ten,duong_dan]}}
Chay:  python doithu.py             (doc cac trang trong data/cps-trang.txt roi ghep; qua 30 ngay thi tu doc lai du danh muc)
       python doithu.py --day-du    (doc het danh muc, chon lai cac trang can doc)
       python doithu.py --chi-doc   (chi doc, de chay song song voi scrape.py)
       python doithu.py --ghep      (chi ghep, dung lan doc gan nhat)
"""
import argparse, collections, concurrent.futures, datetime, gzip, json, os, re, sys, threading, time, unicodedata, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
TRANG = os.path.join(DATA, 'cps-trang.txt')
WEB = 'https://cellphones.com.vn/'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
VN = datetime.timezone(datetime.timedelta(hours=7))
LAY = re.compile(r'^(mobile|laptop|tablet|do-choi-cong-nghe|thiet-bi-am-thanh|man-hinh|may-tinh-de-ban|tivi|may-anh|flycam|nha-thong-minh|do-gia-dung|may-giat|may-lanh|tu-lanh|may-loc-nuoc|may-say-quan-ao|phu-kien/(apple|sac-dien-thoai|pin-sac-du-phong|chuot-ban-phim|camera|anker|baseus|ugreen|samsung|belkin|but-cam-ung|cap-sac))(/|\.html|$)')
BO = re.compile(r'hang-sap-ve|san-pham-moi|/tin-|build-pc|linh-kien|gia-re-hon')
CU = re.compile(r'\bcu\b|da kich hoat|tray xuoc|like new|cu dep|hang trung bay|chua kich hoat|xa hang', re.I)


def tai(url, tries=2, timeout=40):
    last = None
    for k in range(tries):
        try:
            rq = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip', 'Accept': 'text/html,application/xml'})
            with urllib.request.urlopen(rq, timeout=timeout) as r:
                b = r.read()
                return (gzip.decompress(b) if r.headers.get('Content-Encoding') == 'gzip' else b).decode('utf-8', 'replace')
        except Exception as e:  # noqa
            last = e
            if '404' in str(e):
                break
            time.sleep(2 * (k + 1))
    raise RuntimeError(str(last))


def danh_muc():
    U = set()
    for n in ('', '2', '3', '4'):
        U |= set(re.findall(r'<loc>https://cellphones\.com\.vn/([^<?]+)</loc>', tai(f'{WEB}sitemap/category-sitemap{n}.xml')))
    return sorted(u for u in U if LAY.search(u) and not BO.search(u))


_D = json.JSONDecoder()


def doc_trang(t):
    s = ''.join(json.loads('"' + m + '"') for m in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', t))
    out = []
    for m in re.finditer(r'\{"general":\{', s):
        try:
            o = _D.raw_decode(s, m.start())[0]
            g, f = o['general'], o.get('filterable') or {}
            p = int(f.get('special_price') or 0) or int(f.get('price') or 0)
            l = int(f.get('price') or p)
            if p < 300000 or f.get('stock_available_id') in (43, '43'):
                continue
            out.append({'i': g['product_id'], 'n': re.sub(r'\s+', ' ', g['name']).strip(), 'p': p, 'l': max(l, p), 'u': g.get('url_path') or '', 'b': str(g.get('manufacturer') or '')})
        except Exception:  # noqa
            continue
    return out


def doc(urls, workers=3, delay=0.4, gio=1500):
    items, trang, loi, t0, lock = {}, {}, [0], time.time(), threading.Lock()

    def one(u):
        if time.time() - t0 > gio or loi[0] > 40:
            return
        try:
            L = doc_trang(tai(WEB + u))
        except Exception as e:  # noqa
            with lock:
                loi[0] += 1
            return
        with lock:
            trang[u] = [x['i'] for x in L]
            for x in L:
                items[x['i']] = x
            if len(trang) % 50 == 0:
                print(f'  [cps] {len(trang)}/{len(urls)} trang, {len(items)} san pham, {loi[0]} loi, {time.time() - t0:.0f}s', flush=True)
        time.sleep(delay)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, urls))
    print(f'[cps] xong: {len(trang)} trang, {len(items)} san pham, {loi[0]} loi, {time.time() - t0:.0f}s')
    return items, trang


def chon_trang(trang):
    """Chon it trang nhat ma van thay du san pham."""
    con, chon = set(i for L in trang.values() for i in L), []
    P = {u: set(L) for u, L in trang.items()}
    while con:
        u = max(P, key=lambda k: len(P[k] & con))
        if not P[u] & con:
            break
        chon.append(u)
        con -= P.pop(u)
    return chon


# ---------- ghep ten ----------
def kd(s):
    s = unicodedata.normalize('NFD', str(s).lower().replace('\u0111', 'd'))
    return ''.join(c for c in s if unicodedata.category(c) != 'Mn')


DONVI = re.compile(r'^\d+([.,]\d+)?(gb|tb|w|kw|mah|hz|mm|cm|inch|in|k|l|lit|kg|mp|m|v|btu|nits|ms|g|hp|p|core|cpu|gpu|nm|db|wh)$|^(\d+x\d+)$')
THUA = set('''dien thoai may tinh bang laptop dong ho thong minh tai nghe loa bluetooth khong day true wireless tws chinh hang vn a apple viet nam
man hinh gaming the thao vien day nhua cao su silicone soi thep nhom tivi smart google tv hop bo cho va the he moi phien ban inch full hd fhd qhd uhd
chup nhet trong open ear co mic type c cong usb imei ban quoc te hang mau new kem keo hdmi ips va oled qled van phong cap danh'''.split())
MAU = set('den trang xanh hong tim vang xam bac cam do titan be kem nau reu ngoc duong la'.split())


def tu(s):
    s = kd(s)
    s = re.sub(r'(\d+)\s*(gb|tb|mm|inch|hz|w|mah)\b', r'\1\2', s)
    s = re.sub(r'\bwi-?fi\b', 'wifi', s)
    s = re.sub(r'(?<=\w)\+(?!\w)', ' plus', s)
    s = re.sub(r'\breno\s*(\d+)\s*f\b', r'reno\1f', s)
    return [x for x in re.split(r'[^a-z0-9+.]+', s) if x and x != '.']


CHIP = re.compile(r'^(rtx|gtx|rx|i|r|n|x)?\d{3,5}[a-z]{0,2}$|^\d{4}(mah|w|btu)$|^[a-z]{3,}\d{1,2}[a-z]?$')


def ma_may(T):
    """Ma may dang chu + so (83Y9005TVN, UA55M8XHA...), it nhat 6 ky tu, khong tinh ten chip."""
    return {x.replace('.', '') for x in T if len(x) >= 6 and re.search(r'[a-z]', x) and re.search(r'\d', x) and not DONVI.match(x) and not CHIP.match(x)}


def lien(s):
    return re.sub(r'[^a-z0-9]', '', kd(s))


def cung_ma(minh, ho, m):
    """Cung dong may m; con phai cung cau hinh: moi ma trong ten cua ho deu co trong ten cua minh."""
    if bool(re.search(r'-\s*2y\b', minh, re.I)) != bool(re.search(r'-\s*2y\b', ho, re.I)):
        return False  # ban bao hanh 2 nam gia khac han
    A = lien(minh)
    P = [x for x in re.findall(r'\(([^()]*)\)', minh) if len(lien(x)) >= 5 and re.search(r'\d', x) and re.fullmatch(r'[A-Za-z0-9./#-]+', x) and not re.fullmatch(r'[\d./]+(gb|tb|mm|w|v|inch)', x, re.I)]
    H = [lien(x) for x in re.split(r'[\s()/|]+', ho) if re.search(r'\d', x) and re.search(r'[A-Za-z]', x)]
    H = [x for x in H if len(x) >= 5 and not DONVI.match(x) and not CHIP.match(x)]
    if P:
        q = lien(P[-1])
        duoi = lien(re.split(r'-', P[-1])[-1])
        co = lambda z: re.search('(?<![a-z0-9])' + '[^a-z0-9]*'.join(z) + '(?![a-z0-9])', kd(ho))  # noqa
        return co(q) or (len(duoi) >= 8 and co(duoi)) or any(len(x) >= 10 and x in A for x in H)
    return all(x in A or any(len(y) >= 7 and x.startswith(y) for y in ma_may(tu(minh))) for x in H)


def khoa(n):
    """Khoa ghep cho tung loai hang; None neu khong chac."""
    k = kd(n)
    k = re.sub(r'(\d+)\s*(gb|tb|mm|inch)\b', r'\1\2', k)
    gb = re.findall(r'\b(\d+)(gb|tb)\b', k)
    so = tuple(sorted(int(a) * (1024 if b == 'tb' else 1) for a, b in gb))
    if 'macbook' in k:
        fam = re.search(r'\b(air|pro|neo)\b', k)
        chip = re.search(r'\b(m\d+|a\d+)(\s+(pro|max|ultra))?\b', k.replace('macbook pro', 'macbook'))
        sz = re.search(r'\b(1[3-6])(?:[.,]\d)?\s*(?:inch|")', k) or re.search(r'\b(1[3-6])(?:[.,]\d)?\b(?!\s*(?:cpu|gpu|core|gb|nhan))', k)
        if fam and chip and sz and len(so) >= 2:
            gpu = re.search(r'(\d+)\s*(?:core\s*)?gpu|gpu\s*(\d+)|(\d+)-core gpu', k)
            return ('mac', fam[1], chip[0].strip(), sz[1], so, 'nano' if 'nano' in k else ''), (gpu and next(x for x in gpu.groups() if x))
        return None
    if 'apple watch' in k:
        ln = re.search(r'\b(se\s*\d*|series\s*\d+|s\d+|ultra\s*\d*)\b', k)
        mm = re.search(r'\b(\d\d)mm\b', k)
        if ln and mm:
            line = re.sub(r'\s+', '', ln[1]).replace('series', 's')
            if 'hermes' in k or 'nike' in k:
                return None
            cell = 'cell' if re.search(r'cellular|lte|4g|5g', k) else 'gps'
            mat = 'titan' if 'titan' in k else 'gom' if re.search(r'ceramic|\bgom\b', k) else 'thep' if 'thep' in k and 'day thep' not in k else 'nhom'
            if line.startswith('ultra'):
                cell, mat = '', ''
            day = 'milan' if 'milan' in k else 'thep' if 'day thep' in k else ''
            return ('aw', line, mm[1], cell, mat, day), None
        return None
    T = [x for x in tu(n) if x not in THUA and x not in MAU]
    if 'redmi' in T or 'poco' in T:
        T = [x for x in T if x != 'xiaomi']
    T = [x for x in T if not re.fullmatch(r'20[12]\d', x)]
    if not T:
        return None
    return ('t',) + tuple(sorted(set(T))), None


def ghep(minh, cps):
    """minh: [{'c','n','b','p','g'}], cps: {id: item} -> {ma: item}"""
    C = [x for x in cps.values() if not CU.search(kd(x['n'])) and 'cu-' != x['u'][:3]]
    theo_ma, theo_khoa = collections.defaultdict(list), collections.defaultdict(list)
    for x in C:
        T = tu(x['n'])
        x['_t'] = set(T)
        for m in ma_may(T):
            theo_ma[m].append(x)
        h = khoa(x['n'])
        if h:
            theo_khoa[h[0]].append((h[1], x))
    out, ly = {}, collections.Counter()
    CM = {h[0] for h in (khoa(w['n']) for w in minh) if h}
    for w in minh:
        T = tu(w['n'])
        br = tu(w.get('b') or '')
        ung, cach = [], ''
        for m in sorted(ma_may(T), key=len, reverse=True):
            L = [x for x in theo_ma.get(m, []) if not br or br[0] in ('macbook', 'iphone') or br[0] in x['_t'] or any(b in x['_t'] for b in br)]
            L = [x for x in L if cung_ma(w['n'], x['n'], m)]
            if L:
                ung, cach = L, 'ma'
                break
        if not ung:
            h = khoa(w['n'])
            if h:
                L = theo_khoa.get(h[0], [])
                if h[1]:
                    L = [z for z in L if not z[0] or z[0] == h[1]] or []
                ung, cach = [z[1] for z in L], h[0][0]
                if not ung and h[0][0] == 't':
                    a = set(h[0][1:])
                    gb = sorted((x for x in a if re.fullmatch(r'\d+(gb|tb)', x)), key=lambda x: int(x[:-2]) * (1024 if x[-2:] == 'tb' else 1))
                    bot = a - {gb[0]} if len(gb) == 2 else None
                    k4, k5 = a - {'5g', '4g'}, (a - {'4g'}) | {'5g'}
                    hai = sum(('t',) + tuple(sorted(z)) in CM for z in (k4, k4 | {'4g'}, k5)) > 1  # minh ban ca ban 4G va 5G: khong duoc doi
                    for bien in ([k4, a | {'4g'}] if '5g' not in a else []) + ([] if hai else [k4, k5]) + [bot]:
                        if bien and bien != a:
                            L = theo_khoa.get(('t',) + tuple(sorted(bien)), [])
                            if L:
                                ung, cach = [z[1] for z in L], 't~'
                                break
        ung = [x for x in ung if .62 <= x['p'] / max(w['p'], 1) <= 1.6]
        if not ung:
            continue
        gia = {x['p'] for x in ung}
        if len(gia) > 1 and max(gia) / min(gia) > 1.12:
            ly['mo ho'] += 1
            continue
        x = min(ung, key=lambda z: z['p'])
        out[w['c']] = x
        ly[cach] += 1
    print('[cps] ghep:', dict(ly), '->', len(out), 'ma')
    return out


def cua_minh():
    M = {}
    for s in ('tz', 'tgdd', 'dmx'):
        p = os.path.join(DATA, s + '.json')
        if os.path.exists(p):
            for w in json.load(open(p, encoding='utf-8'))['items']:
                if w['c'] and w['ok'] and w['p'] >= 500000 and w['g'] != '\u0110\u1ed3ng h\u1ed3 th\u1eddi trang':
                    M.setdefault(w['c'], w)
    return list(M.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--day-du', action='store_true')
    ap.add_argument('--ghep', action='store_true')
    ap.add_argument('--chi-doc', action='store_true')
    ap.add_argument('--tam', default=os.path.join(HERE, '.cps-tam.json'))
    a = ap.parse_args()
    now = datetime.datetime.now(VN)
    if a.ghep:
        if time.time() - os.path.getmtime(a.tam) > 20 * 3600:
            print('[cps] lan doc cu qua 20 gio, giu du lieu cu')
            return 1
        items = {x['i']: x for x in json.load(open(a.tam, encoding='utf-8'))}
    else:
        if a.day_du or not os.path.exists(TRANG) or time.time() - os.path.getmtime(TRANG) > 30 * 86400:
            urls = danh_muc()
            print(f'[cps] doc het {len(urls)} danh muc')
            items, trang = doc(urls)
            if len(trang) > len(urls) * .8:
                ch = chon_trang(trang)
                open(TRANG, 'w', encoding='utf-8').write('\n'.join(ch) + '\n')
                print(f'[cps] chon {len(ch)} trang')
        else:
            items, _ = doc([x.strip() for x in open(TRANG, encoding='utf-8') if x.strip()])
        if len(items) < 300:
            print(f'[cps] LOI: chi doc duoc {len(items)} san pham, giu du lieu cu')
            return 1
        json.dump(list(items.values()), open(a.tam, 'w', encoding='utf-8'), ensure_ascii=False)
        if a.chi_doc:
            return 0
    out = os.path.join(DATA, 'cps.json')
    m = ghep(cua_minh(), items)
    cu = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else None
    if cu and len(m) < len(cu['m']) * .5:
        print(f'[cps] chi ghep duoc {len(m)} (truoc do {len(cu["m"])}), giu du lieu cu')
        return 1
    json.dump({'v': 1, 'at': now.isoformat(timespec='seconds'), 'date': now.strftime('%Y-%m-%d'), 'n': len(items),
               'm': {c: [x['p'], x['l'], x['n'], x['u']] for c, x in m.items()}}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
