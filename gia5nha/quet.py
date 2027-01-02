#!/usr/bin/env python3
"""Gia 5 nha: quet gia + ton Da Nang cua TopZone, TGDD, CellphoneS, FPT Shop, Viettel Store.
Doc lap, chi dung thu vien co san cua Python.
  python quet.py            quet day du (danh muc -> ghep mon -> ton Da Nang -> anh)
  python quet.py --ghep     khong tai lai danh muc, dung lan tai gan nhat (de thu luat ghep)
Ket qua: du-lieu/du-lieu.js (trang Gia-5-Nha.html doc file nay) va du-lieu/anh/*.js
"""
import argparse, base64, collections, concurrent.futures as cf, datetime, gzip, hashlib, html, json, os, re, statistics, sys, threading, time, unicodedata, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'du-lieu')
TAM = os.path.join(DATA, 'danh-muc.json.gz')
VN = datetime.timezone(datetime.timedelta(hours=7))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
TINH = {'mwg': 1020, 'cps': 15, 'fpt': '48'}  # Da Nang theo ma cua tung web
NHA = ['tz', 'tgdd', 'cps', 'fpt', 'vt']
WEB = {'tz': 'https://www.topzone.vn/', 'tgdd': 'https://www.thegioididong.com/', 'cps': 'https://cellphones.com.vn/', 'fpt': 'https://fptshop.com.vn/', 'vt': 'https://viettelstore.vn/', 'dmx': 'https://www.dienmayxanh.com/'}
API = {'tgdd': 'https://api.thegioididong.com/gw/bus-tgdd-tmdt/api', 'tz': 'https://api.topzone.vn/gw/bus-topzone-tmdt/api'}
GIA_MIN = 100000
CHO_LAI = 40  # giay cho truoc khi quet lai mot web bi loi
CAM = {}  # nha -> ly do bi tu choi: gap 401/403/429 thi dung hoi web do, khong co thu tiep


class TuChoi(Exception):
    pass


def http(nha, url, body=None, form=None, hdr=None, tries=3, timeout=30):
    if nha in CAM:
        raise TuChoi(CAM[nha])
    h = {'User-Agent': UA, 'Accept-Encoding': 'gzip', 'Origin': WEB[nha][:-1], 'Referer': WEB[nha]}
    data = None
    if body is not None:
        data, h['Content-Type'] = json.dumps(body).encode(), 'application/json'
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
    h.update(hdr or {})
    last = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout) as r:
                b = r.read()
                return (gzip.decompress(b) if r.headers.get('Content-Encoding') == 'gzip' else b).decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 429 and k < tries - 1:  # hoi nhanh qua: nghi dung nhu web yeu cau roi hoi lai
                cho = str(e.headers.get('Retry-After') or '')
                time.sleep(min(int(cho) if cho.isdigit() else 15 * (k + 1), 90))
                last = e
                continue
            if e.code in (401, 403, 429):
                CAM[nha] = f'web từ chối (mã {e.code})'
                raise TuChoi(CAM[nha])
            last = e
            if e.code < 500:
                break
        except Exception as e:  # noqa
            last = e
        time.sleep(1.5 * (k + 1))
    raise RuntimeError(str(last))


# ---------------------------------------------------------------- danh muc
# Dong ho thoi trang khong lay: 4 nha kia gan nhu khong ban nen khong co gi de so.
MWG = {
    'tgdd': {'TB': ['may-tinh-bang'], 'MB': ['laptop-apple-macbook'], 'DT': ['dtdd'], 'DH': ['dong-ho-thong-minh'],
             'PK': ['phu-kien', 'sac-dtdd', 'sac-cap', 'tai-nghe', 'loa', 'chuot-may-tinh', 'ban-phim', 'the-nho', 'usb', 'camera', 'camera-hanh-trinh', 'flycam']},
    'tz': {'TB': ['ipad'], 'MB': ['mac'], 'DT': ['iphone'], 'DH': ['apple-watch'],
           'PK': ['phu-kien', 'am-thanh', 'tai-nghe', 'loa', 'adapter-sac', 'sac-du-phong', 'airtag', 'phim-but', 'camera-hanh-trinh-hanh-dong', 'flycam']},
}
# iPad (TB) va MacBook (MB): chi lay may cua Apple. Viettel Store khong ban MacBook tren web.
CHI = {'TB': re.compile(r'^\s*(apple )?ipad\b', re.I), 'MB': re.compile(r'^\s*(apple )?macbook\b', re.I)}
NHOM_MWG = {'Máy tính bảng': 'TB', 'iPad': 'TB', 'Laptop': 'MB', 'MacBook': 'MB', 'Mac': 'MB'}
BO_NHOM = re.compile(r'ốp|miếng dán|balo|túi|phần mềm|laptop|máy tính|máy in|mực in|tivi|đèn|quạt|kính|máy chiếu|ghế|khung treo|giá treo|dây đồng hồ|đồng hồ thời trang|dây/ốp|bảo vệ|máy lọc|thiết bị mạng', re.I)
# phu kien FPT chia muc nho vi web chi cho lat toi mon thu 1000 moi muc
FPT = [('TB', 'may-tinh-bang/apple-ipad'), ('MB', 'may-tinh-xach-tay/apple-macbook'), ('DT', 'dien-thoai'), ('DH', 'smartwatch')] + [('PK', 'phu-kien/' + x) for x in ('sac-cap', 'sac-du-phong', 'tai-nghe', 'loa', 'chuot', 'ban-phim', 'the-nho', 'usb', 'o-cung-di-dong', 'micro', 'gimbal', 'webcam', 'thiet-bi-dinh-vi', 'gaming-gear', 'kinh-thong-minh', 'but-cam-ung')] + [('PK', 'camera')]
CPS = {'TB': ['4'], 'MB': ['380'], 'DT': ['3'], 'DH': ['610'], 'PK': ['30', '220']}
VT = {'TB': '010003', 'DT': '010001', 'DH': '010005023', 'PK': '010005'}


def gia_web(pps):
    """Muc gia web dang hien: chuong trinh online dang chay, khong co thi gia thuong."""
    luc = datetime.datetime.now(VN).strftime('%Y-%m-%dT%H:%M:%S')
    for x in pps[1:]:
        q = x.get('stockQuantity') or {}
        if q.get('maxQuantity') and q.get('counter', 0) >= q['maxQuantity']:
            continue  # da chay suat: web quay ve gia thuong
        if x.get('isCanBuy') and (x.get('startDate') or '') <= luc <= (x.get('endDate') or '9'):
            return x
    return pps[0]


def _tien(t):
    return [int(re.sub(r'\D', '', a)) for a in re.findall(r'(\d[\d.,]*\d)\s*(?:đ|₫|vnđ)', t, re.I)]


def mot_qua(l):
    """Mot dong qua cua web -> (hang, gia tri, chu ngan, chu day du); None neu la phieu nho duoi 100.000d (Hung chot 29/12/2026)."""
    day = html.unescape(re.sub(r'<[^>]*>', ' ', l.get('displayName') or l.get('name') or ''))
    day = re.sub(r'\(\s*Xem chi tiết[^)]*\)', '', day, flags=re.I)
    day = re.sub(r'\s+', ' ', day).strip(' .-')
    if not day:
        return None
    v = int(l.get('toValue') or 0)
    gon = re.sub(r'\s*\([^)]*\)', '', day)
    phieu = re.match(r'(tặng\s+)?(phiếu mua hàng|pmh|voucher|phiếu)\b', gon, re.I)
    if phieu or re.match(r'giảm (giá|ngay|thêm)', gon, re.I):
        x = re.sub(r'(cho|áp dụng)?\s*(đơn hàng|đơn|hóa đơn)?\s*từ\s*\d[\d.,]*\s*(đ|₫|k|tr|triệu)\S*(\s*trở lên)?', '', gon, flags=re.I)
        t = _tien(x)
        v = max(t) if t else v
        if v < 100000:
            return None
        so = f'{v:,}đ'.replace(',', '.')
        if not phieu:
            return 2, v, 'giảm ' + so, day
        if '%' in x:
            return 4, v, day, day
        mua = re.sub(r'^.*?(phiếu mua hàng|pmh|voucher|phiếu)\b', '', x, flags=re.I)
        mua = re.sub(r'(trị giá)?\s*\d[\d.,]*\s*(đ|₫|vnđ)', '', mua, flags=re.I)
        mua = re.sub(r'^\s*(áp dụng|để|cho)?\s*(mua)?\s*(đơn hàng)?\s*', '', mua, flags=re.I).strip(' .,-')
        return (2 if l.get('toValue') else 3), v, 'phiếu ' + so + (' mua ' + mua if mua else ''), day
    day = re.sub(r'\s*\+?\s*Xem chi tiết.*$', '', day, flags=re.I)
    gon = re.sub(r'\s*\+?\s*Xem chi tiết.*$', '', gon, flags=re.I)
    ngan = re.sub(r'^(tặng|quà tặng)\s+(?!thêm)', '', re.sub(r'_.*$', '', gon), flags=re.I).strip()
    return (0 if v else 1), v, ngan, day


def qua_tang(x):
    """Qua dang tang kem dung muc gia x tren web TGDD, TopZone: [[chu ngan, chu day du], ...], qua that truoc, phieu sau."""
    R = []
    for g in (x.get('promotions') or {}).get('giftPromotions') or []:
        L = [q for q in map(mot_qua, g.get('lstGift') or []) if q]
        if not L:
            continue
        if g.get('type') == 4 and len(g['lstGift']) > 1:  # chon 1 trong cac qua
            if len(L) < len(g['lstGift']):
                continue
            q = max(L, key=lambda q: q[1])
            ten = list(dict.fromkeys(re.sub(r'\s+(đen|trắng|cam|xanh|xám|bạc|hồng|đỏ|vàng|tím|be|nâu)(\s+(dương|lá|đậm|nhạt|đen))?$', '', q[2], flags=re.I) for q in L))
            R.append((0, q[1], ' hoặc '.join(ten), 'Chọn 1: ' + ' HOẶC '.join(q[3] for q in L)))
        else:
            R += L
    R.sort(key=lambda q: (q[0], -q[1]))
    ra, thay = [], set()
    for q in R:
        if q[2] not in thay:
            thay.add(q[2])
            ra.append([q[2][:160], q[3][:260]])
    return ra[:5]


def mot_phieu(l):
    """Mot phieu mua hang (PMH) tren web -> [so tien, phan tram, mua gi, dieu kien]; None neu khong phai phieu. Tab PMH, Hung yeu cau 30/12/2026."""
    day = html.unescape(re.sub(r'<[^>]*>', ' ', l.get('displayName') or l.get('name') or ''))
    day = re.sub(r'\s+', ' ', re.sub(r'\(\s*Xem chi tiết[^)]*\)?', '', day, flags=re.I)).strip(' .-')
    if not re.match(r'(tặng\s+)?(phiếu|pmh|voucher)\b', day, re.I):
        return None
    dk = [x.strip() for x in re.findall(r'\(([^)]*)\)', day)]
    t = re.sub(r'\s*\([^)]*\)', '', day)
    # cau web de hieu nham la tru may tu 5 trieu; Hung chot 30/12/2026 la chi mua duoc may tu 5 trieu
    dk = [re.sub(r'^trừ Apple, sản phẩm có giá từ 5\s*tr(iệu)? trở lên$', 'trừ Apple; chỉ áp dụng sản phẩm có giá từ 5 triệu trở lên', x, flags=re.I) for x in dk]
    k = re.search(r'((áp dụng\s*)?(cho\s*)?(đơn hàng|hóa đơn)\s*)?từ\s*\d[\d.,]*\s*(triệu|tr|đ|₫|k)(\s*trở lên)?', t, re.I)
    if k:
        dk.append(k[0].strip())
        t = t.replace(k[0], '')
    pt = re.search(r'(\d+)\s*%', t)
    v = max(_tien(t) or [0]) or int(l.get('toValue') or 0)
    t = re.sub(r'^(tặng\s+)?(phiếu mua hàng|pmh|voucher|phiếu)\b', '', t, flags=re.I)
    t = re.sub(r'(trị giá)?\s*(giảm)?\s*\d+\s*%(\s*tối đa)?|(trị giá)?\s*\d[\d.,]*\s*(đ|₫|vnđ)', ' ', t, flags=re.I)
    t = re.sub(r'\s+', ' ', t).strip(' .,-')
    t = re.sub(r'^((áp dụng|để|cho|mua|trị giá)\s+)+', '', t, flags=re.I).strip(' .,-')
    if not v and not pt:
        return None
    return [v, int(pt[1]) if pt else 0, t[:140] if re.match('i[A-Z]', t) else t[:1].upper() + t[1:140], '; '.join(dk)[:200]]


def phieu_tat(x):
    """Tat ca phieu cua muc gia x: [so tien, %, mua gi, dieu kien, tien giam phai bo neu chon phieu (0 = tang them), ngay cuoi cua khuyen mai]."""
    ra = []
    for g in (x.get('promotions') or {}).get('giftPromotions') or []:
        L = g.get('lstGift') or []
        chon, h = g.get('type') == 4 and len(L) > 1, g.get('promotionEndDate')
        han = datetime.datetime.fromtimestamp(h / 1000, VN).date().isoformat() if isinstance(h, (int, float)) and h > 0 else ''
        giam = max([int(l.get('discountValue') or 0) or max(_tien(re.sub(r'<[^>]*>', ' ', l.get('displayName') or '')) or [0]) for l in L if l.get('giftType') == 1] or [0]) if chon else 0
        for q in map(mot_phieu, L):
            if q and (not chon or giam) and q + [giam, han] not in ra:
                ra.append(q + [giam, han])
    return sorted(ra, key=lambda q: -q[0])


