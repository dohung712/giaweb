# Kho anh rieng cua tool: chep anh cua toi da 300 mon nen day tu web cong ty vao data/anh.
# Chi dung so lieu cong khai (gia web, luot ban, ton web) de chon mon, khong dung gia ERP.
# Chay: python anhkho.py [thu muc data]. Ghi data/anh.json = {v, at, m: {duong dan anh tren web: ten file}}
import collections, datetime, hashlib, io, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

SO, SO_LON, NHOM, GIU = 300, 270, 40, 600      # tong so mon, so mon tu 2 trieu, toi da moi nhom hang, hang con duoc giu lai
DAN = re.compile(r'timerseo/\d+(-\d+x\d+(-\d+)?)?\.')   # anh dan san khuyen mai deu dat ten kieu nay, het chuong trinh la sai
BO = re.compile(r'thời trang|mắt kính|phần mềm|ốp lưng|miếng dán|dây đồng hồ|máy cũ', re.I)
D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
A = os.path.join(D, 'anh')
doc = lambda f: json.load(open(os.path.join(D, f), encoding='utf-8'))
nha = lambda im: im.startswith('http')          # may chu khac cho phep nhung anh thi khong can chep


def chon():
    ma, dung = collections.defaultdict(list), collections.defaultdict(set)
    for s in ('tgdd', 'dmx', 'tz'):
        for x in doc(s + '.json')['items']:
            ma[x['c']].append(x)
            if x.get('im'):
                dung[x['im']].add(x['c'])
    ton = doc('ton-dn.json')['items']
    try:
        cps = {c: v[0] for c, v in doc('cps.json')['m'].items()}
    except Exception:
        cps = {}
    ban = collections.defaultdict(list)
    for c, L in ma.items():
        ban[L[0]['g']].append(max(x.get('sd') or 0 for x in L))
    for g in ban:
        ban[g].sort()
    U = []
    for c, L in ma.items():
        L = [x for x in L if x.get('ok') and x.get('im')]
        if not L or any(nha(x['im']) for x in L):
            continue
        x = next((x for x in L if len(dung[x['im']]) == 1 and not DAN.search(x['im'])), None)   # bo anh dung chung nhieu mon
        if not x or x['l'] <= x['p'] or x['p'] < 500000 or BO.search(x['g']) or 'apple' in (x.get('b') or '').lower():
            continue
        if cps.get(c) and cps[c] <= x['p']:             # tool khong day mon CellphoneS re hon
            continue
        if x['p'] >= 2e6 and c not in ton:
            continue
        S = ban[x['g']]; sd = max(y.get('sd') or 0 for y in L)
        hot = sum(1 for v in S if v < sd) / max(1, len(S) - 1)
        n = len(ton.get(c) or [])                      # so sieu thi o Da Nang con mon nay
        # cung cach cham diem voi ham score() cua tool: ban chay, giam nhieu, con o nhieu noi
        U.append((.33 * hot + .22 * min(1, (1 - x['p'] / x['l']) / .3) + .15 * (1 if n >= 20 else .75 if n >= 8 else .4 if n >= 3 else .1), c, x))
    U.sort(key=lambda u: (-u[0], u[1]))
    return U


def tai(x):
    f = x['c'] + '-' + hashlib.sha1(x['im'].encode()).hexdigest()[:6] + '.webp'
    p = os.path.join(A, f)
    if os.path.exists(p):
        return x['im'], f
    for lan in range(3):
        try:
            u = 'https://cdn.tgdd.vn/' + urllib.parse.quote(x['im'])
            b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read()
            i = Image.open(io.BytesIO(b)); i.load()
            if min(i.size) < 300:
                return None
            i = i.convert('RGBA' if i.mode in ('RGBA', 'LA', 'P') else 'RGB')
            i.thumbnail((600, 600), Image.LANCZOS)
            i.save(p + '.tam', 'WEBP', quality=86, method=5); os.replace(p + '.tam', p); time.sleep(.1)
            return x['im'], f
        except Exception:
            time.sleep(1 + lan)
    return None


def main():
    os.makedirs(A, exist_ok=True)
    try:
        cu = doc('anh.json')['m']
    except Exception:
        cu = {}
    U = chon()
    if len(U) < SO:
        raise SystemExit('LOI: chi co %d mon hop, giu kho anh cu' % len(U))
    # mon dang co anh con trong nhom dau thi giu, de kho khong doi lien tuc
    U = [u for u in U[:GIU * 2] if u[2]['im'] in cu] + [u for u in U if u[2]['im'] not in cu]
    ra, dem = [], collections.Counter()
    for lon, het in ((True, SO_LON), (False, SO)):
        for _, c, x in U:
            if len(ra) >= het:
                break
            if (x['p'] >= 2e6) == lon and dem[x['g']] < NHOM and x['im'] not in {y['im'] for y in ra}:
                dem[x['g']] += 1; ra.append(x)
    with ThreadPoolExecutor(6) as p:
        m = dict(r for r in p.map(tai, ra) if r)
    if len(m) < len(ra) * .7:
        raise SystemExit('LOI: chi tai duoc %d/%d anh, giu kho anh cu' % (len(m), len(ra)))
    if m != cu:
        t = os.path.join(D, 'anh.json.tam')
        json.dump({'v': 1, 'at': datetime.datetime.now().isoformat(timespec='seconds'), 'm': m}, open(t, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        os.replace(t, os.path.join(D, 'anh.json'))
        for f in set(os.listdir(A)) - set(m.values()):    # chi don file do chinh script nay dat ten
            if re.fullmatch(r'\d+-[0-9a-f]{6}\.webp(\.tam)?', f):
                os.remove(os.path.join(A, f))
    print('kho anh xong: %d mon, moi %d, %d KB' % (len(m), len(set(m) - set(cu)), sum(os.path.getsize(os.path.join(A, f)) for f in m.values()) // 1024))
    return ra


if __name__ == '__main__':
    main()
