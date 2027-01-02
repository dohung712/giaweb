"""Agent soi gia moi sang: 20 anh va bai tu danh sach theo doi, luu len Google Drive thu muc <ngay>-SoiGia.
Khong can laptop: dien thoai quet gia (dien-thoai/quet5.sh) -> may GitHub chay file nay voi --may-chu -> anh nam o ban phat hanh soigia-<ngay>.
Laptop (lich Windows): may GitHub da lam thi chi nhan ve; chua lam thi tu quet, tu lam anh, roi bao len kho de hom sau khong lam trung.
  --lam-lai  lam lai anh hom nay      --thu THU_MUC  luu vao thu muc thu, khong len Drive      --dua-ma  dua ma nguon moi len kho GitHub"""
import argparse, datetime, glob, http.server, json, os, re, secrets, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request

O = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(O, 'du-lieu')
NHO = os.path.join(DATA, 'soi-gia')
VN = datetime.timezone(datetime.timedelta(hours=7))
AN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
CHROME = [r'C:\Program Files\Google\Chrome\Application\chrome.exe', r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
          r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe']

KHO = os.path.join(os.path.expanduser('~'), 'giaweb-tu-dong', 'gia5nha-kho')  # ban sao kho GitHub tren laptop
PHAT = 'https://github.com/dohung712/giaweb/releases/download/soigia-'
PHONG = os.path.join(O, 'phong')


def nay():
    return datetime.datetime.now(VN).date().isoformat()


def ghi(*a):
    print(datetime.datetime.now(VN).strftime('%d/%m %H:%M:%S'), *a, flush=True)


def ngay_du_lieu(f=None):
    try:
        with open(f or os.path.join(DATA, 'du-lieu.js'), encoding='utf-8') as f:
            return re.search(r'"luc":\s*"(\d{4}-\d\d-\d\d)', f.read()).group(1)
    except (OSError, AttributeError):
        return ''


def quet():
    """Quet gia hom nay. Dang co luot quet khac, hoac mang chua vao thi cho roi thu lai."""
    het = time.time() + 75 * 60
    while ngay_du_lieu() != nay():
        ghi('Quét giá 5 nhà')
        subprocess.run([sys.executable.replace('pythonw', 'python'), '-B', os.path.join(O, 'quet.py'), '--tu-dong'], cwd=O, stdin=subprocess.DEVNULL, creationflags=AN)
        if ngay_du_lieu() == nay():
            break
        if time.time() > het:
            return False
        ghi('Chưa có giá hôm nay, 3 phút nữa thử lại')
        time.sleep(180)
    return True


def tim_drive():
    for o in 'DEFGHIJKLMNOPQRSTUVWXYZ':
        for g in ('My Drive', 'Drive của tôi'):
            for x in glob.glob(f'{o}:\\{g}\\01 Anh Truyền Thông') + glob.glob(f'{o}:\\{g}\\*\\01 Anh Truyền Thông'):
                return x
    return ''


def da_lam(ngay):
    """Gia tren anh lam gan nhat cua tung mon trong 7 ngay truoc (khong tinh hom nay)."""
    ra = {}
    for i in range(7, 0, -1):
        f = os.path.join(NHO, (datetime.date.fromisoformat(ngay) - datetime.timedelta(i)).isoformat() + '.json')
        if os.path.exists(f):
            with open(f, encoding='utf-8') as x:
                ra.update(json.load(x).get('mon', {}))
    return ra


def tat(p, ho_so):
    """Tat trinh duyet cua Agent, ke ca tien trinh da tach khoi tien trinh dau: chi nhung cai dung dung ho so tam nay."""
    if os.name != 'nt':
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        return shutil.rmtree(ho_so, ignore_errors=True)
    subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=AN)
    subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe' or Name='msedge.exe'\" | Where-Object { $_.CommandLine -like '*" + os.path.basename(ho_so) + "*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=AN)
    time.sleep(1)
    shutil.rmtree(ho_so, ignore_errors=True)


def trinh_duyet():
    return next((c for c in CHROME if os.path.exists(c)), None) or shutil.which('google-chrome') or shutil.which('chromium')