# Phieu dung mua duoc mon nao (Hung yeu cau 30/12/2026). Web chi ghi mot cau mo ta, khong co danh sach, nen noi theo ten mon.
# (mau chu trong phan "mua gi", loai hang, ten phai co, ten khong duoc co, ghi chu)
PH_MON = [
    (r'^ipad$', 'TB', r'^ipad', '', ''),
    (r'^apple watch se', 'DH', r'apple watch se\b', '', ''),
    (r'^apple watch', 'DH', r'apple watch.*(series 1[01]\b|\bs1[01]\b|ultra 3)', '', ''),
    (r'^macbook neo', 'MB', r'macbook neo', '', ''),
    (r'^macbook air', 'MB', r'macbook (air|pro)', '', 'Tool không theo dõi giá iMac'),
    (r'^airpods', 'PK', r'^(tai nghe )?(bluetooth )?airpods', '', ''),
    (r'^iphone duo', 'DT', r'^iphone (duo|18|17)\b', '', 'iPhone 17e chưa rõ có thuộc 17 series không, hỏi lại trước khi báo khách'),
    (r'^ban phim ipad', 'PK', r'(ban phim|keyboard|folio).*ipad', '', ''),
    (r'^chuot, ban phim apple', 'PK', r'(chuot|ban phim|magic mouse|magic keyboard).*', r'ipad', ''),
    (r'^apple pencil', 'PK', r'apple pencil', '', ''),
    (r'^oppo watch 5', 'DH', r'oppo watch 5\b', '', ''),
    (r'^tai nghe oppo enco clip', 'PK', r'oppo enco clip ?2', '', ''),
    (r'^tai nghe oppo', 'PK', r'tai nghe.*oppo', r'clip ?2', ''),
    (r'bubble oppo', 'PK', r'bubble oppo', '', ''),
    (r'^xiaomi watch s5', 'DH', r'xiaomi watch s5\b', '', ''),
    (r'redmi watch 6', 'DH', r'redmi watch 6\b', r'lite|active', 'Bản Lite, Active chưa rõ có áp dụng không'),
    (r'redmi buds 8', 'PK', r'redmi buds 8\b', '', ''),
    (r'loa bluetooth xiaomi', 'PK', r'loa bluetooth.*xiaomi', r'pocket|essential', ''),
    (r'realme buds t200', 'PK', r'realme buds t200\b|techlife buds', r't200 (lite|x)', ''),
    (r'^realme watch 5', 'DH', r'realme watch 5\b', '', ''),
    (r'the nho sandisk', 'PK', r'^the nho.*sandisk', '', ''),
    (r'the nho kioxia', 'PK', r'^the nho.*kioxia.*64 ?gb.*u1\b', '', ''),
    (r'the nho hiksemi', 'PK', r'^the nho.*hiksemi.*64 ?gb', '', ''),
    (r'^the nho', 'PK', r'^the nho', '', ''),
    (r'camera trong nha ezviz', 'PK', r'camera.*ezviz', r'ngoai troi', ''),
    (r'tiandy tc-c32qn', 'PK', r'tiandy.*c3[24]qn', '', ''),
    (r'bang ve kidcare', 'PK', r'bang ve.*kidcare|kidcare.*bang ve', '', ''),
]
# khong co trong danh muc cua tool: chi dan toi trang web
PH_WEB = [(r'\bsim\b', 'sim-so-dep'), (r'may in', 'may-in'), (r'op lung|mieng dan', 'phu-kien'), (r'balo|tui chong', 'tui-chong-soc'), (r'^tablet', 'may-tinh-bang')]


def tablet_khac():
    """May tinh bang khong phai Apple (danh muc chinh chi giu iPad), cho phieu "Tablet, May doc sach"."""
    ra = {}
    for page in range(6):
        j = json.loads(http('tgdd', API['tgdd'] + '/Cate/GetproductCateV2', {'pageIndex': page, 'pageSize': 100, 'provinceId': TINH['mwg'], 'urlCate': 'may-tinh-bang', 'cateId': '', 'filters': [{'filterId': 1, 'filterTypeId': 6, 'sortName': 'FEATURED_PRODUCTS', 'url': ''}]}))
        P = ((j or {}).get('data') or {}).get('products') or []
        moi = 0
        for p in P:
            c, pps = p.get('productPEId'), p.get('productPrices') or []
            if not c or not pps or c in ra or p.get('hiddenPrice') or (p.get('cateName') or '') != 'Máy tính bảng' or re.match(r'\s*(apple )?ipad', p.get('name') or '', re.I):
                continue
            x, moi = gia_web(pps), moi + 1
            if x.get('price'):
                ra[c] = {'n': p['name'].strip(), 'p': int(x['price']), 'l': int(x.get('sysPrice') or x['price']), 'u': WEB['tgdd'] + (p.get('url') or ''), 'ma': [c], 'ok': int(bool(x.get('isCanBuy'))), 'L': 'TB'}
        if not moi:
            break
    return list(ra.values())


def noi_phieu(mon, dm):
    """-> {"mua gi|dieu kien": {'r': [loai hang], 'k': 1 neu tru Apple, Beats} | {'m': [[ten, gia, link, nha, con]], 'g': ghi chu} | {'w': link}}"""
    K, ton, ra = {}, {}, {}
    for m in mon:
        for n in ('tgdd', 'tz'):
            w = m['of'].get(n) or {}
            if w.get('st') in (0, 1):
                ton[n, w['n']] = w
            for q in w.get('ph') or []:
                K.setdefault(q[2] + '|' + q[3], (kd(q[2]).strip(), kd(q[3])))
    # cung ten = cac mau cua mot mon
    nhom = collections.defaultdict(list)
    for n in ('tgdd', 'tz'):
        for w in dm.get(n) or []:
            nhom[n, w['L'], w['n']].append(w)
    can, hoi = {}, {}
    for k, (mua, dk) in K.items():
        rong = [l for l, t in (('DT', 'smartphone'), ('TB', 'tablet'), ('DH', 'dong ho'), ('PK', 'phu kien')) if t in mua]
        if 'PK' in rong:
            ra[k] = {'r': rong, 'k': int('apple' in dk)}
            continue
        if mua.startswith('tablet'):
            try:
                T = collections.defaultdict(list)
                for w in tablet_khac():
                    if w['p'] >= 5000000:  # Hung chot 30/12/2026: phieu mua duoc may tu 5 trieu tro len
                        T['tgdd', 'TB', w['n']].append(w)
                can[k] = (list(T), '')
                nhom.update(T)
                hoi.update(T)
                continue
            except Exception as e:  # noqa  khong lay duoc thi chi dan toi web
                print('Tablet:', str(e)[:80])
        r = next((r for r in PH_MON if re.search(r[0], mua)), None)
        if r:
            D = [g for g in nhom if g[1] == r[1] and re.search(r[2], kd(g[2]).strip()) and not (r[3] and re.search(r[3], kd(g[2])))]
            if 'chuot, ban phim apple' in mua:
                D = [g for g in D if 'apple' in kd(g[2]) or 'apple' in kd(nhom[g][0].get('b') or '')]
            can[k] = (D, r[4])
            hoi.update({g: nhom[g] for g in D})
        else:
            u = next((u for a, u in PH_WEB if re.search(a, mua)), '')
            ra[k] = {'w': WEB['tgdd'].rstrip('/') + '/' + u if u else ''}

    def mot(g):
        w = ton.get((g[0], g[2]))
        if w:
            return g, [g[2], w['p'], w['u'], g[0], w['st']]
        V = sorted((dict(v) for v in hoi[g]), key=lambda v: v['p'])
        w = {**V[0], 'phu': V[1:]}
        if any(v['ok'] for v in V):
            hoi_ton(g[0], w)
        else:
            w['st'] = 0
        return g, [g[2], w['p'], w['u'], g[0], w.get('st', -1)]
    with cf.ThreadPoolExecutor(6) as ex:
        kq = dict(ex.map(mot, hoi))
    for k, (D, ghi) in can.items():
        G = {}  # TGDD, TopZone cung ten, cung gia, cung tinh trang thi mot dong
        for x in (kq[g] for g in D):
            t = G.setdefault((re.sub(r'[^a-z0-9]', '', kd(x[0])), x[1], x[4]), [*x[:3], [], x[4]])
            t[3].append(x[3])
        ra[k] = {'m': sorted(G.values(), key=lambda x: (x[4] != 1, x[1])), **({'g': ghi} if ghi else {})}
    print('[phiếu]', len(K), 'loại,', len(hoi), 'món cụ thể,', sum(x[4] == 1 for x in kq.values()), 'còn hàng')
    return ra


def giam_chua_tru(x):
    """"Chon 1: giam tien HOAC qua": gan nhu mon nao web cung tru san vao gia. Chi tra ve so tien khi chac chan web CHUA tru
    (khong chon san, va phan giam so voi niem yet da do khuyen mai khac tao ra het) de tool tru not (Hung chot 29/12/2026)."""
    khac = sum(y.get('discountValue') or 0 for y in x.get('listPromotion') or [])
    if abs((x.get('sysPrice') or 0) - x['price'] - khac) > 10000:
        return 0
    return max([int(l.get('discountValue') or 0) for g in (x.get('promotions') or {}).get('giftPromotions') or [] if g.get('type') == 4
                for l in g.get('lstGift') or [] if l.get('giftType') == 1 and not l.get('isSelected')] or [0])


def ma_giam(h):
    """Ma dan vao gio hang tren trang mon, vi du KILBURN.400 (Hung yeu cau 30/12/2026): [(ma, anh banner, cac ma hang web ghi ap dung)]."""
    ra = []
    for b in re.findall(r'\{"bannerId":\d+,"link":"\[([A-Za-z0-9._-]{3,40})\]".*?(?=\{"bannerId"|\}\])', h):
        k = re.search(r'\{"bannerId":\d+,"link":"\[' + re.escape(b) + r'\]","pathUrl":"([^"]*)".*?"description":"([^"]*)"', h)
        if k and not b.upper().startswith('B2S'):  # B2S = HS-SV, da co muc rieng
            ra.append((b.upper(), k[1], {x.strip() for x in k[2].split(',')}))
    return ra


# Muc giam that doc tren hinh, khi so o duoi ma la ten mon chu khong phai so tien (Heston 60, Heston Sub 200)
MA_HINH = {'HESTON.60': (1100000, 0), 'HESTONSUB.200': (700000, 0)}


def muc_giam(ma, ten=()):
    """So tien nam sau dau cham cuoi: KILBURN.400 = 400.000d, CAMC220.100K = 100.000d, PKCN.5 = 5%. Khong ro thi (0, 0)."""
    if ma in MA_HINH:
        return MA_HINH[ma]
    k = re.search(r'\.(\d{1,4})(K|TR|TRIEU)?$', ma)
    if not k:
        return 0, 0
    n = int(k[1])
    if not k[2] and any(re.search(r'(?<!\d)' + k[1] + r'(?!\d)', t) for t in ten):  # so trung voi ten mon: khong doan
        return 0, 0
    if k[2] in ('TR', 'TRIEU'):
        return n * 1000000, 0
    return (n * 1000, 0) if k[2] or n >= 50 else (0, n) if n <= 30 else (0, 0)


def gom_ma(mon):
    """Danh sach ma tu nhan w['pm'] cua tung mon. Web hay ghi du ma hang (ma camera C220 gan ca 71 mau) nen co mon trung ten voi ma thi chi nhan mon do."""
    M = {}
    for m in mon:
        for n in ('tgdd', 'tz'):
            for ma, anh in (m['of'].get(n) or {}).get('pm') or []:
                g = M.setdefault(ma, {'ma': ma, 'anh': anh, 'mon': []})
                than = re.sub(r'[^a-z0-9]', '', kd(ma.rsplit('.', 1)[0]))
                g['mon'].append([m['id'], n, int(any(len(t) > 3 and t in than for t in re.findall(r'[a-z0-9]+', kd(m['n']))))])
    ten = {m['id']: m['n'] for m in mon}
    for g in M.values():
        g['g'], g['pt'] = muc_giam(g['ma'], [ten[x[0]] for x in g['mon'] if x[2]])
        if not any(x[2] for x in g['mon']):
            for x in g['mon']:
                x[2] = 1
    return sorted(M.values(), key=lambda g: g['ma'])


DMGIA = 'https://dohung712.github.io/giaweb/data/'  # danh muc TGDD, Dien May Xanh do giaweb quet moi ngay
MA_DONG = {'Đồng hồ thời trang', 'Ốp lưng đ.thoại', 'Miếng dán'}  # nhom rat nhieu mon: moi hang chi xem mot mon


def ma_web(cu, giay=300):
    """Ma dan vao gio hang tren ca TGDD va Dien May Xanh, gom hang khong co trong tool (Hung yeu cau 30/12/2026). Moi luot co gioi han thoi gian:
    mon da biet co ma -> moi nhom, moi hang mot mon -> ca hang vua thay ma -> phan con lai xoay vong theo ngay. Tra ve {luc, trang, ma: [...]}."""
    t0, nay, khoa = time.time(), datetime.datetime.now(VN), threading.Lock()
    M, dem = {}, collections.Counter()

    def ghi(ma, anh, dong):
        g = M.setdefault(ma, {'ma': ma, 'anh': anh, 'mon': {}})
        g['anh'] = anh or g['anh']
        g['mon'][dong[3]] = dong

    def nha_nay(nha):
        P = {}
        for x in json.loads(http(nha, DMGIA + nha + '.json', timeout=60))['items']:
            if x.get('ok') and x.get('p') and (x['u'] not in P or x.get('sd', 0) > P[x['u']].get('sd', 0)):
                P[x['u']] = x
        L = sorted(P.values(), key=lambda x: -x.get('sd', 0))
        cuL = collections.defaultdict(list)  # trang mon -> cac ma da thay lan truoc
        for g in (cu or {}).get('ma', []):
            for d in g['mon']:
                if d[1] == nha:
                    cuL[d[3][len(WEB[nha]):]].append((g['ma'], g['anh'], d))
        nhom, da = collections.defaultdict(list), set()
        for x in L:
            nhom[x.get('g'), x.get('b')].append(x)

        def xem(x):
            if nha in CAM or time.time() - t0 > giay or x['u'] in da:
                return
            da.add(x['u'])
            try:
                h = http(nha, WEB[nha] + x['u'], tries=2, timeout=20).replace('\\', '')
            except Exception:  # noqa  khong mo duoc trang: giu ket qua lan truoc
                dem['lỗi'] += 1
                da.discard(x['u'])
                return
            with khoa:
                dem['trang'] += 1
                for ma, anh, hang in ma_giam(h):
                    # web khong ghi ma hang (danh sach rong) thi ap dung theo nhom hang, dieu kien nam tren hinh
                    ghi(ma, anh, [x['n'], nha, x['p'], WEB[nha] + x['u'], int(x['c'] in hang), x.get('g') or ''])
                    co.add((x.get('g'), x.get('b')))
        co = set()
        biet = [P[u] for u in cuL if u in P]
        dau = [v[0] for v in nhom.values()]
        con = [x for k, v in nhom.items() if k[0] not in MA_DONG for x in v[1:] if x['p'] >= 400000 and x.get('st', 1)]
        lech = nay.toordinal() % 6 * len(con) // 6
        with cf.ThreadPoolExecutor(5) as ex:
            list(ex.map(xem, biet))
            list(ex.map(xem, dau))
            list(ex.map(xem, [x for k in list(co) for x in nhom[k] if k[0] not in MA_DONG]))
            list(ex.map(xem, con[lech:] + con[:lech]))
        for u, Y in cuL.items():  # chua kip mo lai trang thi giu ma cu, con ban moi giu
            if u in P and u not in da:
                for ma, anh, d in Y:
                    ghi(ma, anh, d)

    def chay(nha):
        try:
            nha_nay(nha)
        except Exception as e:  # noqa  mot web loi thi giu nguyen ma cu cua web do
            print(f'[mã giảm {nha}] lỗi: {str(e)[:120]}')
            for g in (cu or {}).get('ma', []):
                for d in g['mon']:
                    if d[1] == nha:
                        with khoa:
                            ghi(g['ma'], g['anh'], d)
    with cf.ThreadPoolExecutor(2) as ex:
        list(ex.map(chay, ('tgdd', 'dmx')))
    return gon_ma(M.values(), nay, dem, cu or {})


