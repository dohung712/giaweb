#!/usr/bin/env python3
"""Lay mau trang tra cham cua topzone.vn, thegioididong.com, dienmayxanh.com de biet web tinh tra gop bang API nao.
Chi doc trang cong khai: khong dang nhap, khong gui ho so, khong dat hang. Ket qua ghi vao thu muc truyen vao."""
import gzip, json, os, re, sys, time, urllib.parse, urllib.request

RA = sys.argv[1]
LINK = sys.argv[2] if len(sys.argv) > 2 else 'https://www.topzone.vn/tra-cham-tai-chinh?modelCode=370982&productCode=0131491005411&saleProgramId=524'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
API = {'www.topzone.vn': 'https://api.topzone.vn/gw/bus-topzone-tmdt/api', 'www.thegioididong.com': 'https://api.thegioididong.com/gw/bus-tgdd-tmdt/api', 'www.dienmayxanh.com': 'https://api.dienmayxanh.com/gw/bus-dmx-tmdt/api'}
TU = re.compile(r'installment|instalment|saleProgram|tra-cham|tra-gop|prepaid|loanTerm|interestRate|paymentMonth|monthlyPay|collectionFee', re.I)
# Chi goi duong dan doc du lieu; bo moi thu co the tao ho so, gui ma hay dat hang
DOC = re.compile(r'/(?:Get|List|Load|Search|Calc|Calculate)[A-Za-z]*$')
CAM = re.compile(r'otp|order|cart|submit|create|insert|update|delete|save|send|register|login|customer|voucher', re.I)
os.makedirs(RA, exist_ok=True)
NK = []


def noi(*a):
    s = ' '.join(map(str, a)); NK.append(s); print(s, flush=True)


def tai(url, body=None, web=None, tries=2):
    h = {'User-Agent': UA, 'Accept': '*/*', 'Accept-Language': 'vi'}
    if web:
        h.update({'Origin': web, 'Referer': web + '/'})
    d = None
    if body is not None:
        d = json.dumps(body).encode(); h['Content-Type'] = 'application/json; charset=utf-8'
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=d, headers=h), timeout=25) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()[:3000]
        except Exception as e:  # noqa
            loi = str(e); time.sleep(2 * (k + 1))
    return 0, loi.encode()


def ghi(ten, b):
    with gzip.open(os.path.join(RA, ten + '.gz'), 'wb', 9) as f:
        f.write(b)


js, duong = {}, {}


def doc_trang(ten, url):
    st, b = tai(url)
    noi('[trang]', ten, st, len(b)); ghi(ten + '.html', b)
    h = b.decode('utf-8', 'replace')
    for s in re.findall(r'(?:src|href)=["\']([^"\']+?\.js(?:\?[^"\']*)?)["\']', h) + re.findall(r'(static/chunks/[\w\-./%\[\]()]+?\.js)', h):
        u = urllib.parse.urljoin(url, '/_next/' + s if s.startswith('static/chunks') else s)
        if re.search(r'thegioididong|topzone|dienmayxanh|tgdd', urllib.parse.urlparse(u).netloc) and u not in js and len(js) < 90:
            js[u] = ''
            st, c = tai(u, tries=1)
            if st == 200:
                js[u] = c.decode('utf-8', 'replace')
            time.sleep(.1)
    return h


def main():
    p = urllib.parse.urlparse(LINK); q = dict(urllib.parse.parse_qsl(p.query))
    ma, sp, ct = q.get('modelCode', ''), q.get('productCode', ''), q.get('saleProgramId', '')
    may = p.netloc
    if may not in API:
        noi('Link phai la cua topzone.vn, thegioididong.com hoac dienmayxanh.com'); return 1
    h = doc_trang('tra-cham', LINK)
    doc_trang('tra-cham-khong-ma', LINK.split('&saleProgramId')[0])
    # Trang san pham va cung trang tra cham tren hai web kia: de biet ma chuong trinh lay o dau
    try:
        G = 'https://raw.githubusercontent.com/dohung712/giaweb/main/data/'
        for s, w in (('tz', 'www.topzone.vn'), ('tgdd', 'www.thegioididong.com'), ('dmx', 'www.dienmayxanh.com')):
            x = next((x for x in json.loads(tai(G + s + '.json')[1])['items'] if x['c'] == sp), None)
            if x:
                noi('[san pham]', s, x['i'], x['p'])
                doc_trang('sp-' + s, f'https://{w}/{x["u"]}?code={sp}')
                if w != may:
                    doc_trang('tra-cham-' + s, f'https://{w}/{p.path.strip("/")}?modelCode={x["i"].split("-")[0]}&productCode={sp}&saleProgramId={ct}')
    except Exception as e:  # noqa
        noi('danh muc gia:', e)
    n = 0
    for i, (u, c) in enumerate(js.items()):
        if TU.search(c):
            n += 1; ghi(f'js-{i:02d}', (u + '\n' + c).encode())
        for m in re.finditer(r'["\'`](?:\$\{[^}]*\})?/?(?:api/)?([A-Z][A-Za-z]+/[A-Z][A-Za-z]+)["\'`?]', c):
            duong.setdefault('/' + m.group(1), re.sub(r'\s+', ' ', c[max(0, m.start() - 250):m.end() + 250]))
    noi('[js]', len(js), 'tep,', n, 'tep co chu tra cham,', len(duong), 'duong dan API')
    ghi('api.json', json.dumps(duong, ensure_ascii=False, indent=1).encode())
    # Thu vai duong dan chi doc co ten lien quan
    thu = [d for d in duong if DOC.search(d) and not CAM.search(d) and re.search(r'install|instal|loan|finance|saleprogram|tragop|tracham|payment', d, re.I)][:12]
    so = lambda s: int(s) if s.isdigit() else s  # noqa
    body = {'modelCode': ma, 'productId': so(ma), 'productCode': sp, 'saleProgramId': so(ct), 'provinceId': 1020, 'wardId': 0, 'districtId': 0, 'siteId': 16 if 'topzone' in may else 2}
    for d in thu:
        a = API[may] + d
        for kieu, u, b in (('POST', a, body), ('GET', a + '?' + urllib.parse.urlencode(body), None)):
            st, r = tai(u, b, 'https://' + may, 1)
            noi('[api]', kieu, d, st, len(r)); ghi('kq-' + kieu + d.replace('/', '-'), r); time.sleep(.3)
    return 0 if h and js else 1


r = main()
open(os.path.join(RA, 'nhat-ky.txt'), 'w', encoding='utf-8').write(LINK + '\n' + '\n'.join(NK) + '\n')
sys.exit(r)