def lam_anh(tam):
    sys.path.insert(0, O)
    import quet as Q
    nguon = {x['a']: x['im'] for x in Q.doc_du_lieu(os.path.join(DATA, 'du-lieu.js'))['mon'] if x.get('a') and x.get('im')}
    os.makedirs(os.path.join(DATA, 'anh'), exist_ok=True)
    ma, kq, xong, mo = secrets.token_urlsafe(16), {}, threading.Event(), threading.Event()

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=O, **k)

        def log_message(self, *a):
            pass

        def do_GET(self):
            p = self.path.split('?')[0]
            if p in ('/da-lam.json', '/gia-erp'):
                d = da_lam(nay()) if p == '/da-lam.json' else Q.gia_erp()
                if d is None:
                    return self.send_error(404)
                b = json.dumps(d).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(b)))
                self.end_headers()
                return self.wfile.write(b)
            k = re.fullmatch(r'/du-lieu/anh/([0-9a-f]{12})\.js', p)
            if k and k[1] in nguon and not os.path.exists(os.path.join(DATA, 'anh', k[1] + '.js')):
                Q.tai_anh(nguon[k[1]])
            if re.fullmatch(r'/phong/[a-z-]+\.ttf', p):
                return super().do_GET()
            if p == '/theo-doi.json' and os.path.exists(os.path.join(DATA, 'theo-doi.json')):
                self.path = '/du-lieu/theo-doi.json'
            elif p != '/Gia-5-Nha.html' and not (p.startswith('/du-lieu/') and p.endswith('.js') and '..' not in p):
                return self.send_error(404)
            if ma in self.path:
                mo.set()
            super().do_GET()

        do_HEAD = None

        def do_POST(self):
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query))
            b = self.rfile.read(int(self.headers.get('Content-Length') or 0))
            if q.get('ma') != ma:
                return self.send_error(403)
            if u.path == '/luu':
                t = q.get('f', '')
                if not re.fullmatch(r'[^/\\:*?"<>|]+\.(jpg|txt)', t):
                    return self.send_error(400)
                d = os.path.join(tam, t)
                with open(d, 'wb') as f:
                    f.write(b)
            elif u.path == '/xong':
                kq.update(json.loads(b))
                xong.set()
            else:
                return self.send_error(404)
            self.send_response(204)
            self.end_headers()

    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        for lan in range(3):  # Chrome co luc tat ngay luc vua mo: 40 giay chua vao trang thi mo lai
            mo.clear()
            ho_so = tempfile.mkdtemp(prefix='soi-gia-chrome-')
            p = subprocess.Popen([trinh_duyet(), '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--do-not-de-elevate',
                                  '--user-data-dir=' + ho_so, f'http://127.0.0.1:{s.server_port}/Gia-5-Nha.html?soigia={ma}' + ('&phong=1' if os.path.isdir(PHONG) else '')], start_new_session=os.name != 'nt', stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=AN)
            try:
                if mo.wait(40):
                    if not xong.wait(600):
                        kq['hong'] = 'quá 10 phút chưa làm xong ảnh'
                    return kq
                ghi('Chrome chưa mở được trang, mở lại')
            finally:
                tat(p, ho_so)
        kq['hong'] = 'không mở được Chrome'
        return kq
    finally:
        s.shutdown()


def git(*a):
    return subprocess.run(['git', '-C', KHO, '-c', 'http.sslBackend=openssl', *a], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180, creationflags=AN)


def lay_kho():
    """Lay ban moi nhat cua kho GitHub ve laptop. Khong co mang hay chua co kho thi tra ve False."""
    try:
        return os.path.isdir(KHO) and git('fetch', '-q', '--depth', '1', 'origin', 'main').returncode == 0 and git('reset', '-q', '--hard', 'origin/main').returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def day_kho(viec, loi_nhan):
    """viec(thu muc gia5nha) chep file vao, roi dua len kho. Co may khac vua day thi lam lai tren ban moi."""
    for i in range(4):
        if lay_kho():
            viec(os.path.join(KHO, 'gia5nha'))
            git('add', '-A', 'gia5nha')
            if git('diff', '--cached', '--quiet').returncode == 0:
                return True
            if git('commit', '-q', '-m', loi_nhan).returncode == 0 and git('push', '-q', 'origin', 'HEAD:main').returncode == 0:
                return True
        time.sleep(10 * (i + 1))
    ghi('Chưa đưa được lên kho GitHub, lần sau thử lại')
    return False