def gon_ma(L, nay, dem, cu):
    """tu = ngay dau tien thay ma, het = ma vua mat khoi web trong 7 ngay [ma, ngay mat]."""
    ngay, ra = nay.date().isoformat(), []
    tu = {g['ma']: g.get('tu') or ngay for g in cu.get('ma', [])}
    for g in L:
        a, b = muc_giam(g['ma'], [d[0] for d in g['mon'].values() if d[4]])
        mon = sorted(g['mon'].values(), key=lambda d: (-d[4], d[0]))
        ra.append({'ma': g['ma'], 'anh': g['anh'], 'g': a, 'pt': b, 'tu': tu.get(g['ma'], ngay), 'n': len(mon), 'mon': mon[:120]})
    co = {g['ma'] for g in ra}
    mat = {m: d for m, d in cu.get('het', []) if d > (nay - datetime.timedelta(7)).date().isoformat()}
    mat.update({m: ngay for m in tu if m not in co})
    print(f"[mã giảm TGDĐ, ĐMX] {len(ra)} mã, {dict(dem)}")
    return {'luc': nay.isoformat(timespec='seconds'), 'trang': dem['trang'], 'ma': sorted(ra, key=lambda g: g['ma']), 'het': [[m, d] for m, d in sorted(mat.items()) if m not in co]}


