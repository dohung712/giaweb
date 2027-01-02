#!/usr/bin/env bash
# Dien thoai Android (Termux) quet gia web roi dua len kho giaweb. Lich: 7h15 va 22h.
# Chi dung toi gia web cong khai. Gia ERP do laptop dua len, script nay khong sua.
# Ca script nam trong ham main vi 'git reset' co the thay chinh file nay luc dang chay.
main() {
  export PATH="${PREFIX:-/data/data/com.termux/files/usr}/bin:$PATH" LANG=C.UTF-8 PYTHONIOENCODING=utf-8 GIT_TERMINAL_PROMPT=0
  cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
  local log="${NHAT_KY:-$HOME/giaweb-nhat-ky.txt}" khoa="$PWD/.git/dang-quet" tam="$PWD/.git/tam-gia" py=python r lan f cp='' cu_pid nhip=''
  ghi() { echo "$(date '+%d/%m %H:%M:%S') $*" | tee -a "$log"; }
  [ -f "$log" ] && [ "$(wc -l < "$log")" -gt 2000 ] && { tail -500 "$log" > "$log.moi"; mv "$log.moi" "$log"; }
  # Khoa ghi so tien trinh. Android hay tat ngang ung dung: tien trinh do khong con thi bo khoa cu
  if [ -d "$khoa" ]; then
    cu_pid=$(cat "$khoa.pid" 2>/dev/null)
    if [ -n "$cu_pid" ] && [ "$cu_pid" != $$ ] && [ -r "/proc/$cu_pid/cmdline" ] && tr '\0' ' ' 2>/dev/null < "/proc/$cu_pid/cmdline" | grep -q 'quet\.sh' && [ -z "$(find "$khoa" -maxdepth 0 -mmin +120)" ]; then
      ghi 'Dang quet roi, khong chay chong'; exit 3
    fi
    ghi 'Lan truoc bi tat giua chung, quet lai tu dau'; rmdir "$khoa"
  fi
  mkdir "$khoa" 2>/dev/null || { ghi 'Dang quet roi, khong chay chong'; exit 3; }
  echo $$ > "$khoa.pid"
  trap 'rm -f "$khoa.pid"; rmdir "$khoa" 2>/dev/null; [ -n "$nhip" ] && kill "$nhip" 2>/dev/null' EXIT
  # Dang mo man hinh thi moi phut bao mot dong de biet may con chay
  if [ -t 1 ]; then ( p=0; while sleep 60; do p=$((p+1)); echo "  ... dang quet, $p phut"; done ) & nhip=$!; fi
  command -v termux-wake-lock >/dev/null && termux-wake-lock
  ghi 'Bat dau'
  # Mang co the chua san sang: thu 5 lan
  for lan in 1 2 3 4 5; do git fetch -q --depth 1 origin main && break; [ "$lan" = 5 ] && { ghi 'LOI: khong ket noi duoc GitHub'; exit 1; }; sleep $((lan * ${CHO:-20})); done
  git reset -q --hard origin/main || { ghi 'LOI: khong lay duoc ban moi'; exit 1; }

  if [ -z "$BO_CPS" ]; then $py -u doithu.py --chi-doc >> "$log" 2>&1 & cp=$!; fi
  # shellcheck disable=SC2086
  $py -u scrape.py --force $QUET_THEM > "$khoa.txt" 2>&1; r=$?
  grep -E 'xong|LOI|giu du lieu|Error' "$khoa.txt" >> "$log"; rm -f "$khoa.txt"
  if [ -n "$cp" ]; then wait "$cp" && $py -u doithu.py --ghep >> "$log" 2>&1; fi
  $py -u trend.py data >> "$log" 2>&1

  if git diff --quiet -- data/tgdd.json && git diff --quiet -- data/dmx.json; then ghi "LOI: khong quet duoc TGDD va DMX (ma $r), giu gia cu"; exit 1; fi
  # Laptop doc file nay de biet dien thoai da quet du thi khoi quet lai
  [ "$r" = 0 ] && printf '{"v":1,"may":"dien-thoai","at":"%s"}\n' "$(TZ=UTC-7 date '+%Y-%m-%dT%H:%M:%S')+07:00" > data/may-quet.json

  # Cat rieng file vua doi, dat len tren ban moi nhat: laptop co day gia ERP cung luc cung khong vuong
  rm -rf "$tam"; mkdir -p "$tam"
  git status --porcelain -uall -- data | grep -v '^ D' | cut -c4- | while IFS= read -r f; do mkdir -p "$tam/$(dirname "$f")"; cp "$f" "$tam/$f"; done
  for lan in 1 2 3 4 5; do
    if git fetch -q --depth 1 origin main && git reset -q --hard origin/main; then
      cp -r "$tam/data" . && git add data
      # Bo lich su qua 60 ngay
      local cu; cu=$(date -d '60 days ago' +%F 2>/dev/null)
      [ -n "$cu" ] && for f in data/hist/20*; do [[ "$(basename "$f")" < "$cu" ]] && git rm -q -f "$f"; done
      git -c user.name=giaweb-dien-thoai -c user.email=noreply@users.noreply.github.com commit -q -m "Gia web $(date '+%Y-%m-%d %H:%M') (dien thoai)" 2>> "$log" || { ghi 'LOI: khong ghi duoc ban moi'; exit 1; }
      if git push -q origin HEAD:main 2>> "$log"; then ghi 'Da dua len link'; rm -rf "$tam"; git reflog expire --expire=now --all; git gc -q --prune=now 2>/dev/null; exit 0; fi
    fi
    sleep $((lan * ${CHO:-20}))
  done
  ghi 'LOI: khong dua len duoc GitHub (kiem tra mang, hoac khoa tren GitHub bi xoa)'; exit 1
}
main "$@"; exit
