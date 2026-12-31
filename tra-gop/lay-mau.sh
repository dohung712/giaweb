#!/usr/bin/env bash
# Chay mot lan tren dien thoai quet gia (Termux): lay mau trang tra cham roi dua len nhanh rieng tra-gop-mau, khong dung toi nhanh main.
main() {
  export PATH="${PREFIX:-/data/data/com.termux/files/usr}/bin:$PATH" LANG=C.UTF-8 PYTHONIOENCODING=utf-8 GIT_TERMINAL_PROMPT=0
  local g="${GOC:-https://raw.githubusercontent.com/dohung712/giaweb/tra-gop/tra-gop}" k="${KHO_GIT:-https://github.com/dohung712/giaweb.git}" t lan
  t=$(mktemp -d) || exit 1; trap 'rm -rf "$t"' EXIT
  echo '1/2 Dang doc trang tra cham, khoang vai phut...'
  curl -fsSL "$g/lay-mau.py" -o "$t/lay-mau.py" || { echo 'LOI: khong tai duoc bo lay mau'; exit 1; }
  python "$t/lay-mau.py" "$t/kho/mau" "$@" || echo 'Lay chua du, van gui phan da co.'
  [ -f "$t/kho/mau/nhat-ky.txt" ] || { echo 'LOI: chua lay duoc gi. Chup man hinh nay gui Claude.'; exit 1; }
  echo '2/2 Dang gui len GitHub...'
  cd "$t/kho" && git init -q && git checkout -q -b tra-gop-mau && git add mau || exit 1
  git -c user.name=giaweb-dien-thoai -c user.email=noreply@users.noreply.github.com commit -q -m "Mau trang tra cham $(date '+%F %H:%M')"
  for lan in 1 2 3; do
    git -c credential.helper="store --file $HOME/.giaweb-ma" push -q -f "$k" tra-gop-mau:tra-gop-mau && { echo 'XONG. Nhan Claude: da lay mau.'; exit 0; }
    sleep $((lan * 5))
  done
  echo 'LOI: khong gui duoc. Chup man hinh nay gui Claude.'; exit 1
}
main "$@"; exit