def lay_hssv(N):
    """Muc GIAM THEM cho Giao vien - Hoc sinh - Sinh vien chi co tren trang tung mon (backtoSchool), khong co trong API danh muc.
    Dong ho (tru Apple) hoi het; hang khac moi loai, moi hang do truoc 4 mon, thay co thi hoi het hang do."""
    nhom = collections.defaultdict(list)
    for g in N:
        for n in ('tz', 'tgdd'):
            w = g['of'].get(n)
            if w and w.get('ok', 1) and (w.get('st') == 1 or g['L'] == 'DH'):
                nhom[n, g['L'], kd(g.get('b') or w.get('b') or '').strip()].append(w)
    dem, da = collections.Counter(), set()

    def hoi(v):
        n, w = v
        da.add(id(w))
        w.pop('pm', None)
        ma = str(w.get('mc') or (w.get('ma') or [''])[0])
        try:
            h = http(n, w['u'].split('?')[0] + '?code=' + ma).replace('\\', '')
        except Exception:  # noqa  khong hoi duoc thi khong ghi HS-SV
            dem['lỗi'] += 1
            return False
        dem['trang'] += 1
        pm = [(m, a) for m, a, hang in ma_giam(h) if ma in hang]
        if pm:
            w['pm'] = pm
            dem['mã giảm'] += 1
        i = 0
        for m in re.finditer(r'"backtoSchool":(null|\{[^{}]*\})', h):
            gia = re.findall(r'"price":(\d+)', h[i:m.start()])
            i = m.end()
            v = re.search(r'"disountValue":(\d+)', m[1])
            if v and gia and int(gia[-1]) == w['p'] and 0 < int(v[1]) < w['p'] * .4:
                w['hs'] = int(v[1])
                dem['có'] += 1
                return True
        return False
    with cf.ThreadPoolExecutor(6) as ex:
        dau, sau = [], []
        for (n, l, b), L in nhom.items():
            if l == 'DH' and 'apple' not in b:
                sau += [(n, w) for w in L]
            else:
                b4 = max(1, len(L) // 4)
                do = L[::b4][:4]
                dau.append((n, do, [w for w in L if not any(w is x for x in do)]))
        X = [(n, w) for n, do, _ in dau for w in do]
        kq = {id(w): c for (n, w), c in zip(X, ex.map(hoi, X))}
        for n, do, con in dau:
            if any(kq[id(w)] for w in do):
                sau += [(n, w) for w in con]
        list(ex.map(hoi, sau))
        # mon con hang chua mo trang o tren: mo not de tim ma giam
        list(ex.map(hoi, [(n, w) for g in N for n in ('tz', 'tgdd') for w in [g['of'].get(n)] if w and w.get('ok', 1) and w.get('st') == 1 and id(w) not in da]))
    print('[HS-SV, mã giảm]', dict(dem))


def mon_mwg(nha, p, loai):
    """Mot ma hang (dung dung luong, dung mau) -> mon; None neu khong lay."""
    pps = [x for x in p.get('productPrices') or [] if x.get('price')]
    c, nhom = p.get('productPEId'), p.get('cateName') or ''
    may = NHOM_MWG.get(nhom) or (loai if loai in CHI else '')
    if may and not CHI[may].search(p.get('name') or ''):
        return None
    if not pps or p.get('hiddenPrice') or not c or not may and BO_NHOM.search(nhom):
        return None
    x = gia_web(pps)
    if may:
        loai = may
    elif nhom:
        loai = 'DT' if nhom in ('Điện thoại', 'iPhone') else 'DH' if re.search(r'^(đồng hồ|watch)', nhom, re.I) else 'PK'
    them = {}
    if x is not pps[0] and x.get('scenario'):  # gia online co gio: co suat thi web ghi Flash sale, khong thi ghi Uu dai ONLINE / Online Gia Re Qua
        q = x.get('stockQuantity') or {}
        km = {'k': (x.get('endDate') or '')[:19]}
        if q.get('maxQuantity'):
            km.update(c=q['maxQuantity'] - q.get('counter', 0), m=q['maxQuantity'])
        elif x['scenario'] == 1:
            km['f'] = 1
        them = {'km': km, 'pt': int(pps[0]['price'])}
    if any('0%' in (b.get('labelName') or '') and 'chậm' in (b.get('labelName') or '') for b in x.get('specialLabel') or []) or any(k.endswith('ZeroPercent') and v for k, v in (x.get('installment') or {}).items()):
        them['tc'] = 1  # web ghi Tra cham 0%
    if p.get('isOnlineOnlyLabel'):
        them['oo'] = 1
    q = qua_tang(x)
    if q:
        them['qt'] = q
    f = phieu_tat(x)
    if f:
        them['ph'] = f
    g = giam_chua_tru(x)
    if 0 < g < x['price'] * .4:
        them['gt'] = g
    return {**them, 'n': (p.get('name') or '').strip(), 'b': (p.get('brand') or {}).get('brandName') or '', 'p': int(x['price']), 'l': int(x.get('sysPrice') or x['price']),
            'u': WEB[nha] + (p.get('url') or ''), 'ma': [c], 'ok': int(bool(x.get('isCanBuy'))), 'im': p.get('avatar') or '', 'L': loai}


def mwg_theo_ma(nha, L):  # API chi tra toi da 10 mon moi lan, hoi hon thi bi cat ma khong bao loi
    j = json.loads(http(nha, API[nha] + '/Product/GetListProductByCodes', {'productCodes': ','.join(L), 'provinceId': TINH['mwg']}))
    time.sleep(.1)
    return j.get('data') or []


def doc_mwg(nha):
    """Danh muc chi hien mot dung luong, mot mau moi may; cac ban con lai lay ma tu lstFilter roi hoi gia theo ma."""
    out, them, khoa = {}, {}, threading.Lock()

    def muc(v):
        loai, cate = v
        trong, thay = 0, set()
        for page in range(40):
            j = json.loads(http(nha, API[nha] + '/Cate/GetproductCateV2', {'pageIndex': page, 'pageSize': 100, 'provinceId': TINH['mwg'], 'urlCate': cate, 'cateId': '', 'filters': [{'filterId': 1, 'filterTypeId': 6, 'sortName': 'FEATURED_PRODUCTS', 'url': ''}]}))
            P = ((j or {}).get('data') or {}).get('products') or []
            moi = {str(p.get('id')) + '-' + str(p.get('productPEId')) for p in P} - thay
            if not moi:
                break
            thay |= moi
            mua = 0
            for p in P:
                w = mon_mwg(nha, p, loai)
                if not w:
                    mua += loai in CHI and any(x.get('isCanBuy') for x in p.get('productPrices') or [])  # muc laptop lan nhieu hang khac: con may dang ban thi lat tiep
                    continue
                mua += w['ok']
                with khoa:
                    if w['ma'][0] not in out or w['ok']:
                        out[w['ma'][0]] = w
                    for f in p.get('lstFilter') or []:
                        for x in f.get('values') or []:
                            for c in x.get('productCodes') or []:
                                them[c] = w['L']
            trong = 0 if mua else trong + 1
            if trong >= 2:
                break
            time.sleep(.1)

    with cf.ThreadPoolExecutor(4) as ex:
        list(ex.map(muc, [(loai, c) for loai, ds in MWG[nha].items() for c in ds]))
        C = sorted(c for c in them if c not in out)
        for P in ex.map(lambda L: mwg_theo_ma(nha, L), [C[i:i + 10] for i in range(0, len(C), 10)]):
            for p in P:
                w = mon_mwg(nha, p, them.get(p.get('productPEId'), 'PK'))
                if w:
                    out.setdefault(w['ma'][0], w)
    return list(out.values())


def doc_fpt():
    out, viec = {}, []

    def trang(slug, skip):
        return json.loads(http('fpt', 'https://papi.fptshop.com.vn/gw/v1/public/fulltext-search-service/category', {'skipCount': skip, 'maxResultCount': 24, 'sortMethod': 'noi-bat', 'slug': slug, 'categoryType': 'category', 'location': {}}, hdr={'order-channel': '1', 'Accept': 'application/json'}))

    def gom(loai, j):
        for it in j.get('items') or []:
            if loai in CHI and not CHI[loai].search(it.get('name') or ''):
                continue
            g = collections.defaultdict(list)
            for s in it.get('skus') or []:
                if s.get('currentPrice') and 'mua' in ((s.get('statusOnWeb') or {}).get('displayName') or '').lower():
                    # cung ten sku = cung phien ban, chi khac mau
                    g[s.get('displayName') or s.get('name') or it['name']].append(s)
            for ten, S in g.items():
                S.sort(key=lambda s: s['currentPrice'])
                s = S[0]
                nganh = (it.get('industry') or {})
                out[s['sku']] = {'n': ten, 'b': (it.get('brand') or {}).get('name') or '', 'p': int(s['currentPrice']), 'l': int(s.get('originalPrice') or s['currentPrice']),
                                 'u': WEB['fpt'] + (s.get('slug') or it.get('slug') or ''), 'ma': [[x['sku'], int(x['currentPrice']), int(x.get('originalPrice') or 0)] for x in S[:6]],
                                 'ng': nganh.get('code') or '', 'lt': str(it.get('typePim') or ''), 'ok': 1, 'L': loai}
    for loai, slug in FPT:
        try:
            j = trang(slug, 0)
        except RuntimeError as e:
            print(f'  [fpt] bỏ mục {slug}: {e}')
            continue
        gom(loai, j)
        viec += [(loai, slug, k) for k in range(24, min(int(j.get('totalCount') or 0), 1000), 24)]

    def mot(v):
        r = trang(v[1], v[2])
        time.sleep(.15)
        return v[0], r
    with cf.ThreadPoolExecutor(3) as ex:
        for loai, j in ex.map(mot, viec):
            gom(loai, j)
    return list(out.values())


def cps_q(s, ton=False):
    u = 'https://api.cellphones.com.vn/' + ('graphql-dashboard/graphql/query' if ton else 'v2/graphql/query')
    return (json.loads(http('cps', u, {'query': s, 'variables': {}})) or {}).get('data') or {}


CU = re.compile(r'\bcu\b|da kich hoat|tray|xuoc|like new|cu dep|trung bay|xa hang|\bcpo\b|\brefurb|\bkhong hop|mat hop')


def doc_cps():
    out = {}

    def trang(v):
        loai, c, page = v
        L = cps_q('query P{products(filter:{static:{categories:["%s"],province_id:%d,stock:{from:0},stock_available_id:[46,56,152,4920],filter_price:{from:0 to:200000000}},dynamic:{}},page:%d,size:100,sort:[{view:desc}]){general{product_id name url_path manufacturer child_product} filterable{stock price special_price}}}' % (c, TINH['cps'], page)).get('products') or []
        time.sleep(.2)
        return loai, L
    with cf.ThreadPoolExecutor(3) as ex:
        for loai, ds in CPS.items():
            for c in ds:
                for dau in range(1, 60, 3):
                    kq = list(ex.map(trang, [(loai, c, dau + k) for k in range(3)]))
                    for loai, L in kq:
                        for x in L:
                            g, f = x['general'], x['filterable']
                            if loai in CHI and not CHI[loai].search(g['name']):
                                continue
                            p = int(f.get('special_price') or 0) or int(f.get('price') or 0)
                            if p < GIA_MIN or CU.search(kd(g['name'])) or str(g.get('url_path') or '').startswith('cu-'):
                                continue
                            out.setdefault(g['product_id'], {'n': re.sub(r'\s+', ' ', g['name']).strip(), 'b': g.get('manufacturer') or '', 'p': p, 'l': max(p, int(f.get('price') or p)), 'u': WEB['cps'] + (g.get('url_path') or ''),
                                                             'ma': (g.get('child_product') or [])[:8] or [g['product_id']], 'ok': 1, 'L': loai})
                    if any(len(L) < 100 for _, L in kq):
                        break
    return list(out.values())


def doc_vt():
    out = {}
    for loai in VT:
        for page in range(1, 12):
            t = http('vt', WEB['vt'] + 'Site/_Sys/GetUserControlAsync.aspx', form={'path': 'ProductList5Col2026', 'PaginationVisiable': 0, 'CatID': VT[loai], 'ManID': '', 'Tags': '', 'PageSize': 200, 'CurrentPage': page, 'SpecOrder': 'DangHot', 'SpecFilter': '', 'FeatureFilter': '', 'PriceFrom': 1000, 'PriceTo': 200000000, 'isHot': ''}, hdr={'X-Requested-With': 'XMLHttpRequest'})
            L = re.findall(r'href="([^"]+)" data-id="(\d+)" data-name="([^"]+)" data-price="([^"]+)"(.*?)(?=<div class="product-info-container|\Z)', t, re.S)
            moi = 0
            for u, i, n, p, duoi in L:
                try:
                    p = int(float(p))
                except ValueError:
                    continue
                if i in out or p < GIA_MIN or CU.search(kd(n)) or loai in CHI and not CHI[loai].search(n):
                    continue
                moi += 1
                goc = [int(re.sub(r'\D', '', x)) for x in re.findall(r'(\d{1,3}(?:\.\d{3})+)', duoi)]
                goc = [x for x in goc if p <= x <= p * 2]
                out[i] = {'n': html.unescape(n).strip(), 'b': '', 'p': p, 'l': max(goc or [p]), 'u': urllib.parse.urljoin(WEB['vt'], u), 'ma': [i], 'ok': 1, 'L': loai}
            if len(L) < 200 or not moi:
                break
            time.sleep(.5)
    return list(out.values())


# ---------------------------------------------------------------- ghep ten
def kd(s):
    s = unicodedata.normalize('NFD', str(s).lower().replace('\u0111', 'd'))
    return ''.join(c for c in s if unicodedata.category(c) != 'Mn')


HANG = 'apple samsung xiaomi oppo vivo honor realme nokia tecno infinix tcl masstel itel nubia zte motorola sony jbl marshall anker soundcore baseus ugreen belkin garmin huawei amazfit coros suunto dji insta360 gopro bose beats harman edifier logitech sandisk kingston xmobile ava rokid shokz mophie innostyle energizer aukey soundpeats havit rapoo dareu razer asus lenovo hyperx akko keychron ezviz imou tplink tapo tp-link creative devia hoco pitaka spigen uag zagg cuktech sharge momax mazer kieslect befit kidcare myalo wiko oneplus google hyperwork steelseries corsair'.split()
THUA = set('''dien thoai dong ho thong minh tai nghe loa bluetooth khong day true wireless tws chinh hang vn a viet nam smartphone smartwatch gaming the thao day silicone
cao su nhua vien khung mat nhom hop cho va the he moi phien ban ban chup nhet trong co mic type c cong usb hang mau new kem keo hdmi voi tu adapter sac pin du phong cap cu bo di dong camera
hanh trinh dong chong on chu dong may tinh chuot phim ho tro cong nghe quoc te full box vna nut tich hop dinh vi tre em nu nam cung den tuong thich cua dau ra vao power bank charger ket noi loai cao cap den dung dien choi game co hop dung'''.split())
MAU = set('den trang xanh hong tim vang xam bac cam do titan be kem nau reu ngoc duong la nhat dam black white blue pink purple gold gray grey silver red green orange navy mint titanium starlight midnight burgundy bang thanh cat vu tru khoi than sa thach anh bien troi luc lam oliu sua kaki nhien tu gradient beige brown yellow violet lavender cream'.split())
DV = re.compile(r'^(\d+(?:\.\d+)?)(gb|tb|w|mah|mm|m|cm|hz|inch|k|mp|ah)$')


def chuan(n):
    s = kd(n)
    s = re.sub(r'\|.*$', '', s)
    s = s.replace('″', 'inch').replace('"', ' ').replace('(product)', '')
    s = re.sub(r'(\d+)[,.](\d+)', r'\1.\2', s)
    s = re.sub(r'(\d+(?:\.\d+)?)\s*(gb|tb|mm|cm|inch|hz|w|mah|ah|m)\b', r'\1\2', s)
    s = re.sub(r'\b(\d\d)\.000\s*mah\b|\b(\d\d)k\s*mah\b', lambda m: (m[1] or m[2]) + '000mah', s)
    s = re.sub(r'\b(\d+)\.000mah\b', r'\g<1>000mah', s)
    s = re.sub(r'(?<=\w)\+(?!\w)', ' plus', s)
    s = re.sub(r'\b(reno|find|note)\s*(\d+)\s*(f|x|n)\b', r'\1\2\3', s)
    s = re.sub(r'\b(reno|find x|z fold|z flip|redmi note|magic|series|gt|watch)\s+(\d+)', r'\1\2', s)
    s = re.sub(r'\bseries\s*(\d+)', r's\1', s)
    return s


def tach(n):
    return [x.strip('.-') for x in re.split(r'[^a-z0-9.\-]+', chuan(n)) if x.strip('.-')]


MA = re.compile(r'^(?=.*[a-z])(?=.*\d)[a-z0-9\-/]{4,}$')
KHONG_MA = re.compile(r'^(\d+(x\d+)?|ip\d+|ipx\d|usb.*|gen\d+|\d+in\d|\d+-in-\d|bt\d.*|wifi.*|\d+(gb|tb|w|mah|mm|m|cm|hz|inch|k|mp|ah)|iphone\d+|type-c|\d+port|20\d\d|pd\d+w?|qc\d.*|cat\d|mfi.*)$')


def khoa_dt(n):
    s = chuan(n)
    gb = [int(a) * (1024 if b == 'tb' else 1) for a, b in re.findall(r'\b(\d+)(gb|tb)\b', s)]
    if not gb and 'iphone' in s:
        return None
    rom = max(gb) if gb else 0
    ram = min(gb) if len(gb) > 1 else 0
    if rom and rom < 32 and len(gb) == 1:
        ram, rom = rom, 0
    T = [x.replace('-', '') for x in tach(re.sub(r'\([^)]*\)', ' ', n)) if not re.fullmatch(r'\d+(gb|tb)', x)]
    mang = '4g' if '4g' in T else '5g' if '5g' in T else ''
    T = [x for x in T if x not in THUA and x not in MAU and x not in ('5g', '4g', 'lte', 'apple', 'samsung', 'xiaomi', 'oppo') and not re.fullmatch(r'20[12]\d', x)]
    return (('DT', ' '.join(sorted(set(T))), rom), ram, mang) if T else None


def khoa_tb(n):
    """iPad -> (dong, doi chip, co man, mang, bo nho, kinh nano)."""
    s = chuan(n)
    gb = [int(a) * (1024 if b == 'tb' else 1) for a, b in re.findall(r'\b(\d+)(gb|tb)\b', s)]
    gb = [x for x in gb if x >= 64]
    dong = next((x for x in ('mini', 'air', 'pro') if re.search(r'\bipad (chip )?%s\b' % x, s)), 'thuong')
    x = re.search(r'\bm(\d)\b', s) if dong in ('air', 'pro') else re.search(r'\ba(1[4-9]|2\d)\b', s)
    chip = x[0] if x else ''
    if dong == 'mini' and not chip:
        chip = 'a20' if '2026' in s else 'a17' if re.search(r'\bmini 7\b|2024', s) else ''
    if dong == 'thuong' and not chip:
        chip = 'a14' if re.search(r'\bgen ?10\b|ipad 10\b', s) else ''
    co = re.search(r'\b(11|13)(?:inch)?\b', s) if dong in ('air', 'pro') else None
    if not gb or not chip or dong in ('air', 'pro') and not co:
        return None
    return ('TB', dong, chip, co[1] if co else '', '5g' if re.search(r'5g|4g|cellular|\blte\b', s) else 'wifi', max(gb), 'nano' if 'nano' in s else '')


def khoa_mb(n):
    """MacBook -> ((dong, co man, chip, ram, o cung, man hinh), so nhan GPU, W sac); GPU, W = 0 khi ten khong ghi."""
    s = chuan(n)
    dong = next((x for x in ('neo', 'air', 'pro') if re.search(r'macbook %s\b' % x, s)), '')
    x = re.search(r'\bm(\d)(?: (pro|max|ultra))?\b|\ba(\d\d) pro\b', s)
    chip = x[0].replace(' ', '') if x else 'a18pro' if dong == 'neo' else ''
    co = re.search(r'\b(13|14|15|16)(?:\.\d)?(?:inch)?\b(?!gb|\s?c?gpu|\s?cpu)', s)
    gb = sorted(int(a) * (1024 if b == 'tb' else 1) for a, b in re.findall(r'(\d+)(gb|tb)\b', s))
    if not dong or not chip or not co or len(gb) != 2 or gb[0] > 128 or gb[1] < 256:
        return None
    gpu, w = re.search(r'(\d+) ?(?:core )?gpu', s), re.search(r'\b(\d+)w\b', s)
    return ('MB', dong, co[1], chip, gb[0], gb[1], 'proled' if 'proled' in s or 'oled' in s else '', 'nano' if 'nano' in s else ''), int(gpu[1]) if gpu else 0, int(w[1]) if w else 0


def hop_gpu(L, G, p):
    """Ten khong ghi so nhan GPU: mot loai GPU thi gia lech toi da 7%; nhieu loai thi phai sat gia mot loai (2%) va xa cac loai kia (4%)."""
    if not G:
        return 0
    d = sorted((abs(p / statistics.median(x[1]['p'] for x in L if x[2] == g) - 1), g) for g in G)
    return d[0][1] if d[0][0] <= (.07 if len(d) == 1 else .02) and (len(d) == 1 or d[1][0] > .04) else -1


def khoa_dh(n):
    s = chuan(n)
    if 'apple watch' in s:
        ln = re.search(r'\b(se\s*\d*|s\d+|ultra\s*\d*)\b', s.replace('apple watch', ' '))
        mm = re.search(r'\b(\d\d)mm\b', s)
        if not ln or not mm or re.search('hermes|nike', s):
            return None
        d = re.sub(r'\s+', '', ln[1])
        cell = 'cell' if re.search(r'cellular|\blte\b|4g|5g|esim', s) else 'gps'
        mat = 'thep' if re.search(r'vien thep|khung thep|stainless', s) else 'titan' if re.search(r'vien titan|khung titan|titanium', s) else 'nhom'
        day = next((x for x in ('milan', 'ocean', 'trail', 'alpine') if x in s), 'thep' if 'day thep' in s else 'quan' if re.search(r'day (quan|vai|loop)|sport loop', s) else '')
        if d.startswith('ultra'):
            cell = mat = ''
        return ('AW', d, mm[1], cell, mat, day)
    # day gom / thep / titan / da khac gia voi day cao su nen giu lai thanh tu rieng
    n = re.sub(r'dây (gốm|thép|titanium|titan|kim loại|da)\b', lambda m: ' day' + kd(m[1]).replace(' ', '').replace('titanium', 'titan') + ' ', n, flags=re.I)
    n = re.sub(r'titanium', 'titan', n, flags=re.I)
    T = set()
    for x in tach(re.sub(r'\([^)]*\)', ' ', n)):
        x = x.replace('-', '')
        if x and (x == 'titan' or x not in THUA and x not in MAU) and x not in ('gps', 'watch') and not re.fullmatch(r'20[12]\d', x):
            T.add(x)
    T = {re.sub(r'^watch(\d)', r'watch\1', x) for x in T}
    return ('DH',) + tuple(sorted(T)) if any(re.search(r'\d', x) for x in T) or len(T) > 1 else None


def tach_dh(n):
    """Dong ho (khong phai Apple Watch) -> (tu chinh cua mau, thuoc tinh). Moi web ghi them hoac bot co, day, vien
    (TGDD 'Garmin Vivoactive 6 42.2mm day silicone', FPT 'Garmin Vivoactive 6') nen tach rieng ra; thuoc tinh khong ghi la ''."""
    s = re.sub(r'\([^)]*\)', ' ', chuan(n)) + (' honma' if 'honma' in chuan(n) else '')
    t = {}
    x = re.search(r'\b(\d\d(?:\.\d+)?)mm\b', s)
    t['co'] = float(x[1]) if x else ''
    t['vien'] = t['day'] = ''
    x = re.search(r'\b(?:vien|khung)\s+(thep|titanium|titan|gom|nhom|hop kim nhom|nhua|polymer|polyme|carbon|ceramic|kim loai)', s)
    if x:
        t['vien'] = {'titanium': 'titan', 'hop kim nhom': 'nhom', 'polymer': 'nhua', 'polyme': 'nhua', 'ceramic': 'gom', 'kim loai': ''}.get(x[1], x[1])
    if 'garmin' in s and not t['vien']:
        t['vien'] = 'titan' if re.search(r'\btitan(ium)?\b', s) else 'thep' if re.search(r'\bthep\b', s) else ''
    LOAI_DAY = (('milan', r'milan\w*'), ('titan', r'day titan\w*'), ('gom', r'day (gom|ceramic)|\bceramic\b'), ('thep', r'day (thep|kim loai)'), ('da', r'day da\b|\bleather\b'),
                ('nylon', r'\b(nylon|woven|fabric)\b|day (vai|quan)'), ('cs', r'\b(silicone?|cao su|fluor\w*|fuor|tpu|composite)\b'))
    sd = re.sub(r'\b(?:vien|khung)\s+(hop kim nhom|kim loai|\w+)', ' ', s)
    for ten, r in LOAI_DAY:
        if re.search(r, sd):
            t['day'] = ten
            break
    if 'huawei' in s and not t['day'] and re.search(r'\btitanium\b', sd):
        t['day'], sd = 'titan', re.sub(r'\btitanium\b', ' ', sd)
    t['lte'] = 'lte' if re.search(r'\b(lte|4g|5g|cellular|esim)\b', s) else ''
    t['sap'] = 'sap' if 'sapphire' in s else ''
    t['cacbon'] = 'cacbon' if re.search(r'\b(dlc|carbon)\b', s) else ''
    s = re.sub(r'\bmiband\b', 'mi band', sd)
    if re.search(r'\bband\b', s) and re.search(r'\bmi\b|xiaomi', s) or 'redmi' in s:
        s = re.sub(r'\b(xiaomi|mi)\b', ' ', s) + ' xiaomi'
    if 'cheetah' in s and 'amazfit' not in s:
        s += ' amazfit'
    if 'garmin' in s:
        s = re.sub(r'\b(titan(ium)?|golf)\b', ' ', s)
        if 'vivoactive' in s:
            s = s.replace('music', ' ')
    s = re.sub(r'\bday (titan\w*|gom|ceramic|thep|kim loai|da( phoi)?|vai|quan|cao su|silicone?|nylon|woven|fluor\w*|fuor|tpu|composite|milan\w*)\b', ' ', s)
    s = re.sub(r'\b(milan\w*|ceramic|leather|nylon|woven|fabric|silicone?|cao su|fluor\w*|fuor|tpu|composite|lte|4g|5g|cellular|esim|bluetooth|bt|gps|amoled|sapphire|dlc|carbon|phu|ma vang|vong|deo|tay|dinh vi|tre em|smart|phien ban|micro arc oxidation|thep|x)\b', ' ', s) if 'honma' in s else \
        re.sub(r'\b(milan\w*|ceramic|leather|nylon|woven|fabric|silicone?|cao su|fluor\w*|fuor|tpu|composite|lte|4g|5g|cellular|esim|bluetooth|bt|gps|amoled|sapphire|dlc|carbon|phu|ma vang|vong|deo|tay|dinh vi|tre em|smart|phien ban|micro arc oxidation|thep)\b', ' ', s)
    T = set()
    for x in re.split(r'[^a-z0-9.\-]+', s):
        x = x.strip('.-').replace('-', '')
        x = 'titan' if x == 'titanium' else re.sub(r'^watch(\d)', r'watch\1', x)
        if x and (x == 'titan' or x not in THUA and x not in MAU) and x != 'watch' and not re.fullmatch(r'20[12]\d|\d\d(\.\d+)?mm', x):
            T.add(x)
    return frozenset(T), t


def gan_giong(N, dm):
    """Mon minh khong ban ma TGDD, TopZone co mau ten rat gan: danh dau 'gan' de nguoi dung xem lai, khong de yen la hang minh khong co."""
    def tu(w):
        if w['L'] == 'DH' and 'apple watch' not in chuan(w['n']):
            return tach_dh(w['n'])[0]
        s = re.sub(r'\([^)]*\)', ' ', chuan(w['n']))
        return frozenset(x for x in (x.strip('.-').replace('-', '') for x in re.split(r'[^a-z0-9.\-]+', s)) if x and x not in THUA and x not in MAU and x not in ('4g', '5g', 'gps', 'dual', 'ds'))
    chi = collections.defaultdict(list)
    for nha in ('tgdd', 'tz'):
        for w in dm[nha]:
            if w['ok']:
                T = tu(w)
                for x in T:
                    if len(x) > 1:
                        chi[w['L'], x].append((T, w))
    for g in N:
        if {'tz', 'tgdd'} & set(g['of']):
            continue
        tot = (0, None)
        for w in g['of'].values():
            T = tu(w)
            so = {x for x in T if re.search(r'\d', x)}
            for x in T if g['L'] != 'DT' else ():
                if len(chi.get((g['L'], x), ())) > 400:
                    continue
                for U, v in chi.get((g['L'], x), ()):
                    d = len(T & U) / len(T | U)
                    if .6 <= w['p'] / v['p'] <= 1.7 and (d >= .99 if g['L'] == 'DH' else d >= .7 and so == {y for y in U if re.search(r'\d', y)}) and d > tot[0]:
                        tot = (d, v)
        if tot[1]:
            g['gan'] = {k: tot[1][k] for k in ('n', 'p', 'u')}


def hop_dh(t, M, p):
    """t: thuoc tinh mon doi thu gia p; M: [(thuoc tinh, gia)] cac ban minh ban cung mau. Tra ve so thu tu ban khop, -1 neu khong chac."""
    def sai(a, b, k):
        return a[k] and b[k] and (abs(a[k] - b[k]) > 1.2 if k == 'co' else a[k] != b[k])
    L = [i for i, (m, g) in enumerate(M) if not any(sai(t, m, k) for k in ('co', 'vien', 'day')) and not any(t[k] and not m[k] for k in ('lte', 'sap')) and not (t['cacbon'] and not m['cacbon'] and m['vien'])
         and .75 <= p / g <= 1.55]
    if t['co'] and len(L) > 1:  # 43mm va 42.4mm: lay co gan nhat
        gan = min(abs(t['co'] - M[i][0]['co']) if M[i][0]['co'] else 9 for i in L)
        L = [i for i in L if (abs(t['co'] - M[i][0]['co']) if M[i][0]['co'] else 9) == gan]
    if not t['vien']:
        L = [i for i in L if not M[i][0]['vien']] or L
    mo_ho = any(not t[k] and len({M[i][0][k] for i in L}) > 1 for k in ('co', 'vien'))
    for k, md in (('lte', ''), ('sap', ''), ('cacbon', ''), ('day', 'cs')):  # ten khong ghi thi la ban thuong
        if not t[k]:
            L = [i for i in L if M[i][0][k] == md] or L
    if len(L) == 1 and not mo_ho:
        return L[0]
    G = [i for i in L if abs(p / M[i][1] - 1) <= .02]
    return G[0] if len(G) == 1 else -1


def khoa_quen(n, p):
    """Phu kien nhieu nguoi hoi ma moi web dat ten mot kieu: AirPods, EarPods, Apple Pencil, Galaxy Buds, DJI Osmo, JBL PartyBox danh so."""
    s = re.sub(r'\s+', ' ', chuan(re.sub(r'_.*$', '', n)))
    if re.search(r'applecare|\b(op|case|bao|hop|vo|tui|cho|devia|comma|dem|mut|mieng|dau|ngoi|kinh loc|gay|chan|pin|de|do sac|gia|day deo|phu kien)\b', s):
        return None
    usbc = bool(re.search(r'usb ?-?c|type ?-?c', s))
    if 'airpods' in s and p > 2e6:
        if 'max' in s:
            return ('airpods', 'max2' if re.search(r'max 2\b(?!0)', s) else 'maxc' if usbc or '2024' in s else 'max')
        if 'pro' in s:
            return ('airpods', 'pro3' if re.search(r'pro (gen )?3\b', s) else 'pro2' if re.search(r'gen 2|pro 2\b|2023', s) else 'pro')
        x = re.search(r'airpods (\d)\b', s)
        return x and ('airpods', x[1] + ('anc' if x[1] == '4' and re.search(r'chong on|khu (tieng )?on|\banc\b', s) else ''))
    if re.match(r'(tai nghe (co day )?)?(apple )?earpods', s) and p > 3e5:
        return ('earpods', 'c' if usbc else 'lightning' if 'lightning' in s else '')
    if 'apple pencil' in s and p > 1e6:
        return ('pencil', 'pro' if 'pro' in s else 'c' if usbc else '')
    x = re.search(r'galaxy buds ?(\d?) ?(pro|fe|core|live|on|plus)?\b', s)
    if x and p > 5e5:
        return ('buds', x[1], x[2] or '')
    if 'dji' in s and p > 4e6:
        x = re.search(r'\b(nano|action ?\d\w?(?: pro)?|pocket ?\d\w?)\b', s)
        c = re.search(r'\b(\d+gb|standard|adventure|advanced|creator|vlog)\b', s)
        return x and c and ('dji', x[1].replace(' ', ''), c[1].replace('advanced', 'adventure'))
    x = re.search(r'jbl party ?box (?:stage |club ?)?(\d{3})\b', s)
    if x and p > 3e6:
        return ('partybox', x[1])
    return None


def tu_pk(n):
    """Tu trong ten phu kien, bo ma may, mau, chu mo ta; de so hai ten ma mot ben khong ghi ma may."""
    s = re.sub(r'_.*$', '', chuan(n))
    s = re.sub(r'\b(\d{2,4})g\b', r'\1gb', s)
    T = [x for x in tach(s) if not (MA.match(x) and not KHONG_MA.match(x))]
    dl = {x for x in T if re.fullmatch(r'\d+(gb|tb)', x)}
    return frozenset(dl) | frozenset(x.replace('-', '') for x in T if x not in THUA and x not in MAU and x.replace('-', '') not in ('tws', 'true', 'wireless', 'openear', 'imei', 'ky', 'thuat', 'so', 'chong', 'on', 'anc') and not DV.match(x) and not re.fullmatch(r'20[12]\d|\W*', x))


def nhom_pk(s):
    for ten, r in (('capsac', r'^(bo )?cap\b'), ('pin', r'sac du phong|pin du phong|power ?bank|pin sac'), ('cu', r'adapter|cu sac|bo sac|^sac |sac nhanh|charger|de sac|dock'), ('tai', r'tai nghe|airpods|earbuds|earpods|buds'), ('loa', r'\bloa\b|soundbar|speaker'),
                   ('chuot', r'chuot|mouse'), ('phim', r'ban phim|keyboard'), ('the', r'the nho|usb|o cung|ssd'), ('cam', r'camera|flycam|gopro|insta360|osmo|\bdji\b|webcam')):
        if re.search(r, s):
            return ten
    return ''


def khoa_pk(n, b=''):
    """Tra ve (nhom, hang, ma may, so lieu, tu con lai)."""
    s = chuan(n)
    T = tach(n)
    lien = set(re.findall(r'[a-z0-9]+', s))
    hang = next((h for h in HANG if h in T or h in lien), '') or kd(b).split(' ')[0]
    hang = {'soundcore': 'anker', 'airpods': 'apple', 'beats': 'apple'}.get(hang, hang)
    if re.search(r'airpods|magsafe|earpods|airtag|apple pencil', s) and not re.search(r'\b(cho|op|anker|baseus|ugreen|belkin)\b', s):
        hang = 'apple'
    ma = {x.replace('-', '').replace('/', '') for x in T if MA.match(x) and not KHONG_MA.match(x)}
    so = {x for x in T if DV.match(x)}
    con = {x.replace('-', '') for x in T if x not in THUA and x not in MAU and x not in so and x != hang and len(x) > 0 and not re.fullmatch(r'20[12]\d', x)}
    return nhom_pk(s), hang, ma, so, con


def don_vi(so):
    d = collections.defaultdict(set)
    for x in so:
        m = DV.match(x)
        d[m[2]].add(m[1])
    return d


def hop_so(a, b):
    """So lieu khong duoc mau thuan: cung don vi thi phai co gia tri chung."""
    A, B = don_vi(a), don_vi(b)
    return all(A[k] & B[k] for k in set(A) & set(B))


DOI = re.compile(r'\b(pro|max|plus|ultra|mini|lite|se|air|elite|neo|slim|ke tay|(?<=\d )x(?! ?\d+ ?(?:mm|cm|w)))\b')


def khac_doi(x, y):
    """Hai phu kien khac doi may (Pro voi thuong) hoac khac kieu noi (co day voi bluetooth). x, y: (mon, ma may)."""
    a, b = chuan(x[0]['n']), chuan(y[0]['n'])
    chung = x[1] & y[1]
    if not any(re.search(r'\d{4}', m) for m in chung) and set(DOI.findall(a)) != set(DOI.findall(b)):
        return True  # ma dai nhu A8060 thi tu no da la mot mon, ma ngan nhu EK75 thi khong

    def day(s):
        k = bool(re.search(r'khong day|bluetooth|wireless|true wireless|tws', s))
        return 'khong' if k else 'co' if re.search(r'\bco day\b', s) else ''
    return {day(a), day(b)} == {'co', 'khong'}


def ghep(dm):
    """dm: {nha: [mon]} -> [nhom], moi nhom: {L, of:{nha: mon}}. Chi ghep khi chac dung cau hinh."""
    N, ghep.them = [], []
    # --- dien thoai: cung ten may + bo nho, RAM va 4G/5G khong duoc mau thuan
    g = collections.defaultdict(list)
    for nha in NHA:
        for w in dm[nha]:
            if w['L'] == 'DT':
                k = khoa_dt(w['n'])
                if k:
                    g[k[0]].append((nha, w, k[1], k[2]))
    # Cung ten ma co nha ban ca ban 5G lan ban khong ghi 5G (Galaxy A07 va A07 5G): ban khong ghi la may 4G, khong duoc tron.
    # Dong S, Z, iPhone chi co 5G nen khong ghi cung khong sao.
    nhan = collections.defaultdict(lambda: collections.defaultdict(set))
    for k, L in g.items():
        for x in L:
            nhan[k[1]][x[0]].add(x[3])
    hai = {t for t, d in nhan.items() if any({'', '5g'} <= v for v in d.values()) and not re.search(r'iphone|galaxy .*\b(s2\d|zfold|zflip|z)|\b(s2\d|z)\b.*galaxy', t)}
    for k, L in g.items():
        if k[1] in hai:
            L = [(x[0], x[1], x[2], x[3] or '4g') for x in L]
        rams = {x[2] for x in L if x[2]}
        mang = {x[3] for x in L if x[3]}
        for r in (rams or {0}):
            for m in (mang if len(mang) > 1 else {''}):
                M = [x for x in L if (x[2] == r or (not x[2] and len(rams) < 2)) and (not m or x[3] == m)]
                N.append(('DT', M))
    # --- dong ho
    g = collections.defaultdict(list)
    for nha in NHA:
        for w in dm[nha]:
            if w['L'] == 'DH':
                k = khoa_dh(w['n'])
                if k:
                    g[k].append((nha, w))
    # Lay mau minh ban lam goc roi tim mon doi thu cung mau; con lai (minh khong ban) ghep theo ten nhu truoc
    B, roi = collections.defaultdict(dict), set()
    for nha in ('tgdd', 'tz'):
        for w in dm[nha]:
            if w['L'] == 'DH' and 'apple watch' not in chuan(w['n']):
                T, t = tach_dh(w['n'])
                if T:
                    roi.add(id(w))
                    B[T].setdefault(tuple(t.values()), (t, []))[1].append((nha, w))
    for T, d in B.items():  # Titan va titan Carbon, cao su va Fluor... khac ten nhung cung ban thi da chung khoa
        for t, L in d.values():
            L.sort(key=lambda x: (-x[1]['ok'], x[1]['p']))
    for nha in ('cps', 'fpt', 'vt'):
        for w in dm[nha]:
            if w['L'] == 'DH' and 'apple watch' not in chuan(w['n']):
                T, t = tach_dh(w['n'])
                V = [v for v in B.get(T, {}).values() if v[1][0][1]['ok']]
                i = hop_dh(t, [(v[0], v[1][0][1]['p']) for v in V], w['p']) if V else -1
                if i >= 0:
                    roi.add(id(w))
                    V[i][1].append((nha, w))
    N += [('DH', L) for d in B.values() for t, L in d.values()]
    N += [('DH', M) for L in g.values() for M in [[x for x in L if id(x[1]) not in roi]] if M]
    # --- iPad
    g = collections.defaultdict(list)
    for nha in NHA:
        for w in dm[nha]:
            k = khoa_tb(w['n']) if w['L'] == 'TB' else None
            if k:
                g[k].append((nha, w))
    N += [('TB', L) for L in g.values()]
    # --- MacBook: ten co nha khong ghi so nhan GPU, W sac. Ca nhom chi co mot loai thi coi nhu cung may;
    # co nhieu loai GPU ma ten khong ghi thi khong ghep; khong ghi W la sac kem san (W nho nhat).
    g = collections.defaultdict(list)
    for nha in NHA:
        for w in dm[nha]:
            k = khoa_mb(w['n']) if w['L'] == 'MB' else None
            if k:
                g[k[0]].append((nha, w, k[1], k[2]))
    for L in g.values():
        G = {x[2] for x in L if x[2]}
        for gpu in G or {0}:
            M = [x for x in L if x[2] == gpu or not x[2] and hop_gpu(L, G, x[1]['p']) == gpu]
            W = {x[3] for x in M if x[3]}
            for sac in W or {0}:
                N.append(('MB', [x for x in M if x[3] == sac or not x[3] and sac == min(W or {0})]))
    # --- phu kien: cung hang + cung ma may, hoac trung het tu; so lieu (W, mAh, m, GB) khong mau thuan
    g, P = collections.defaultdict(list), []
    for nha in NHA:
        for w in dm[nha]:
            if w['L'] == 'PK':
                k = khoa_quen(w['n'], w['p'])
                if k:
                    g[k].append((nha, w))
                else:
                    P.append((nha, w) + khoa_pk(w['n'], w['b']))
    N += [('PK', L) for L in g.values()]
    chi_muc = collections.defaultdict(list)
    for i, x in enumerate(P):
        for m in x[4]:
            chi_muc[(x[3], m)].append(i)
        if x[6]:
            chi_muc[(x[2], x[3], tuple(sorted(x[6])))].append(i)
    cha = list(range(len(P)))

    def goc(i):
        while cha[i] != i:
            cha[i] = cha[cha[i]]
            i = cha[i]
        return i
    for k, L in chi_muc.items():
        if len(L) > 60:
            continue
        for a in range(len(L)):
            for b in range(a + 1, len(L)):
                x, y = P[L[a]], P[L[b]]
                if x[2] and y[2] and x[2] != y[2] or not x[3] or not hop_so(x[5], y[5]):
                    continue
                if len(k) == 2 and not (x[4] <= y[4] or y[4] <= x[4]):
                    continue
                if khac_doi((x[1], x[4]), (y[1], y[4])):
                    continue
                if x[2] == 'tai':  # TGDD ghi chung ma T0016 cho ca FreeBuds SE 2 va SE 3
                    d1, d2 = ({t for t in z[6] if re.fullmatch(r'\d', t)} for z in (x, y))
                    if d1 and d2 and d1 != d2:
                        continue
                cha[goc(L[a])] = goc(L[b])
    g = collections.defaultdict(list)
    for i in range(len(P)):
        g[goc(i)].append(P[i])
    # Doi thu khong ghi ma may (TGDD 'JBL ... R640N', web khac khong ghi): trung het tu con lai thi la mot mon
    cua_minh = collections.defaultdict(list)
    for i, L in g.items():
        if any(x[0] in ('tz', 'tgdd') and x[1]['ok'] for x in L):
            for T in {tu_pk(x[1]['n']) for x in L if x[0] in ('tz', 'tgdd')}:
                cua_minh[L[0][2], L[0][3], T].append(i)
    for i, L in list(g.items()):
        if any(x[0] in ('tz', 'tgdd') for x in L):
            continue
        ung = {j for x in L for T in [tu_pk(x[1]['n'])] if len(T) > 1 for j in cua_minh.get((x[2], x[3], T), ())}
        if len(ung) == 1:
            M = g[ung.pop()]
            ma1, ma2 = set().union(*(x[4] for x in L)), set().union(*(x[4] for x in M))
            gia = min(x[1]['p'] for x in M if x[1]['ok'])
            if not (ma1 and ma2) and all(hop_so(a[5], b[5]) for a in L for b in M) and all(.65 <= x[1]['p'] / gia <= 1.55 for x in L):
                M += L
                ghep.them.append((M[0][1]['n'], [x[1]['n'] for x in L]))
                del g[i]
    for L in g.values():
        # ghep bac cau co the keo hai mon mau thuan vao mot nhom: bo ca nhom cho chac
        if all(hop_so(a[5], b[5]) and not khac_doi((a[1], a[4]), (b[1], b[4])) for a in L for b in L if a is not b):
            N.append(('PK', [(x[0], x[1]) for x in L]))
    ghep.hai = hai
    ra, ghep.don = [], []
    for loai, L in N:
        of = {}
        for x in L:
            nha, w = x[0], x[1]
            cu = of.get(nha)
            if not cu:
                of[nha] = dict(w, ma=list(w['ma']))
            else:  # cung nha nhieu ma (khac mau): lay gia thap nhat, gop ma de hoi ton
                if (w['ok'], -w['p']) > (cu['ok'], -cu['p']):
                    moi = dict(w, ma=list(w['ma']))
                    moi['phu'] = cu.get('phu', []) + [{k: v for k, v in cu.items() if k != 'phu'}]
                    of[nha] = moi
                else:
                    cu.setdefault('phu', []).append(w)
        minh = {k: w for k, w in of.items() if k in ('tz', 'tgdd')}
        if len(of) < 2:
            ghep.don.append({'L': loai, 'of': minh})
            continue
        # gia lech qua xa thi gan nhu chac chan ghep nham
        gia = [w['p'] for w in of.values()]
        giua = statistics.median(gia)
        of = {k: w for k, w in of.items() if .5 <= w['p'] / giua <= 1.9}
        if len(of) >= 2 and set(of) - {'tz', 'tgdd'}:  # phai co it nhat mot doi thu
            ra.append({'L': loai, 'of': of})
        else:
            ghep.don.append({'L': loai, 'of': minh})
    return ra


def quan_tam(w, loai):
    """Nhom hang Hung theo doi (29/12/2026). Trang web loc lai lan nua theo gia dang ghi."""
    n, b, p = w['n'].lower(), (w.get('b') or '').lower(), max(w['p'], w.get('pt') or 0)
    hang = b or n
    return bool(loai in CHI or re.search(r'garmin|apple|iphone|\bdji\b|\bsony\b|\bjbl\b', hang) or loai == 'DT' and p > 10e6 or loai == 'DH' and p > 3e6 or re.search(r'\bloa\b', n) and p > 2e6)


def tach_don(g):
    """Phu kien khong co nha khac de doi chieu: khac bo so trong ten (Encore 2 / Encore, 1 TX / 2 TX), hoac khac ten ma khac gia, thi la mon khac."""
    if g['L'] != 'PK':
        return [g]
    R = []
    for n, w in g['of'].items():
        for x in [w] + w.get('phu', []):
            x = {k: v for k, v in x.items() if k != 'phu'}
            so, ten = sorted(re.findall(r'\d+', x['n'])), chuan(x['n'])
            for q in R:
                if q['so'] == so and any(ten == t or x['p'] == p for t, p in q['co']):
                    break
            else:
                q = {'so': so, 'co': [], 'of': {}}
                R.append(q)
            q['co'].append((ten, x['p']))
            if n in q['of']:
                q['of'][n].setdefault('phu', []).append(x)
            else:
                q['of'][n] = x
    return [{'L': 'PK', 'of': q['of']} for q in R]


def ghep_het(dm):
    """Mon so duoc gia + mon quan tam chi TGDD, TopZone ban hoac chua ghep duoc voi nha khac (don = 1)."""
    N = ghep(dm)
    gan_giong(N, dm)
    dung = {(n, str(c)) for g in N for n, w in g['of'].items() if n in ('tz', 'tgdd') for x in [w] + w.get('phu', []) for c in x['ma']}
    D = [g for g in ghep.don if g['of']]
    co = dung | {(n, str(c)) for g in D for n, w in g['of'].items() for x in [w] + w.get('phu', []) for c in x['ma']}
    le = {}
    for n in ('tgdd', 'tz'):  # ten la khong nhan ra may gi: gop cac mau cung ten
        for w in dm[n]:
            if not any((n, str(c)) in co for c in w['ma']):
                of = le.setdefault((w['L'], ten_gon(w['n'], w['L']).lower()), {'L': w['L'], 'of': {}})['of']
                if n in of:
                    of[n].setdefault('phu', []).append(w)
                else:
                    of[n] = dict(w, ma=list(w['ma']))
    id_co = {ma_nhom(g) for g in N}
    for g in [h for g in D + list(le.values()) for h in tach_don(g)]:
        # bo ma da nam trong mon so duoc gia, bo mon web ngung ban
        of = {}
        for n, w in g['of'].items():
            L = sorted((x for x in [w] + w.get('phu', []) if x.get('ok') and not any((n, str(c)) in dung for c in x['ma'])), key=lambda x: x['p'])
            if L:
                of[n] = {**{k: v for k, v in L[0].items() if k != 'phu'}, 'phu': [{k: v for k, v in x.items() if k != 'phu'} for x in L[1:]]}
        if of and any(quan_tam(w, g['L']) for w in of.values()):
            h = {'L': g['L'], 'of': of, 'don': 1}
            if ma_nhom(h) not in id_co:
                id_co.add(ma_nhom(h))
                N.append(h)
    return N


def thay(f):
    """Doi ten file .tam thanh that; Dropbox hay giu file vua ghi nen thu lai toi da 15 giay."""
    for i in range(30):
        try:
            return os.replace(f + '.tam', f)
        except PermissionError:
            if i == 29:
                raise
            time.sleep(.5)


# ---------------------------------------------------------------- lich su gia
# Moi ngay mot file du-lieu/lich-su/<ngay>.json.gz: {nha: {ma: gia thap nhat trong ngay}}, chi ma dang ban.
LS = os.path.join(DATA, 'lich-su')
GIAWEB = os.environ.get('GIAWEB_HIST') or os.path.join(os.path.expanduser('~'), 'giaweb-tu-dong', 'repo', 'data', 'hist')


def doc_ls(ngay):
    f = os.path.join(LS, ngay + '.json.gz')
    return json.load(gzip.open(f, 'rt', encoding='utf-8')) if os.path.exists(f) else {}


def ghi_ls(ngay, moi):
    """Gop gia moi vao file cua ngay; quet lai trong ngay thi giu gia lan quet sau cung."""
    os.makedirs(LS, exist_ok=True)
    d = doc_ls(ngay)
    for nha, m in moi.items():
        c = d.setdefault(nha, {})
        c.update(m)
    f = os.path.join(LS, ngay + '.json.gz')
    with gzip.open(f + '.tam', 'wt', encoding='utf-8') as o:
        json.dump(d, o, separators=(',', ':'))
    thay(f)


def gia_theo_ma(L):
    ra = {}
    for w in L:
        if w.get('ok', 1):
            for c in w['ma']:
                ra[str(c)] = min(w['p'], ra.get(str(c), w['p']))
    return ra


def nap_giaweb():
    """Ngay nao tool nay khong quet ma giaweb co quet thi lay gia TGDD cua ngay do (chi doc)."""
    for f in sorted(os.listdir(GIAWEB)) if os.path.isdir(GIAWEB) else []:
        m = re.fullmatch(r'(\d{4}-\d\d-\d\d)-tgdd\.json\.gz', f)
        if m and 'tgdd' not in doc_ls(m[1]):
            j = json.load(gzip.open(os.path.join(GIAWEB, f), 'rt', encoding='utf-8'))
            if j.get('province') == TINH['mwg']:
                ghi_ls(m[1], {'tgdd': gia_theo_ma([{'ma': [x['c']], 'p': x['p'], 'ok': x['ok']} for x in j['items'] if x['c'] and x['p']])})


def ma_nhom(g):
    of = g['of']
    w = of.get('tgdd') or of.get('tz') or of.get('fpt') or of.get('cps') or of.get('vt')
    return hashlib.md5((g['L'] + str(w['ma'][0])).encode()).hexdigest()[:10]


def lich_su(N, nay):
    """-> (ngay dau tien co gia, {id: {nha: {'15': [thap nhat, cao nhat, so ngay co gia], '30': [...]}}}), tinh ca hom nay."""
    nap_giaweb()
    han = {k: (datetime.date.fromisoformat(nay) - datetime.timedelta(days=k - 1)).isoformat() for k in (15, 30)}
    co = sorted(f[:10] for f in os.listdir(LS) if re.fullmatch(r'\d{4}-\d\d-\d\d\.json\.gz', f)) if os.path.isdir(LS) else []
    H = {d: doc_ls(d) for d in co if han[30] <= d <= nay}
    ra = {}
    for g in N:
        o = {}
        for nha, w in g['of'].items():
            ma = {str(c) for x in [w] + w.get('phu', []) for c in x['ma']}
            # so dung mot ma mau voi chinh no: ma dang co gia hien tai va co nhieu ngay gia nhat (tron cac mau se bao giam nham)
            theo = [(c, {d: h[nha][c] for d, h in H.items() if c in h.get(nha, {})}) for c in sorted(ma)]
            c, gia = max((x for x in theo if x[1].get(nay) == w['p']), key=lambda x: (x[0] == w.get('mc'), len(x[1])), default=('', {}))
            t = {str(k): [min(v), max(v), len(v)] for k in (15, 30) if (v := [p for d, p in gia.items() if d >= han[k]])}
            if t and t['30'][2] > 1:
                truoc = max(d for d in gia if d < nay)
                t['t'] = [truoc, gia[truoc], c]  # gia lan quet ngay gan nhat truoc hom nay, de bao gia doi
                o[nha] = t
        if o:
            ra[ma_nhom(g)] = o
    return (co[0] if co else nay), ra


ERP = r'C:\Users\Admin\giaweb-tu-dong\radar-hist.json.gz'


def gia_erp():
    """Gia ERP gan nhat tung ma, doc tren may sieu thi. May khac khong co file nay thi tra ve None."""
    try:
        with gzip.open(ERP, 'rt', encoding='utf-8') as f:
            d = json.load(f)
        return {'dates': d['dates'], 'items': {c: {'h': v['h'][-1:]} for c, v in d['items'].items() if v.get('h')}}
    except (OSError, ValueError, KeyError, EOFError):
        return None


def noi_ma(mon, N):
    """x['me'] = ma hang moi mau cua mon tren TGDD, TopZone, trung ma ERP nen trang noi duoc gia ERP (Hung yeu cau 30/12/2026)."""
    theo = {ma_nhom(g): g for g in N}
    for x in mon:
        g = theo.get(x['id'])
        if g:
            x['me'] = sorted({str(c) for n in ('tz', 'tgdd') if n in g['of'] for y in [g['of'][n]] + g['of'][n].get('phu', []) for c in y['ma']})


def gia_ngay(mon, N, nay):
    """Gan x['g'] = {nha: [[tu ngay, den ngay, gia, so ngay co gia], ...]} 31 ngay gan nhat cho tab Gia thay doi.
    Theo dung mau dang ban; ngay thieu mau do thi muon gia mau khac, chi khi hai mau luon bang gia nhau (tron mau khac gia se bao giam nham)."""
    nap_giaweb()
    tu = (datetime.date.fromisoformat(nay) - datetime.timedelta(days=30)).isoformat()
    co = sorted(f[:10] for f in os.listdir(LS) if re.fullmatch(r'\d{4}-\d\d-\d\d\.json\.gz', f)) if os.path.isdir(LS) else []
    H = {nha: collections.defaultdict(dict) for nha in NHA}
    for d in co:
        if tu <= d <= nay:
            for nha, m in doc_ls(d).items():
                for c, p in m.items():
                    H[nha][c][d] = p
    theo = {ma_nhom(g): g for g in N}
    dem = 0
    for x in mon:
        if x['id'] not in theo:
            continue
        x['g'] = {}
        for nha, w in x['of'].items():
            v = theo[x['id']]['of'].get(nha)
            if not v:
                continue
            G = {c: H[nha][c] for y in [v] + v.get('phu', []) for c in map(str, y['ma']) if c in H[nha]}
            c = str(w.get('mc') or '')
            if c not in G:
                c = max((k for k in G if G[k].get(nay) == w['p']), key=lambda k: len(G[k]), default='')
            if not c:
                continue
            gia = {**G[c], nay: w['p']}
            rieng = dict(gia)
            for k in sorted(G, key=lambda k: -len(G[k])):
                chung = [d for d in G[k] if d in rieng]
                if k != c and chung and all(G[k][d] == rieng[d] for d in chung) and (len(chung) > 1 or set(G[k].values()) <= set(rieng.values())):
                    for d, p in G[k].items():
                        gia.setdefault(d, p)
            R = []
            for d in sorted(gia):
                if R and R[-1][2] == gia[d]:
                    R[-1][1], R[-1][3] = d, R[-1][3] + 1
                else:
                    R.append([d, d, gia[d], 1])
            if len(gia) > 1:
                x['g'][nha] = R
        dem += any(len(R) > 1 for R in x['g'].values())
    print(f'[lịch sử] {dem} món có đổi giá trong {len([d for d in co if tu <= d <= nay])} ngày có dữ liệu')


def gia_them(mon, dm, nay):
    """doc['gx']: moi mau dang ban tren TGDD, TopZone co doi gia trong 31 ngay ma khong nam trong mon (Hung yeu cau 31/12/2026: tab Gia thay doi phai du model).
    Chi de xem doi gia: khong hoi ton, khong tinh gia chot, khong lam anh. Cung ten va cung lich su gia thi gop mau."""
    tu = (datetime.date.fromisoformat(nay) - datetime.timedelta(days=30)).isoformat()
    ngay = sorted(f[:10] for f in os.listdir(LS) if re.fullmatch(r'\d{4}-\d\d-\d\d\.json\.gz', f) and tu <= f[:10] <= nay)
    H = {d: doc_ls(d) for d in ngay}
    # ma cua mon da hien dung gia thay doi; mau khac cua mon do ma lich su gia khac thi van phai hien
    co = collections.defaultdict(set)
    for x in mon:
        for c in x.get('me', []):
            for n in ('tz', 'tgdd'):
                co[n, c].add(tuple((g[0], g[1], g[2]) for g in x.get('g', {}).get(n, [])))
    ra = {}
    for n in ('tgdd', 'tz'):
        for w in dm[n]:
            if not w.get('ok'):
                continue
            c = str(w['ma'][0])
            gia = {d: h[n][c] for d, h in H.items() if c in h.get(n, {})}
            gia[nay] = w['p']
            R = []
            for d in sorted(gia):
                if R and R[-1][2] == gia[d]:
                    R[-1][1], R[-1][3] = d, R[-1][3] + 1
                else:
                    R.append([d, d, gia[d], 1])
            if len(R) < 2:
                continue
            if any(k and [x[2] for x in k[-len(R):]] == [x[2] for x in R] for k in co.get((n, c), ())):
                continue
            ten = ten_gon(w['n'], w['L']) if ('tz', c) not in co and ('tgdd', c) not in co else re.sub(r'\s*\|.*$', '', w['n']).strip()
            k = (w['L'], ten.lower(), tuple(x[2] for x in R))
            g = ra.setdefault(k, {'id': 'x' + hashlib.md5((w['L'] + c).encode()).hexdigest()[:9], 'gx': 1, 'n': ten, 'b': w.get('b') or '', 'L': w['L'], 'im': dc_anh(w['im'])[0] if w.get('im') else '', 'of': {}, 'g': {}})
            if n not in g['of']:
                g['of'][n] = {k: w[k] for k in ('p', 'l', 'u', 'km', 'pt') if k in w}
                g['g'][n] = R
    L = list(ra.values())
    print(f'[lịch sử] thêm {len(L)} món đổi giá ngoài danh sách so giá:', dict(collections.Counter(x['L'] for x in L)))
    return L


# ---------------------------------------------------------------- ton Da Nang
def dc_gon(s):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    return re.sub(r',?\s*(Thành phố|TP\.?|T\.P)?\s*Đà [Nn]ẵng.*$', '', s).strip(' ,')


def ton_mwg(nha, ma):
    """-> (danh sach [id, dia chi], co phai loi). TopZone hoi quay TopZone (site 16), TGDD hoi site 2."""
    j = json.loads(http(nha, API[nha] + '/Store/GetStoreByDeliveryPolicy', {'productCode': ma, 'provinceId': TINH['mwg'], 'wardId': 0, 'haveStock': True, 'haveStore': True, 'siteId': 16 if nha == 'tz' else 2}, tries=2))
    return [dc_gon(x.get('webAddress')) for x in ((j or {}).get('data') or {}).get('storeList') or [] if x.get('isStockAvailable')]


def ton_cps(i):
    d = cps_q('query S{shops_stock(productId:%d,provinceId:%d,prioritizeProvinceId:%d){province_id shops{province_id address}}}' % (i, TINH['cps'], TINH['cps']), True).get('shops_stock') or []
    return [dc_gon(s['address']) for q in d for s in q.get('shops') or [] if (s.get('province_id') or q.get('province_id')) == TINH['cps']]


def cps_gia(i):
    f = (cps_q('query P{product(id:%d,provinceId:%d){filterable{price special_price}}}' % (i, TINH['cps'])).get('product') or {}).get('filterable') or {}
    return int(f.get('special_price') or 0) or int(f.get('price') or 0), int(f.get('price') or 0)


def ton_fpt(w, sku, gia):
    j = json.loads(http('fpt', 'https://papi.fptshop.com.vn/gw/v1/public/bff-smart-api/order-promising/pick-up-at-shop', {'cityCode': TINH['fpt'], 'product': [{'quantity': 1, 'id': sku, 'name': w['n'], 'unit': 8, 'price': gia, 'isCheckInventory': True, 'categoryId': w.get('ng') or '01', 'codeType': '104', 'codeLabel': '9', 'unitName': 'Chiếc', 'whsCodeEndWith': '010'}], 'orderDoctotal': 0, 'isShowDetail': False}, hdr={'order-channel': '1', 'Accept': 'application/json'}, tries=2))
    if j.get('status') != 200:
        raise RuntimeError(str(j.get('message'))[:80])
    # FPT liet ke MOI cua hang, ke ca ma khong ton tai. pickupType 0 = co san tai cho; 1, 2, 3 = phai cho chuyen toi 1-5 ngay.
    return [dc_gon(x.get('displayAddress') or x.get('address')) for x in j.get('data') or [] if str(x.get('cityCode')) == TINH['fpt'] and x.get('pickupType') == 0]


def mang_nhan(w, v):
    """Gia lay theo mau v thi nhan, so suat, gia tai shop cung phai la cua mau v. mc = ma cua mau do."""
    km = {k: v[k] for k in ('km', 'pt', 'oo', 'tc', 'qt', 'gt', 'ph') if k in v}
    for k in ('km', 'pt', 'oo', 'tc', 'qt', 'gt', 'ph'):
        w.pop(k, None)
    w.update(km, mc=str(v['ma'][0]))


def hoi_ton(nha, w):
    """Dien w['st'] = 1 con / 0 het / None chua ro, w['ch'] = cua hang; gia lay dung mau dang con hang o Da Nang."""
    ung = [w] + w.get('phu', [])
    ch, tot, loi = [], None, 0
    try:
        if nha in ('tz', 'tgdd'):
            # tu mau re nhat tro len, mau dau tien con hang o Da Nang la gia ap dung
            for v in sorted((v for v in ung if v['ok']), key=lambda v: v['p'])[:10]:
                L = ton_mwg(nha, v['ma'][0])
                if L:
                    tot, ch = (v['p'], v['l'], v['u']), L
                    mang_nhan(w, v)
                    break
        elif nha == 'cps':
            ds = [m for v in ung for m in v['ma']][:8]
            for m in ds:
                time.sleep(.15)
                L = ton_cps(m)
                if L:
                    p, l = cps_gia(m) if len(ds) > 1 else (w['p'], w['l'])
                    if p >= GIA_MIN and (not tot or p < tot[0]):
                        tot, ch = (p, max(p, l), w['u']), L
        elif nha == 'fpt':
            for sku, p, l in sorted((m for v in ung for m in v['ma']), key=lambda m: m[1])[:6]:
                L = ton_fpt(w, sku, l or p)
                if L:
                    tot, ch = (p, max(p, l), w['u'].split('?')[0] + '?sku=' + sku), L
                    break
        else:
            return  # Viettel: web khong cho may hoi ton, nguoi xem tay
    except Exception as e:  # noqa
        loi = str(e)[:80]
    if tot:
        w['p'], w['l'], w['u'] = tot
        w['st'], w['ch'] = 1, ch[:40]
    elif not loi:
        w['st'] = 0
    else:
        w['loi'] = loi


# ---------------------------------------------------------------- anh
def ten_gon(n, loai):
    """Bo ten mau va phan sau dau | vi gia la gia thap nhat trong cac mau."""
    n = re.sub(r'\s*\|.*$', '', n).strip()
    if loai == 'DT' or loai == 'TB' and 'nano' not in n.lower():
        n = re.sub(r'(\d+\s*(?:GB|TB))\s+[^\d/]+$', r'\1', n)
    return n


def dc_anh(url):
    url = url if url.startswith('http') else 'https://cdn.tgdd.vn/' + url.lstrip('/')
    return url, hashlib.md5(url.encode()).hexdigest()[:12]


def tai_anh(url):
    url, ten = dc_anh(url)
    f = os.path.join(DATA, 'anh', ten + '.js')
    if os.path.exists(f):
        return ten
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=20) as r:
            b, ct = r.read(), r.headers.get_content_type()
        if not ct.startswith('image/') or len(b) < 1500 or len(b) > 1500000:
            return ''
        with open(f, 'w', encoding='ascii') as o:
            o.write('ANH(%s,"data:%s;base64,%s")' % (json.dumps(ten), ct, base64.b64encode(b).decode()))
        return ten
    except Exception:  # noqa
        return ''