def chep(tu, den):
    os.makedirs(os.path.dirname(den), exist_ok=True)
    shutil.copyfile(tu, den)


def doc_dau(goc, ngay):
    try:
        with open(os.path.join(goc, 'soi-gia', ngay + '.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def bao_kho(ngay):
    """Laptop tu lam: dua gia, lich su gia, danh sach mon da lam (khong co ghi chu noi bo) len kho."""
    d = doc_dau(DATA, ngay)

    def viec(g):
        chep(os.path.join(DATA, 'du-lieu.js'), os.path.join(g, 'du-lieu', 'du-lieu.js'))
        for f in os.listdir(os.path.join(DATA, 'lich-su')):
            if f.endswith('.json.gz'):
                chep(os.path.join(DATA, 'lich-su', f), os.path.join(g, 'du-lieu', 'lich-su', f))
        os.makedirs(os.path.join(g, 'du-lieu', 'soi-gia'), exist_ok=True)
        with open(os.path.join(g, 'du-lieu', 'soi-gia', ngay + '.json'), 'w', encoding='utf-8') as f:
            # kho cong khai: mon lay gia ERP thi chi ghi gia web, khong de gia ERP doc duoc
            json.dump({'luc': d['luc'], 'may': 'laptop', 'n': d['n'], 'mon': {**d['mon'], **d.get('web', {})}}, f)
        theo_doi(g)
    return day_kho(viec, f'Gia 5 nha {ngay} (laptop)')


def theo_doi(g):
    f = os.path.join(DATA, 'theo-doi.json')
    if os.path.exists(f):
        chep(f, os.path.join(g, 'du-lieu', 'theo-doi.json'))


def dua_ma():
    """Dua ma nguon len kho cong khai. Dung lai neu thay thu giong khoa hay mat khau."""
    F = ['Gia-5-Nha.html', 'quet.py', 'soi-gia.py']
    for f in F:
        with open(os.path.join(O, f), encoding='utf-8') as x:
            if re.search(r'sbp_\w{8}|eyJ[\w-]{10}|gh[ps]_\w{8}|github_pat_\w{4}|password\s*=|(?<!\w)secret\s*=|\w@gmail', re.sub(r"re\.search\(r'sbp_.*", '', x.read())):
                ghi('DỪNG: file', f, 'có chỗ giống khóa hoặc mật khẩu')
                return 1

    def viec(g):
        for f in F:
            chep(os.path.join(O, f), os.path.join(g, f))
        for f in os.listdir(os.path.join(DATA, 'lich-su')):
            if f.endswith('.json.gz') and not os.path.exists(os.path.join(g, 'du-lieu', 'lich-su', f)):
                chep(os.path.join(DATA, 'lich-su', f), os.path.join(g, 'du-lieu', 'lich-su', f))
        theo_doi(g)
    return 0 if day_kho(viec, 'Gia 5 nha: ma nguon moi') else 1


def nhan_gia(kd, ngay):
    """Kho GitHub da co gia hom nay (dien thoai quet) ma laptop chua co thi lay ve, khoi quet lai."""
    if ngay_du_lieu(os.path.join(kd, 'du-lieu.js')) == ngay and ngay_du_lieu() != ngay:
        sys.path.insert(0, O)
        import quet as Q
        import concurrent.futures as cf
        T = [x for x in Q.doc_du_lieu(os.path.join(kd, 'du-lieu.js'))['mon'] if x.get('im') and not os.path.exists(os.path.join(DATA, 'anh', x['a'] + '.js'))]
        os.makedirs(os.path.join(DATA, 'anh'), exist_ok=True)
        with cf.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda x: Q.tai_anh(x['im']), T))
        for f in os.listdir(os.path.join(kd, 'lich-su')):
            chep(os.path.join(kd, 'lich-su', f), os.path.join(DATA, 'lich-su', f))
        chep(os.path.join(kd, 'du-lieu.js'), os.path.join(DATA, 'du-lieu.js.tam'))
        Q.thay(os.path.join(DATA, 'du-lieu.js'))
        ghi(f'Đã nhận giá hôm nay từ kho, tải thêm {len(T)} ảnh sản phẩm')


