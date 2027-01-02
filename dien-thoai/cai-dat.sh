#!/data/data/com.termux/files/usr/bin/bash
# Cai bo quet gia len dien thoai Android cu (Termux). Chay lai bao nhieu lan cung duoc.
[ -n "$PREFIX" ] && [ -d /data/data/com.termux ] || { echo 'Chi chay trong ung dung Termux.'; exit 1; }
nhac=''
KHO="$HOME/giaweb"; MA="$HOME/.giaweb-ma"; KHOA="$KHO/.git/dang-quet"; MAU='dien-thoai/quet5?\.sh|gia5nha/quet\.py|scrape\.py|doithu\.py'
[ -f "$HOME/giaweb-nhat-ky.txt" ] && { echo '--- Nhat ky lan truoc:'; tail -n 8 "$HOME/giaweb-nhat-ky.txt"; echo '---'; }
# Dang quet ma cai de len thi mat phan gia vua quet. Muon bo lan dang chay: bash cai.sh lai
if [ "$1" = lai ]; then pkill -9 -f "$MAU"; rm -f "$KHOA.pid"; rmdir "$KHOA" 2>/dev/null
elif [ -d "$KHOA" ] && pgrep -f "$MAU" >/dev/null; then echo 'Dien thoai DANG QUET, cu de yen, khong can cai lai. Muon quet lai tu dau: bash cai.sh lai'; exit 0; fi
echo '1/5 Cai phan mem...'
export DEBIAN_FRONTEND=noninteractive
pkg update -y -o Dpkg::Options::=--force-confold && pkg install -y -o Dpkg::Options::=--force-confold python git cronie openssh || { echo 'Cai loi. Kiem tra mang roi chay lai.'; exit 1; }
echo '2/5 Tai bo quet gia...'
[ -d "$KHO/.git" ] || git clone -q --depth 1 https://github.com/dohung712/giaweb.git "$KHO" || exit 1
cd "$KHO" || exit 1
git fetch -q --depth 1 origin main && git reset -q --hard origin/main || exit 1
echo '3/5 Cho phep dien thoai dua gia len web'
export GIT_TERMINAL_PROMPT=0
URL=https://github.com/dohung712/giaweb.git; SSHD="$HOME/.ssh"; CK="$SSHD/giaweb"
# Thu quyen ghi vao mot nhanh khong co that (--dry-run nen khong tao gi)
thu() { git push -q --dry-run origin HEAD:refs/heads/thu-ma 2>&1; }
git config credential.helper "store --file $MA"
if [ -s "$MA" ] && [ ! -f "$CK" ] && thu >/dev/null; then echo 'Ma GitHub cu van dung duoc.'; else
  mkdir -p "$SSHD"; chmod 700 "$SSHD"
  [ -f "$CK" ] || ssh-keygen -q -t ed25519 -N '' -C dien-thoai-quet-gia -f "$CK" || exit 1
  # Khoa may chu GitHub, lay tu api.github.com/meta
  echo '[ssh.github.com]:443 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl' > "$SSHD/giaweb-hosts"
  touch "$SSHD/config"; grep -q '^Host giaweb-github$' "$SSHD/config" || printf '\nHost giaweb-github\n  HostName ssh.github.com\n  Port 443\n  User git\n  IdentityFile %s\n  IdentitiesOnly yes\n  BatchMode yes\n  ConnectTimeout 20\n  UserKnownHostsFile %s\n' "$CK" "$SSHD/giaweb-hosts" >> "$SSHD/config"
  chmod 600 "$SSHD/config"
  git config --global "url.ssh://giaweb-github/dohung712/giaweb.git.pushInsteadOf" "$URL"
  p=0
  while :; do
    loi=$(thu) && break
    case "$loi" in
      *'read only'*) [ "$nhac" = doc ] || echo '>> Da thay khoa nhung chua tich "Allow write access". Xoa khoa do tren GitHub, them lai va TICH o nay.'; nhac=doc ;;
      *publickey*|*'not found'*|*denied*)
        if [ -z "$nhac" ]; then
          nhac=khoa
          printf '\n==== DONG KHOA (cong khai, gui qua Zalo cung duoc) ====\n\n'; cat "$CK.pub"
          printf '\n=======================================================\n1. Nhan giu dong bat dau bang ssh-ed25519, chon het dong, Copy.\n2. Mo trang nay (dien thoai hoac may tinh deu duoc):\n   https://github.com/dohung712/giaweb/settings/keys/new\n3. Title: dien thoai. Key: dan dong vua chep.\n4. TICH o "Allow write access", bam Add key.\nLam xong quay lai day, may tu nhan, khong can bam gi.\n'
        fi ;;
      *) echo '>> Chua noi duoc GitHub, dang thu lai...'; printf '%s\n' "$loi" | tail -n 2 ;;
    esac
    p=$((p+1)); [ $((p % 6)) = 0 ] && echo "  ... dang cho khoa tren GitHub"
    sleep "${CHO_KHOA:-10}"
  done
fi
echo 'Da duoc phep.'
echo '4/5 Dat lich...'
B="$PREFIX/bin/bash $KHO/dien-thoai"; X='>/dev/null 2>&1'
{ crontab -l 2>/dev/null | grep -v 'dien-thoai/quet5*\.sh'
  for g in '30 6' '0 7' '30 7' '15 8' '15 9'; do echo "$g * * * $B/quet5.sh $X"; done
  echo "30 9 * * * $B/quet5.sh anh $X"; echo "30 10 * * * $B/quet5.sh anh $X"; echo "15 7 * * * $B/quet.sh $X"; echo "0 22 * * * $B/quet.sh $X"; } | crontab -
mkdir -p "$HOME/.termux/boot"
printf '#!%s/bin/sh\ntermux-wake-lock\npgrep crond >/dev/null || crond\n' "$PREFIX" > "$HOME/.termux/boot/giaweb"; chmod +x "$HOME/.termux/boot/giaweb"
termux-wake-lock; pgrep crond >/dev/null || crond
[ "$(date +%z)" = +0700 ] || echo 'CHU Y: dien thoai chua de mui gio Viet Nam, lich se chay sai gio.'
# Mo san trang cho Termux chay khi tat man hinh
am start -a android.settings.IGNORE_BATTERY_OPTIMIZATION_SETTINGS >/dev/null 2>&1
echo '5/5 Quet thu lan dau. Cu de man hinh nay, cam sac...'
if bash "$KHO/dien-thoai/quet5.sh" lai; then
  echo 'XONG PHAN CHINH. Dien thoai se tu quet gia 5 nha tu 6h30 moi sang.'
  echo 'Dang quet not gia cho trang giaweb, 30 den 60 phut, de yen...'
  bash "$KHO/dien-thoai/quet.sh" && echo 'XONG HET.' || echo 'Phan giaweb chua xong, toi nay 22h may tu thu lai.'
else echo 'Chua xong. Chup man hinh nay gui Claude.'; fi
