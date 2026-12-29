#!/data/data/com.termux/files/usr/bin/bash
# Cai bo quet gia len dien thoai Android cu (Termux). Chay lai bao nhieu lan cung duoc.
[ -n "$PREFIX" ] && [ -d /data/data/com.termux ] || { echo 'Chi chay trong ung dung Termux.'; exit 1; }
KHO="$HOME/giaweb"; MA="$HOME/.giaweb-ma"; KHOA="$KHO/.git/dang-quet"; MAU='dien-thoai/quet5?\.sh|gia5nha/quet\.py|scrape\.py|doithu\.py'
[ -f "$HOME/giaweb-nhat-ky.txt" ] && { echo '--- Nhat ky lan truoc:'; tail -n 8 "$HOME/giaweb-nhat-ky.txt"; echo '---'; }
# Dang quet ma cai de len thi mat phan gia vua quet. Muon bo lan dang chay: bash cai.sh lai
if [ "$1" = lai ]; then pkill -9 -f "$MAU"; rm -f "$KHOA.pid"; rmdir "$KHOA" 2>/dev/null
elif [ -d "$KHOA" ] && pgrep -f "$MAU" >/dev/null; then echo 'Dien thoai DANG QUET, cu de yen, khong can cai lai. Muon quet lai tu dau: bash cai.sh lai'; exit 0; fi
echo '1/5 Cai phan mem...'
export DEBIAN_FRONTEND=noninteractive
pkg update -y -o Dpkg::Options::=--force-confold && pkg install -y -o Dpkg::Options::=--force-confold python git cronie || { echo 'Cai loi. Kiem tra mang roi chay lai.'; exit 1; }
echo '2/5 Tai bo quet gia...'
[ -d "$KHO/.git" ] || git clone -q --depth 1 https://github.com/dohung712/giaweb.git "$KHO" || exit 1
cd "$KHO" || exit 1
git fetch -q --depth 1 origin main && git reset -q --hard origin/main || exit 1
echo '3/5 Ma GitHub'
git config credential.helper "store --file $MA"
export GIT_TERMINAL_PROMPT=0
# Thu quyen ghi vao mot nhanh khong co that (--dry-run nen khong tao gi): kho vua co ban moi cung khong bi hieu nham la ma sai
thu_ma() { git push -q --dry-run origin HEAD:refs/heads/thu-ma 2>&1; }
loi=''
while :; do
  if [ -s "$MA" ]; then
    if loi=$(thu_ma); then break; fi
    case "$loi" in
      *'Authentication failed'*|*'Invalid username'*) echo '>> GitHub khong nhan ma nay: ma da xoa, het han hoac chep thieu.'; : > "$MA" ;;
      *403*|*denied*|*'not granted'*|*'not found'*) echo '>> Ma dung nhung CHUA CO QUYEN. Sua ma tren GitHub: Repository access chon giaweb, Contents chon Read and write. Roi dan lai.'; : > "$MA" ;;
      *) echo '>> Chua noi duoc GitHub, 10 giay nua thu lai. Khong can dan lai ma.'; printf '%s\n' "$loi" | sed 's#//[^@/]*@#//***@#' | tail -n 2; sleep 10; continue ;;
    esac
  fi
  read -rsp 'Dan ma GitHub (khong hien chu) roi bam Enter: ' m < "${TTY_VAO:-/dev/tty}" || { echo; echo 'Khong doc duoc ban phim. Chay lai: bash cai.sh'; exit 1; }; echo
  # Chi lay dung phan ma: dan du dau cach hay dan hai lan van nhan
  m=$(printf %s "$m" | grep -oE 'github_pat_[A-Za-z0-9]{22}_[A-Za-z0-9]{59}|ghp_[A-Za-z0-9]{36}' | head -n 1)
  [ -n "$m" ] || { echo '>> Chua thay ma trong phan vua dan. Ma bat dau bang github_pat_ , bam nut chep canh ma roi dan lai.'; continue; }
  (umask 077; printf 'https://x-access-token:%s@github.com\n' "$m" > "$MA"); unset m
done
echo 'Ma dung.'
echo '4/5 Dat lich 6h30, 7h15 va 22h...'
{ crontab -l 2>/dev/null | grep -v 'dien-thoai/quet5*\.sh'; echo "30 6 * * * $PREFIX/bin/bash $KHO/dien-thoai/quet5.sh >/dev/null 2>&1"; echo "15 7 * * * $PREFIX/bin/bash $KHO/dien-thoai/quet.sh >/dev/null 2>&1"; echo "0 22 * * * $PREFIX/bin/bash $KHO/dien-thoai/quet.sh >/dev/null 2>&1"; } | crontab -
mkdir -p "$HOME/.termux/boot"
printf '#!%s/bin/sh\ntermux-wake-lock\npgrep crond >/dev/null || crond\n' "$PREFIX" > "$HOME/.termux/boot/giaweb"; chmod +x "$HOME/.termux/boot/giaweb"
termux-wake-lock; pgrep crond >/dev/null || crond
[ "$(date +%z)" = +0700 ] || echo 'CHU Y: dien thoai chua de mui gio Viet Nam, lich se chay sai gio.'
echo '5/5 Quet thu lan dau, khoang 30 den 80 phut. Cu de man hinh nay...'
bash "$KHO/dien-thoai/quet.sh" && bash "$KHO/dien-thoai/quet5.sh" && echo 'XONG. Dien thoai se tu quet 6h30, 7h15 va 22h moi ngay.' || echo 'Chua xong. Chup man hinh nay gui Claude.'
