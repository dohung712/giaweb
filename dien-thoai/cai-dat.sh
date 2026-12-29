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
until [ -s "$MA" ] && git push -q --dry-run origin HEAD:refs/heads/main; do
  rm -f "$MA"
  read -rsp 'Dan ma GitHub (khong hien chu) roi bam Enter: ' m < /dev/tty; echo
  (umask 077; printf 'https://x-access-token:%s@github.com\n' "$(printf %s "$m" | tr -d '[:space:]')" > "$MA"); unset m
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
