#!/usr/bin/env bash
# Dien thoai (Termux) quet gia 5 nha luc 6h30 roi dua len kho; may GitHub lam 20 anh. Chi dung gia web cong khai.
# Dung ban kho rieng (~/gia5nha-kho) nen khong vuong quet.sh. Tham so "lai": quet ca khi hom nay da co.
main() {
  export PATH="${PREFIX:-/data/data/com.termux/files/usr}/bin:$PATH" LANG=C.UTF-8 PYTHONIOENCODING=utf-8 GIT_TERMINAL_PROMPT=0
  export GIAWEB_HIST="$HOME/giaweb/data/hist"
  local kho="$HOME/gia5nha-kho" log="${NHAT_KY:-$HOME/giaweb-nhat-ky.txt}" py=python ngay lan tam pid="$HOME/.gia5nha.pid" cu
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
  if [ "$1" != lai ] && [ -f "gia5nha/du-lieu/soi-gia/$ngay.json" ]; then ghi 'Hom nay da co anh roi'; exit 0; fi
  ghi 'Bat dau quet gia 5 nha, khoang 20 den 40 phut'
  co_gia() { head -c 400 gia5nha/du-lieu/du-lieu.js 2>/dev/null | grep -q "\"luc\":\"$ngay"; }
  for lan in 1 2 3; do
    $py -B gia5nha/quet.py --tu-dong --khong-anh
    co_gia && break
    tail -n 3 gia5nha/du-lieu/tu-dong-log.txt >> "$log"; [ "$lan" = 3 ] && { ghi 'LOI: chua quet duoc gia hom nay'; exit 1; }; sleep $((lan * ${CHO:-60}))
  done
  tam=$(mktemp -d); mkdir -p "$tam/du-lieu/lich-su"
  cp gia5nha/du-lieu/du-lieu.js "$tam/du-lieu/"; cp "gia5nha/du-lieu/lich-su/$ngay.json.gz" "$tam/du-lieu/lich-su/" 2>/dev/null
  printf '{"ngay":"%s","may":"dien-thoai","luc":"%s"%s}\n' "$ngay" "$(date +%H:%M:%S)" "$([ "$1" = lai ] && echo ',"lam_lai":1')" > "$tam/yeu-cau.json"
  for lan in 1 2 3 4 5; do
    if lay; then
      cp -r "$tam/." gia5nha/ && git add gia5nha
      git -c user.name=giaweb-dien-thoai -c user.email=noreply@users.noreply.github.com commit -q -m "Gia 5 nha $ngay (dien thoai)"
      if git push -q origin HEAD:main 2>> "$log"; then ghi 'Da dua gia len, may GitHub dang lam anh'; rm -rf "$tam"; exit 0; fi
    fi
    sleep $((lan * ${CHO:-20}))
  done
  ghi 'LOI: khong dua len duoc GitHub (kiem tra mang, hoac ma GitHub het han)'; exit 1
}
main "$@"; exit
