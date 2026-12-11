#!/bin/sh
# 周期越窗波形巡检。参数：
#   $1 周期 $2 占空 $3 改回周期(0=不改) $4 改回占空
#   $5 越窗段期望交付(0/1/-1) $6 收尾段期望交付(0/1/-1)
# 处置口径：环境 PWM_PERIOD_CLAMP=1 夹住仍交圈，=0 禁出成品；
# 未设环境变量时沿用 rtl/pwm_params.vh 里的 PWM_PERIOD_CLAMP 默认。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

DEFINE=""
if [ -n "${PWM_PERIOD_CLAMP:-}" ]; then
  DEFINE="-D PWM_PERIOD_CLAMP=$PWM_PERIOD_CLAMP"
fi

PERIOD="${1:-16}"
DUTY="${2:-6}"
RPERIOD="${3:-0}"
RDUTY="${4:-6}"
EFIRST="${5:-1}"
EFINAL="${6:-1}"

RTL="rtl/period_counter.v rtl/period_window.v rtl/duty_compare.v rtl/deadtime_insert.v rtl/edge_stamp.v rtl/mid_reload.v rtl/dual_channel.v rtl/fault_sticky.v rtl/batch_pack.v rtl/pwm_shaper.v rtl/pwm_top.v"

TMP="$OUT/window.$$"
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT INT TERM

iverilog -g2012 -I rtl $DEFINE -o "$TMP/window.vvp" $RTL tb/tb_pwm_window.v
vvp "$TMP/window.vvp" \
    +PERIOD="$PERIOD" +DUTY="$DUTY" \
    +RESTORE_PERIOD="$RPERIOD" +RESTORE_DUTY="$RDUTY" \
    +EXPECT_FIRST="$EFIRST" +EXPECT_FINAL="$EFINAL"