def nhan_ve(ngay):
    """May GitHub da lam anh hom nay: lay gia moi cho tool, va chep anh vao Drive neu Drive chua co."""
    kd = os.path.join(KHO, 'gia5nha', 'du-lieu')
    d = doc_dau(kd, ngay)
    nhan_gia(kd, ngay)
    # tap lenh Google lay anh ve Drive moi 15 phut; cho du 1 gio roi moi chep thay de khong bi hai ban
    tuoi = (datetime.datetime.now(VN) - datetime.datetime.fromisoformat(d['luc'])).total_seconds()
    goc = tim_drive()
    den = os.path.join(goc, ngay + '-SoiGia') if goc else ''
    if goc and not os.path.isdir(den) and tuoi > 3600:
        os.makedirs(den)
        for a, ten in d['file']:
            with urllib.request.urlopen(PHAT + ngay + '/' + a, timeout=60) as x, open(os.path.join(den, ten), 'wb') as f:
                shutil.copyfileobj(x, f)
        ghi(f"Đã chép {d['n']} ảnh máy GitHub làm vào {den}")
    if goc and os.path.isdir(den):
        with open(os.path.join(NHO, ngay + '.json'), 'w', encoding='utf-8') as f:
            json.dump({**d, 'den': den, 'file': [t for _, t in d['file']]}, f, ensure_ascii=False)
        return 0
    return 2  # chua len Drive: luot sau xem lai