def cap_nhat_km(f):
    """Chi hoi lai gia, Flash sale, so suat cua TGDD va TopZone cho cac mon da ghep (khoang 2 phut); chi hoi ton khi co mau khac re hon."""
    doc = doc_du_lieu(f)
    nay = datetime.datetime.now(VN)
    if doc['luc'][:10] != nay.date().isoformat():
        print('Giá đang có không phải của hôm nay, bấm Quét giá trước')
        return 1
    theo = {g_id: g for g in ghep_het(json.load(gzip.open(TAM, 'rt', encoding='utf-8'))) for g_id in [ma_nhom(g)]}
    can, moi = {'tz': {}, 'tgdd': {}}, {}
    for x in doc['mon']:
        for nha in can:
            w = theo.get(x['id'], {'of': {}})['of'].get(nha)
            if w and nha in x['of']:
                can[nha].update({str(c): x['L'] for y in [w] + w.get('phu', []) for c in y['ma']})
    def hoi(nha):
        C = can[nha]
        L = sorted(C)
        with cf.ThreadPoolExecutor(4) as ex:
            for P in ex.map(lambda l: mwg_theo_ma(nha, l), [L[i:i + 10] for i in range(0, len(L), 10)]):
                for p in P:
                    w = mon_mwg(nha, p, C.get(p.get('productPEId'), 'PK'))
                    if w:
                        moi[nha, w['ma'][0]] = w
        print(f'[{nha}] hỏi lại {len(L)} mã')

    with cf.ThreadPoolExecutor(2) as hai:  # hai web khac nhau nen hoi cung luc
        list(hai.map(hoi, can))
    viec = []
    for x in doc['mon']:
        for nha in can:
            w = theo.get(x['id'], {'of': {}})['of'].get(nha)
            if not w or nha not in x['of']:
                continue
            L = [moi[nha, str(c)] for y in [w] + w.get('phu', []) for c in y['ma'] if (nha, str(c)) in moi]
            if L:
                viec.append((nha, x['of'][nha], L))

    def chon(v):
        """Mon con hang: lay mau re nhat ma mau do con o Da Nang (mau da biet con hang thi khong hoi lai)."""
        nha, o, L = v
        L = sorted(L, key=lambda y: (not y['ok'], y['p'], y['ma'][0] != o.get('mc')))
        t = L[0]
        if o.get('st') == 1:
            t = None
            for y in [y for y in L if y['ok']][:10]:
                if y['ma'][0] == o.get('mc') or len(L) == 1:
                    t = y
                    break
                try:
                    C = ton_mwg(nha, y['ma'][0])
                except Exception:  # noqa  khong hoi duoc thi coi nhu chua biet, khong lay gia mau nay
                    continue
                time.sleep(.05)
                if C:
                    o['ch'] = C[:40]
                    t = y
                    break
        if not t:
            return 0  # khong ro mau nao con: giu gia cu
        cu = o['p']
        o.update({k: t[k] for k in ('n', 'p', 'l', 'u')})
        mang_nhan(o, t)
        return int(o['p'] != cu)

    with cf.ThreadPoolExecutor(6) as ex:
        doi = sum(ex.map(chon, viec))
    ghi_ls(nay.date().isoformat(), {nha: gia_theo_ma([w for (n, _), w in moi.items() if n == nha]) for nha in can})
    if doc.get('hsNgay') != nay.date().isoformat():  # HS-SV moi ngay chi can hoi mot lan
        lay_hssv(doc['mon'])
        doc['hsNgay'] = nay.date().isoformat()
    doc['pmh'] = gom_ma(doc['mon'])
    doc['lucKm'] = nay.isoformat(timespec='seconds')
    gia_ngay(doc['mon'], list(theo.values()), nay.date().isoformat())
    ghi_doc(f, doc)
    print(f"XONG: {sum('km' in w for x in doc['mon'] for w in x['of'].values())} giá online, {doi} giá đổi")
    return 0


