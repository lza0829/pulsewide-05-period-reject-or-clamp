#!/bin/sh
# 综合晒单：两种处置口径都要干净无锁存，任一见到锁存痕迹即判败。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
RTL="rtl/period_counter.v rtl/period_window.v rtl/duty_compare.v rtl/deadtime_insert.v rtl/edge_stamp.v rtl/mid_reload.v rtl/dual_channel.v rtl/fault_sticky.v rtl/batch_pack.v rtl/pwm_shaper.v rtl/pwm_top.v"

LOG="$OUT/synth.log"
: > "$LOG"

fail=0
for CLAMP in 0 1; do
  echo "=== 处置口径 PWM_PERIOD_CLAMP=$CLAMP ===" >> "$LOG"
  ROUND="$OUT/.synth_round"
  if ! yosys -Q -p "
    read_verilog -I rtl -D PWM_PERIOD_CLAMP=$CLAMP $RTL
    hierarchy -check -top pwm_top
    proc; opt; fsm; opt; memory; opt
    check -assert
    stat
  " > "$ROUND" 2>&1; then
    tee -a "$LOG" < "$ROUND" >/dev/null
    echo "SYNTH_FAIL yosys_error clamp=$CLAMP" | tee -a "$LOG"
    fail=1
    rm -f "$ROUND"
    continue
  fi
  cat "$ROUND" >> "$LOG"
  cat "$ROUND" > "$OUT/.synth_chk"
  rm -f "$ROUND"
  if grep -E '\$_DLATCH|\$dlatch' "$OUT/.synth_chk" >/dev/null 2>&1; then
    echo "SYNTH_FAIL latch_markers_present clamp=$CLAMP" | tee -a "$LOG"
    fail=1
  fi
  if grep -Ei "inferred latch|latches were inferred" "$OUT/.synth_chk" >/dev/null 2>&1; then
    echo "SYNTH_FAIL inferred_latch_wording clamp=$CLAMP" | tee -a "$LOG"
    fail=1
  fi
done
rm -f "$OUT/.synth_chk"

if [ "$fail" -ne 0 ]; then
  echo "SYNTH_FAIL" | tee -a "$LOG"
  exit 1
fi
echo "SYNTH_PASS no_latch_markers" | tee -a "$LOG"