def may_chu(lam_lai):
    """Chay tren may GitHub: lam anh vao thu muc ra/, ten ngan 01.jpg... vi ban phat hanh khong nhan ten co dau cach."""
    ngay = nay()
    if doc_dau(DATA, ngay) and not lam_lai:
        ghi('Hôm nay đã có ảnh rồi')
        return 0
    if ngay_du_lieu() != ngay:
        ghi('LỖI: dữ liệu giá không phải của hôm nay')
        return 1
    ra, tam = os.path.join(O, 'ra'), tempfile.mkdtemp()
    kq = lam_anh(tam)
    if kq.get('hong') or not kq.get('n'):
        ghi('LỖI:', kq.get('hong') or 'không món nào đạt')
        return 1
    os.makedirs(ra)
    F = []
    for i, t in enumerate(sorted(os.listdir(tam), key=lambda t: (t.endswith('.txt'), t))):
        a = 'bai-viet.txt' if t.endswith('.txt') else f'{i + 1:02}.jpg'
        shutil.move(os.path.join(tam, t), os.path.join(ra, a))
        F.append([a, t])
    with open(os.path.join(NHO, ngay + '.json'), 'w', encoding='utf-8') as f:
        json.dump({'luc': datetime.datetime.now(VN).isoformat(timespec='seconds'), 'may': 'github', 'n': kq['n'], 'mon': kq['mon'], 'file': F}, f, ensure_ascii=False)
    ghi(f"XONG {kq['n']} ảnh, {len(kq['loi'])} lỗi")
    for x in kq['loi']:
        print('::warning::' + x)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lam-lai', action='store_true')
    ap.add_argument('--thu', metavar='THU_MUC')
    ap.add_argument('--may-chu', action='store_true', help='chay tren may GitHub')
    ap.add_argument('--dua-ma', action='store_true', help='dua ma nguon len kho GitHub')
    ap.add_argument('--nhat-ky', action='store_true', help='ghi ra file thay vi man hinh (lich Windows)')
    a = ap.parse_args()
    os.makedirs(NHO, exist_ok=True)
    if a.nhat_ky:
        f = os.path.join(NHO, 'nhat-ky.txt')
        cu = open(f, encoding='utf-8').read().splitlines()[-300:] if os.path.exists(f) else []
        with open(f, 'w', encoding='utf-8') as x:
            x.write('\n'.join(cu + ['']))
        sys.stdout = sys.stderr = open(f, 'a', encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
    khoa = open(os.path.join(tempfile.gettempdir(), 'soi-gia.khoa'), 'a+')
    try:
        if os.name != 'nt':
            raise ImportError
        import msvcrt
        khoa.seek(0)
        msvcrt.locking(khoa.fileno(), msvcrt.LK_NBLCK, 1)
    except ImportError:
        pass
    except OSError:
        ghi('Agent đang chạy rồi')
        return 0
    if a.may_chu:
        return may_chu(a.lam_lai)
    if a.dua_ma:
        return dua_ma()
    ngay = nay()
    dau = os.path.join(NHO, ngay + '.json')
    cu = json.load(open(dau, encoding='utf-8')) if os.path.exists(dau) else None
    if cu and not a.lam_lai and not a.thu:
        return 0
    if not a.lam_lai and not a.thu and lay_kho():
        kg = os.path.join(KHO, 'gia5nha')
        for _ in range(20):  # dien thoai vua gui gia, may GitHub dang lam anh: cho toi da 10 phut
            if doc_dau(os.path.join(kg, 'du-lieu'), ngay) or not (os.path.exists(os.path.join(kg, 'yeu-cau.json')) and json.load(open(os.path.join(kg, 'yeu-cau.json'), encoding='utf-8')).get('ngay') == ngay):
                break
            time.sleep(30)
            lay_kho()
        if (doc_dau(os.path.join(kg, 'du-lieu'), ngay) or {}).get('may') == 'github':
            return nhan_ve(ngay)
        # gia cac ngay may khac da lam: chep ve de khong lam trung mon gia khong doi
        for f in os.listdir(os.path.join(kg, 'du-lieu', 'soi-gia')) if os.path.isdir(os.path.join(kg, 'du-lieu', 'soi-gia')) else []:
            if not os.path.exists(os.path.join(NHO, f)):
                chep(os.path.join(kg, 'du-lieu', 'soi-gia', f), os.path.join(NHO, f))
        cu = doc_dau(DATA, ngay)
        nhan_gia(os.path.join(kg, 'du-lieu'), ngay)
    if not quet():
        ghi('LỖI: không quét được giá hôm nay, chưa làm ảnh')
        return 1
    if nay() != ngay:
        return 1
    tam = a.thu or tempfile.mkdtemp(prefix='soi-gia-')
    try:
        kq = lam_anh(tam)
        if kq.get('hong') or not kq.get('n'):
            ghi('LỖI: không làm được ảnh:', kq.get('hong') or 'không món nào đạt')
            return 1
        if a.thu:
            ghi(f"Thử xong {kq['n']} ảnh", kq['loi'])
            print(kq['bc'])
            return 0
        goc = tim_drive()
        for _ in range(20):  # may vua mo thi o Drive len cham
            if goc:
                break
            time.sleep(30)
            goc = tim_drive()
        if not goc:
            ghi('LỖI: chưa thấy ổ Google Drive, lần chạy sau thử lại')
            return 1
        den = os.path.join(goc, ngay + '-SoiGia')
        T = sorted(os.path.relpath(os.path.join(r, f), tam) for r, _, F in os.walk(tam) for f in F)
        for t in T:
            d = os.path.join(den, t)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copyfile(os.path.join(tam, t), d)
            if os.path.getsize(d) != os.path.getsize(os.path.join(tam, t)):
                raise OSError('chép chưa đủ ' + t)
        for t in set(x for x in (cu or {}).get('file', []) if isinstance(x, str)) - set(T):  # lam lai: chi bo anh chinh Agent tao luc truoc
            x = os.path.join(den, t)
            if os.path.exists(x):
                os.remove(x)
                if os.path.dirname(x) != den and not os.listdir(os.path.dirname(x)):
                    os.rmdir(os.path.dirname(x))
        with open(os.path.join(NHO, ngay + '.txt'), 'w', encoding='utf-8-sig') as f:
            f.write(f"SOI GIÁ {ngay}. NỘI BỘ, không gửi khách.\n{kq['n']} ảnh ở {den}\n" + ''.join('Lưu ý: ' + b + '\n' for b in kq['bao'] + kq['loi']) + kq['bc'] + '\n')
        with open(dau, 'w', encoding='utf-8') as f:
            json.dump({'luc': datetime.datetime.now(VN).isoformat(timespec='seconds'), 'n': kq['n'], 'den': den, 'mon': kq['mon'], 'web': kq.get('web', {}), 'file': T}, f, ensure_ascii=False)
        ghi(f"XONG: {kq['n']} ảnh vào {den}", *kq['bao'], *kq['loi'])
        bao_kho(ngay)
        return 0
    finally:
        if not a.thu:
            shutil.rmtree(tam, ignore_errors=True)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:  # noqa
        ghi('LỖI:', type(e).__name__, e)
        sys.exit(1)
