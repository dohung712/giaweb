"""Doc trang chu ba web cua cong ty: chu de dang trang tri, chuong trinh dang chay, tu khoa duoc tim nhieu.
Chi doc trang cong khai, moi lan 3 trang. Ket qua: data/trend.json cho Agent Hoc trong tool gia."""
import datetime, html, json, os, re, sys, urllib.request

TRANG = {'tgdd': 'https://www.thegioididong.com/', 'dmx': 'https://www.dienmayxanh.com/', 'tz': 'https://www.topzone.vn/'}
# ten chu de tren web -> chu de trong tool
CHU_DE = [('noel', r'noel|xmas|christmas|giang-?sinh'), ('tet', r'tet|lunar|newyear-?lunar|xuan'), ('nam', r'new-?year|nam-?moi|countdown'),
          ('yeu', r'valentine'), ('nu', r'women|8-?3|20-?10|phu-?nu'), ('truong', r'back-?to-?school|b2s|tuu-?truong'), ('bf', r'black-?friday')]
VN = datetime.timezone(datetime.timedelta(hours=7))


def lay(url):
    r = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'vi'})
    with urllib.request.urlopen(r, timeout=30) as f:
        return f.read(4_000_000).decode('utf-8', 'replace')


def gon(s):
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()[:160]


def doc(k, s):
    anh = re.findall(r'(?:theme[-/]|images/theme/)([a-z0-9-]+)', s.lower())
    dem = {}
    for t in anh:
        for c, m in CHU_DE:
            if re.search(m, t):
                dem[c] = dem.get(c, 0) + 1
                break
    chu = max(dem, key=dem.get) if dem else ''
    if dem.get(chu, 0) < 3:
        chu = ''
    goc = TRANG[k].rstrip('/')
    ct, tin, co = [], [], set()
    for m in re.finditer(r'<a[^>]+href="(/(khuyen-mai|tin-tuc|tekzone)/[^"?#]+)"[^>]*>(.{0,2500}?)</a>', s, re.S):
        t = re.search(r'line-clamp-\d[^>]*>([^<]{12,300})<', m.group(3))
        if not t:
            continue
        t = gon(t.group(1))
        if t.lower() in co or (m.group(2) == 'tin-tuc' and len(t) < 40):
            continue
        co.add(t.lower())
        # tekzone gom ca tin lan chuong trinh: tieu de viet hoa la chuong trinh
        la_ct = m.group(2) == 'khuyen-mai' or (m.group(2) == 'tekzone' and t.upper() == t)
        (ct if la_ct else tin).append({'s': k, 't': t, 'u': goc + m.group(1)})
    g = s.replace('\\u003c', '<').replace('\\u003e', '>').replace('\\"', '"')
    tu = []
    for m in re.finditer(r'<li>\s*<a[^>]*>([^<]{3,60})</a>\s*</li>', g):
        t = gon(m.group(1)).lower()
        if t and t not in tu and t not in ('tekzone', 'giáo dục'):
            tu.append(t)
    return chu, ct[:24], tin[:10], tu[:60]


def main(ra):
    now = datetime.datetime.now(VN)
    d = {'v': 1, 'at': now.isoformat(timespec='seconds'), 'date': now.strftime('%Y-%m-%d'), 'chu_de': {}, 'ct': [], 'tin': [], 'tu': []}
    ok = 0
    for k, u in TRANG.items():
        try:
            c, ct, tin, tu = doc(k, lay(u))
        except Exception as e:  # noqa
            print(f'[trend {k}] LOI: {e}')
            continue
        ok += 1
        d['chu_de'][k] = c
        d['ct'] += ct
        d['tin'] += tin
        d['tu'] += [t for t in tu if t not in d['tu']]
    if not ok:
        print('[trend] khong doc duoc trang nao, giu du lieu cu')
        return 1
    with open(os.path.join(ra, 'trend.json'), 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
    print(f"[trend] xong: chu de {d['chu_de']}, {len(d['ct'])} chuong trinh, {len(d['tin'])} tin, {len(d['tu'])} tu khoa")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')))
