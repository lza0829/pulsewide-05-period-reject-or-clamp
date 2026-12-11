#!/bin/sh
# 处置口径开关：不带参数看当前口径；带 clamp / reject 切换口径。
#   sh scripts/set_policy.sh            # 看
#   sh scripts/set_policy.sh clamp      # 夹住仍交圈
#   sh scripts/set_policy.sh reject     # 禁出成品
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
case "${1:-show}" in
  clamp|夹住|夹住仍交圈) python3 -I -c "
import sys; sys.path.insert(0, '$ROOT')
from harness import period_policy as p
p.set_clamp(True)
print('处置口径：' + p.policy_name())" ;;
  reject|禁出|禁出成品) python3 -I -c "
import sys; sys.path.insert(0, '$ROOT')
from harness import period_policy as p
p.set_clamp(False)
print('处置口径：' + p.policy_name())" ;;
  show)
    python3 -I -c "
import sys; sys.path.insert(0, '$ROOT')
from harness import period_policy as p
print('处置口径：' + p.policy_name())
j = p.sample_judgment()
print('样本：' + j['sample'] + ' · 本圈' + j['label'] + ' · 终局灯' + ('亮' if j['verdict'] else '灭'))" ;;
  *) echo "用法: $0 [clamp|reject|show]" >&2; exit 2 ;;
esac