def doc_du_lieu(f):
    s = open(f, encoding='utf-8').read()
    return json.loads(s[s.index('{'):s.rindex('}') + 1])


def ghi_doc(f, doc):
    with open(f + '.tam', 'w', encoding='utf-8') as o:
        o.write('window.DL=' + json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + ';')
    thay(f)


def giu_khoa():
    """Giu mot file khoa trong thu muc tam cua may; Windows tu nha khi chuong trinh dong."""
    import tempfile
    k = open(os.path.join(tempfile.gettempdir(), 'gia-5-nha.khoa'), 'a+')
    try:
        k.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(k.fileno(), msvcrt.LK_NBLCK, 1)
        else:  # dien thoai (Termux), may GitHub
            import fcntl
            fcntl.flock(k, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return k
    except OSError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ghep', action='store_true', help='dung lai danh muc lan truoc')
    ap.add_argument('--nha', nargs='+', choices=NHA, help='chi tai lai danh muc mot nha, cac nha khac dung lan truoc')
    ap.add_argument('--km', action='store_true', help='chi cap nhat gia, Flash sale, so suat TGDD va TopZone')
    ap.add_argument('--lich-su', action='store_true', help='chi tinh lai lich su gia vao du lieu dang co, khong hoi web')
    ap.add_argument('--loai', nargs='+', choices=['TB', 'MB', 'DT', 'DH', 'PK'], help='chi quet lai cac loai nay, loai khac giu nguyen du lieu dang co')
    ap.add_argument('--khong-ton', action='store_true', help='chi ghep, khong hoi ton (de thu)')
    ap.add_argument('--tu-dong', action='store_true', help='lich hang ngay: hom nay quet day du roi thi thoi')
    ap.add_argument('--khong-anh', action='store_true', help='chi ghi ten anh, khong tai (dien thoai quet, may khac tai anh sau)')
    a = ap.parse_args()
    if a.tu_dong:
        os.makedirs(DATA, exist_ok=True)
        sys.stdout = sys.stderr = open(os.path.join(DATA, 'tu-dong-log.txt'), 'w', encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
    khoa_quet = giu_khoa()
    if not khoa_quet:
        print('Đang có lượt quét khác chạy, thử lại sau')
        return 1
    os.makedirs(os.path.join(DATA, 'anh'), exist_ok=True)
    t0, bao = time.time(), {}
    f = os.path.join(DATA, 'du-lieu.js')
    if a.tu_dong and os.path.exists(f) and doc_du_lieu(f)['luc'][:10] == datetime.datetime.now(VN).date().isoformat():
        print('Hôm nay đã quét rồi')
        return 0
    if a.km:
        return cap_nhat_km(f)
    if a.lich_su:
        doc = doc_du_lieu(f)
        N = ghep_het(json.load(gzip.open(TAM, 'rt', encoding='utf-8')))
        doc['ls0'], h = lich_su(N, doc['luc'][:10])
        gia_ngay(doc['mon'], N, doc['luc'][:10])
        for x in doc['mon']:
            x['h'] = h.get(x['id'], {})
        noi_ma(doc['mon'], N)
        doc['gx'] = gia_them(doc['mon'], json.load(gzip.open(TAM, 'rt', encoding='utf-8')), doc['luc'][:10])
        ghi_doc(f, doc)
        print(f"Lịch sử từ {doc['ls0']}: {sum(bool(x['h']) for x in doc['mon'])}/{len(doc['mon'])} món có giá từ 2 ngày")
        return 0
    if a.loai:
        for d in (*MWG.values(), CPS, VT):
            for k in [k for k in d if k not in a.loai]:
                del d[k]
        FPT[:] = [x for x in FPT if x[0] in a.loai]
    if a.ghep:
        dm = json.load(gzip.open(TAM, 'rt', encoding='utf-8'))
    else:
        def lay(nha):
            t = time.time()
            for lan in range(3):  # mang chap chon: doi roi quet lai ca web do (01/01/2027 mat TGDD mot luot, anh ghi nham minh het hang)
                try:
                    L = {'tz': lambda: doc_mwg('tz'), 'tgdd': lambda: doc_mwg('tgdd'), 'fpt': doc_fpt, 'cps': doc_cps, 'vt': doc_vt}[nha]()
                    bao.pop(nha, None)
                    break
                except Exception as e:  # noqa
                    bao[nha] = str(e)[:120]
                    L = []
                    if isinstance(e, TuChoi) or lan == 2:
                        break
                    print(f'[{nha}] lỗi, quét lại lần {lan + 2}: {bao[nha]}')
                    time.sleep(CHO_LAI * (lan + 1))
            L = [w for w in L if w['p'] >= GIA_MIN]
            print(f'[{nha}] {len(L)} món, {dict(collections.Counter(w["L"] for w in L))}, {time.time() - t:.0f} giây {bao.get(nha, "")}')
            return L
        if a.nha:
            dm = json.load(gzip.open(TAM, 'rt', encoding='utf-8'))
            with cf.ThreadPoolExecutor(5) as ex:
                dm.update(zip(a.nha, ex.map(lay, a.nha)))
        else:
            with cf.ThreadPoolExecutor(5) as ex:
                dm = dict(zip(NHA, ex.map(lay, NHA)))
        if a.loai:
            cu = json.load(gzip.open(TAM, 'rt', encoding='utf-8'))
            dm = {n: [w for w in cu[n] if w['L'] not in a.loai] + [w for w in dm[n] if w['L'] in a.loai] for n in NHA}
        if a.tu_dong:  # chay tu dong ma thieu TGDD, TopZone thi khong ghi gi, lan sau quet lai
            try:
                so = doc_du_lieu(f).get('so') or {}
            except Exception:  # noqa
                so = {}
            thieu = [n for n in ('tgdd', 'tz') if len(dm[n]) < max(1, so.get(n, 0) * .6)]
            if thieu:
                print('LỖI: thiếu giá', ', '.join(thieu), 'nên giữ giá cũ, chờ quét lại', bao)
                return 1
        json.dump(dm, gzip.open(TAM, 'wt', encoding='utf-8'), ensure_ascii=False)
        try:
            ghi_ls(datetime.datetime.now(VN).date().isoformat(), {n: gia_theo_ma(dm[n]) for n in (a.nha or NHA) if dm[n]})
        except OSError as e:  # khong luu duoc lich su thi van quet tiep
            print('Chưa lưu được lịch sử giá hôm nay:', e)
    CAM.clear()
    N = [g for g in ghep_het(dm) if not a.loai or g['L'] in a.loai]
    print(f'Ghép được {sum("don" not in g for g in N)} món có từ 2 nhà bán, thêm {sum("don" in g for g in N)} món theo dõi chỉ mình bán:', dict(collections.Counter(g['L'] for g in N)))
    if a.khong_ton:
        return N
    # Hoi it nhat co the: hoi hang minh truoc, roi chi hoi doi thu nao re hon gia minh, tu re nhat tro len, gap nha con hang thi dung.
    dem, khoa = collections.Counter(), threading.Lock()
    nhip = {'tz': .05, 'tgdd': .05, 'cps': .4, 'fpt': .15}

    def hoi(n, w):
        hoi_ton(n, w)
        with khoa:
            dem[n, 'lỗi' if 'loi' in w else 'còn' if w['st'] else 'hết'] += 1
        time.sleep(nhip[n])

    def chay(viec, luong):
        with cf.ThreadPoolExecutor(luong) as ex:
            list(ex.map(lambda v: hoi(*v), viec))
    t = time.time()
    with cf.ThreadPoolExecutor(2) as ex:
        list(ex.map(lambda n: chay([(n, g['of'][n]) for g in N if n in g['of']], 6), ('tz', 'tgdd')))
    print(f'[tồn hàng mình] {time.time() - t:.0f} giây')
    t = time.time()
    # ngoi cho theo tung web: moi web toi da 2 (CellphoneS) hoac 3 (FPT) loi goi cung luc
    cho = {'cps': threading.Semaphore(2), 'fpt': threading.Semaphore(3)}

    def doi_thu(g):
        of = g['of']
        minh = [of[n]['p'] for n in ('tz', 'tgdd') if n in of and of[n].get('st') == 1]
        if not minh and g['L'] == 'PK' and not ({'tz', 'tgdd'} & set(of)):
            return  # phu kien minh khong ban: chi hien gia de xem
        chan = min(minh) if minh else 10 ** 12
        for n in sorted((n for n in ('cps', 'fpt') if n in of), key=lambda n: of[n]['p']):
            if of[n]['p'] >= chan:
                break
            with cho[n]:
                hoi(n, of[n])
            if of[n].get('st') == 1:
                chan = min(chan, of[n]['p'])
    # HS-SV hoi web minh, doi thu hoi web khac: chay cung luc
    hs = threading.Thread(target=lay_hssv, args=(N,))
    hs.start()
    mng = {}
    try:
        mng = doc_du_lieu(f).get('mng') or {}
    except Exception:  # noqa  chua co du lieu cu
        pass
    mw = threading.Thread(target=lambda: mng.update(ma_web(dict(mng))))
    if not a.loai:
        mw.start()
    with cf.ThreadPoolExecutor(5) as ex:
        list(ex.map(doi_thu, N))
    hs.join()
    if not a.loai:
        mw.join()
    print(f'[tồn đối thủ] {time.time() - t:.0f} giây')
    for n in ('tz', 'tgdd', 'cps', 'fpt'):
        c = {k: dem[n, k] for k in ('còn', 'hết', 'lỗi')}
        print(f'  {n}: {c}')
        if c['lỗi'] > sum(c.values()) * .1:
            bao[n] = f'không hỏi được tồn {c["lỗi"]} món' + (', ' + CAM[n] if n in CAM else '')
    ra = []
    for g in N:
        of = g['of']
        w = of.get('tgdd') or of.get('tz') or of.get('fpt') or of.get('cps') or of.get('vt')
        ra.append({**({'don': 1} if 'don' in g else {}), **({'gan': g['gan']} if 'gan' in g else {}), 'id': ma_nhom(g), 'n': ten_gon(w['n'], g['L']), 'b': w['b'], 'L': g['L'], 'im': (of.get('tgdd') or of.get('tz') or {}).get('im') or '',
                   'of': {n: {k: x[k] for k in ('n', 'p', 'l', 'u', 'st', 'ch', 'loi', 'km', 'pt', 'oo', 'tc', 'mc', 'hs', 'qt', 'gt', 'pm', 'ph') if k in x} for n, x in of.items()}})
    if len(ra) < (10 if a.loai else 50):
        print('LỖI: ghép được quá ít, giữ dữ liệu cũ', bao)
        return 1
    co = [x for x in ra if x['im']]
    with cf.ThreadPoolExecutor(6) as ex:
        for x, t in zip(co, ex.map(lambda x: dc_anh(x['im'])[1] if a.khong_anh else tai_anh(x['im']), co)):
            x['a'] = t
    cu = doc_du_lieu(os.path.join(DATA, 'du-lieu.js')) if a.loai else None
    giu = [x for x in cu['mon'] if x['L'] not in a.loai] if cu else []
    dung = {x.get('a') for x in ra + giu}
    for x in ra:
        if not x.get('im'):
            x.pop('im', None)
    for f in os.listdir(os.path.join(DATA, 'anh')):  # chi don anh do chinh tool nay tai ve
        if re.fullmatch(r'[0-9a-f]{12}\.js', f) and f[:-3] not in dung:
            os.remove(os.path.join(DATA, 'anh', f))
    try:
        ls0, h = lich_su(N, datetime.datetime.now(VN).date().isoformat())
    except Exception as e:  # noqa  lich su hong thi van phai co gia hom nay
        print('Lịch sử giá lỗi:', e)
        ls0, h = '', {}
    for x in ra:
        x['h'] = h.get(x['id'], {})
    try:
        gia_ngay(ra, N, datetime.datetime.now(VN).date().isoformat())
    except Exception as e:  # noqa
        print('Lịch sử giá theo ngày lỗi:', e)
    noi_ma(ra, N)
    if cu:
        cu['mon'], cu['so'] = giu + ra, {n: len(dm[n]) for n in NHA}
        cu['bao'].update(bao)
    doc = cu or {'ls0': ls0, 'luc': datetime.datetime.now(VN).isoformat(timespec='seconds'), 'so': {n: len(dm[n]) for n in NHA}, 'bao': bao, 'mon': ra}
    try:
        doc['pmd'] = noi_phieu(doc['mon'], dm)
    except Exception as e:  # noqa  khong noi duoc phieu thi gia van phai co
        print('Nối phiếu lỗi:', e)
    try:
        doc['gx'] = gia_them(doc['mon'], dm, doc['luc'][:10])
    except Exception as e:  # noqa
        print('Món đổi giá thêm lỗi:', e)
    doc['pmh'] = gom_ma(doc['mon'])
    if mng:
        doc['mng'] = mng
    if not a.loai:
        doc['hsNgay'] = doc['luc'][:10]
    ghi_doc(os.path.join(DATA, 'du-lieu.js'), doc)
    print(f'XONG sau {time.time() - t0:.0f} giây: {len(ra)} món, {sum(bool(x.get("a")) for x in ra)} ảnh', bao or '')
    return 0


if __name__ == '__main__':
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
