#!/usr/bin/env bash
# Dien thoai (Termux) quet gia 5 nha tu 6h30 roi dua len web. Chi dung gia web cong khai.
# Laptop lam 20 anh co gia ERP. "quet5.sh anh" (9h30): laptop chua lam thi nho may GitHub lam anh theo gia web.
# Dung ban kho rieng (~/gia5nha-kho) nen khong vuong quet.sh. Tham so "lai": quet ca khi hom nay da co.
main() {
  export PATH="${PREFIX:-/data/data/com.termux/files/usr}/bin:$PATH" LANG=C.UTF-8 PYTHONIOENCODING=utf-8 GIT_TERMINAL_PROMPT=0
  export GIAWEB_HIST="$HOME/giaweb/data/hist"
  local viec="$1" kho="$HOME/gia5nha-kho" log="${NHAT_KY:-$HOME/giaweb-nhat-ky.txt}" py=python ngay lan tam pid="$HOME/.gia5nha.pid" cu
  ngay=$(TZ=UTC-7 date +%F)
  ghi() { echo "$(date '+%d/%m %H:%M:%S') [5 nha] $*" | tee -a "$log"; }
  cu=$(cat "$pid" 2>/dev/null)
  if [ -n "$cu" ] && [ "$cu" != $$ ] && tr '\0' ' ' 2>/dev/null < "/proc/$cu/cmdline" | grep -q 'quet5\.sh'; then ghi 'Dang quet roi'; exit 3; fi
  echo $$ > "$pid"; trap 'rm -f "$pid"' EXIT
  command -v termux-wake-lock >/dev/null && termux-wake-lock
  if [ ! -d "$kho/.git" ]; then
    git clone -q --depth 1 --filter=blob:none --sparse https://github.com/dohung712/giaweb.git "$kho" && git -C "$kho" sparse-checkout set gia5nha || { ghi 'LOI: khong tai duoc kho'; exit 1; }
  fi
  cd "$kho" || exit 1
  git config credential.helper "store --file $HOME/.giaweb-ma"
  lay() { git fetch -q --depth 1 origin main && git reset -q --hard origin/main; }
  for lan in 1 2 3 4 5; do lay && break; [ "$lan" = 5 ] && { ghi 'LOI: khong ket noi duoc GitHub'; exit 1; }; sleep $((lan * ${CHO:-20})); done
  co_gia() { head -c 400 gia5nha/du-lieu/du-lieu.js 2>/dev/null | grep -q "\"luc\":\"$ngay"; }
  co_anh() { [ -f "gia5nha/du-lieu/soi-gia/$ngay.json" ]; }
  if [ "$viec" = anh ]; then
    co_anh && exit 0
    co_gia || { ghi 'Chua co gia hom nay nen chua lam anh'; exit 1; }
    for lan in 1 2 3 4 5; do
      if lay; then
        co_anh && exit 0
        printf '{"ngay":"%s","may":"dien-thoai","luc":"%s"}\n' "$ngay" "$(date +%H:%M:%S)" > gia5nha/yeu-cau.json; git add gia5nha/yeu-cau.json
        git -c user.name=giaweb-dien-thoai -c user.email=noreply@users.noreply.github.com commit -q -m "Nho lam anh $ngay (dien thoai)"
        if git push -q origin HEAD:main 2>> "$log"; then ghi 'Laptop chua lam anh, da nho may GitHub lam'; exit 0; fi
      fi
      sleep $((lan * ${CHO:-20}))
    done
    ghi 'LOI: khong dua len duoc GitHub'; exit 1
  fi
  if [ "$viec" != lai ] && co_gia; then exit 0; fi
  ghi 'Bat dau quet gia 5 nha, khoang 10 den 40 phut'
  [ "$viec" = lai ] && sed -i "1s/\"luc\":\"$ngay/\"luc\":\"2000-01-01/" gia5nha/du-lieu/du-lieu.js
  for lan in 1 2 3; do
    $py -B gia5nha/quet.py --tu-dong --khong-anh
    co_gia && break
    tail -n 3 gia5nha/du-lieu/tu-dong-log.txt >> "$log"; [ "$lan" = 3 ] && { ghi 'LOI: chua quet duoc gia hom nay'; exit 1; }; sleep $((lan * ${CHO:-60}))
  done
  tam=$(mktemp -d); mkdir -p "$tam/du-lieu/lich-su"
  cp gia5nha/du-lieu/du-lieu.js "$tam/du-lieu/"; cp "gia5nha/du-lieu/lich-su/$ngay.json.gz" "$tam/du-lieu/lich-su/" 2>/dev/null
  for lan in 1 2 3 4 5; do
    if lay; then
      if [ "$viec" != lai ] && co_gia; then ghi 'May khac da dua gia hom nay len roi'; rm -rf "$tam"; exit 0; fi
      cp -r "$tam/." gia5nha/ && git add gia5nha
      git -c user.name=giaweb-dien-thoai -c user.email=noreply@users.noreply.github.com commit -q -m "Gia 5 nha $ngay (dien thoai)"
      if git push -q origin HEAD:main 2>> "$log"; then ghi 'XONG: da dua gia 5 nha len web'; rm -rf "$tam"; exit 0; fi
    fi
    sleep $((lan * ${CHO:-20}))
  done
  ghi 'LOI: khong dua len duoc GitHub (kiem tra mang, hoac khoa tren GitHub bi xoa)'; exit 1
}
main "$@"; exit
