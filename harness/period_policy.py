"""周期越窗处置口径：一处判定，三页共用。

判定结果按样本给出：
  in_window  周期设定是否落在合法窗口
  deliver    本圈是否交出可作成品的高低轮换
  verdict    终局并读亮/灭
  label      周期刻度页的未交付/可交付标记

两种口径（禁出 / 夹住）只改变越窗样本的交付结论，合法对照一律交付。
口径与当前写入的样本都落盘，冷启动后仍认同一套；切换后三页判定同刻换面。
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data" / "fixtures" / "period_window_cases.txt"
STATE = ROOT / "data" / "runs" / "period_policy.json"
POLICY_DIR = ROOT / "policies"
ACTIVE_FILE = POLICY_DIR / "active_period_policy"
CLAMP_MARK = POLICY_DIR / "period_clamp" / "selected"
REJECT_MARK = POLICY_DIR / "period_reject" / "selected"

# 合法窗口与 rtl/pwm_params.vh 保持一致
PERIOD_MIN = 2
PERIOD_MAX = 64

POLICY_ENV = "PWM_PERIOD_CLAMP"
DEFAULT_CASE = {
    "name": "合法对照",
    "period": 16,
    "duty": 6,
    "restore_period": 0,
    "restore_duty": 0,
}

_TRUTHY = ("1", "true", "on", "yes", "clamp", "period_clamp", "夹住", "夹住仍交圈")
_FALSY = ("0", "false", "off", "no", "reject", "period_reject", "禁出", "禁出成品")


def _stored() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_state(patch: dict) -> None:
    st = _stored()
    st.update(patch)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")


def _parse_switch(text: str) -> bool | None:
    token = (text or "").strip().lower()
    if token in _TRUTHY:
        return True
    if token in _FALSY:
        return False
    return None


def _dir_mtime(dir_path: Path) -> float:
    """策略目录里“被选中”的痕迹时间；初始空桩目录不算痕迹。"""
    newest = 0.0
    if not dir_path.is_dir():
        return newest
    for p in dir_path.iterdir():
        if not p.is_file():
            continue
        if p.name == ".gitkeep":
            continue
        if p.name == "axes.txt":
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            # 原始空桩字样不算选取；有人把 axes.txt 改成口径名才算。
            if "策略空桩" in text and _parse_switch(text) is None:
                continue
        newest = max(newest, p.stat().st_mtime)
    return newest


def _marker_choice() -> bool | None:
    """策略空桩目录的选取痕迹：哪一侧目录最近被动过就用哪一侧。

    既认 selected 这类标记文件，也认直接改写 axes.txt 的选取方式；
    两侧都没有痕迹（初始空桩）则不表态。
    """
    clamp_t = _dir_mtime(POLICY_DIR / "period_clamp")
    reject_t = _dir_mtime(POLICY_DIR / "period_reject")
    if not clamp_t and not reject_t:
        return None
    if abs(clamp_t - reject_t) < 1e-6:
        return None
    return clamp_t > reject_t


def clamp_mode() -> bool:
    """True=夹住仍交圈，False=禁出成品。

    口径来源优先级：
      1. 策略目录选取痕迹（现场直接点目录）
      2. 现场切换（接口/脚本写入的显式值）
      3. 环境变量
      4. 落盘的普通口径值
      5. 默认禁出

    这样现场“调换到对面”一定生效；冷启动时上述来源仍在，故重启后灯色不变。
    """
    marker = _marker_choice()
    if marker is not None:
        return marker
    st = _stored()
    if st.get("clamp_explicit"):
        return bool(st["clamp"])
    env = os.environ.get(POLICY_ENV)
    if env is not None and _parse_switch(env) is not None:
        return _parse_switch(env)  # type: ignore[return-value]
    active = (
        _parse_switch(ACTIVE_FILE.read_text(encoding="utf-8"))
        if ACTIVE_FILE.exists()
        else None
    )
    if active is not None:
        return active
    if "clamp" in st:
        return bool(st["clamp"])
    return False


def set_clamp(value: bool) -> None:
    _write_state({"clamp": bool(value), "clamp_explicit": True})
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    ACTIVE_FILE.write_text("period_clamp\n" if value else "period_reject\n", encoding="utf-8")
    # 两侧标记也翻面，保证任何来源都指向同一口径。
    CLAMP_MARK.parent.mkdir(parents=True, exist_ok=True)
    REJECT_MARK.parent.mkdir(parents=True, exist_ok=True)
    if value:
        CLAMP_MARK.write_text("夹住仍交圈\n", encoding="utf-8")
        REJECT_MARK.unlink(missing_ok=True)
    else:
        REJECT_MARK.write_text("禁出成品\n", encoding="utf-8")
        CLAMP_MARK.unlink(missing_ok=True)


def policy_name(clamp: bool | None = None) -> str:
    if clamp is None:
        clamp = clamp_mode()
    return "夹住仍交圈" if clamp else "禁出成品"


def in_window(period: int) -> bool:
    return PERIOD_MIN <= period <= PERIOD_MAX


def delivered_for(period: int, clamp: bool | None = None) -> bool:
    if clamp is None:
        clamp = clamp_mode()
    return in_window(period) or clamp


def cases() -> list[dict]:
    """夹具四套：全程合法对照、轻微越窗、严重越窗、越窗后改回合法再跑一圈。"""
    rows: list[dict] = []
    for line in CASES.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if not parts:
            continue
        rows.append(
            {
                "name": parts[0],
                "period": int(parts[1]),
                "duty": int(parts[2]),
                "restore_period": int(parts[3]) if len(parts) >= 4 else 0,
                "restore_duty": int(parts[4]) if len(parts) > 4 else 0,
            }
        )
    return rows


def _normalize_case(raw: dict) -> dict:
    out = dict(DEFAULT_CASE)
    out.update({k: raw[k] for k in DEFAULT_CASE if k in raw})
    for key in ("period", "duty", "restore_period", "restore_duty"):
        # 按 8 位端口能承载的范围收束，不取模：超出 255 的写入仍是越窗样。
        out[key] = max(0, min(255, int(out[key])))
    out["name"] = str(out.get("name") or "写入样本")
    return out


def current_case() -> dict:
    st = _stored()
    if isinstance(st.get("case"), dict):
        return _normalize_case(st["case"])
    return dict(DEFAULT_CASE)


def case_named(name: str | None) -> dict:
    if name:
        for c in cases():
            if c["name"] == name:
                return dict(c)
    return current_case()


def set_sample(name: str) -> dict:
    c = case_named(name)
    _write_state({"case": c})
    return c


def write_case(
    period: int,
    duty: int = 6,
    restore_period: int = 0,
    restore_duty: int = 0,
    name: str = "写入样本",
) -> dict:
    """写入一份周期样本；三页随即按当前口径作同一判定。"""
    c = _normalize_case(
        {
            "name": name,
            "period": period,
            "duty": duty,
            "restore_period": restore_period,
            "restore_duty": restore_duty,
        }
    )
    _write_state({"case": c})
    return c


def _expect_labels(c: dict, clamp: bool) -> tuple[int, int]:
    first = 1 if delivered_for(c["period"], clamp) else 0
    final = 1 if delivered_for(c["restore_period"] or c["period"], clamp) else 0
    return first, final


def sample_judgment(name: str | None = None, clamp: bool | None = None) -> dict:
    """单点判定：周期刻度标记、占空有无成品、终局灯全部由此派生。

    判定看的是本样本最终停留的那一圈：没有改回合法的样本首圈即终圈；
    越窗后改回合法值的样本，改回后的那一圈是合法圈，照常交付。
    """
    c = case_named(name) if name else current_case()
    if clamp is None:
        clamp = clamp_mode()
    first, final = _expect_labels(c, clamp)
    deliver_first = delivered_for(c["period"], clamp)
    deliver_final = delivered_for(c["restore_period"] or c["period"], clamp)
    deliver = deliver_final
    return {
        "sample": c["name"],
        "period": c["period"],
        "duty": c["duty"],
        "restore_period": c["restore_period"],
        "clamp": clamp,
        "policy": policy_name(clamp),
        "in_window": in_window(c["period"]),
        "deliver_first": deliver_first,
        "deliver_final": deliver_final,
        "deliver": deliver,
        "label": "可交付" if deliver else "未交付",
        "verdict": deliver,
        "expect_first": first,
        "expect_final": final,
    }


def run_waveform_sample(c: dict, clamp: bool | None = None) -> tuple[bool, str]:
    if clamp is None:
        clamp = clamp_mode()
    first, final = _expect_labels(c, clamp)
    env = dict(os.environ)
    env[POLICY_ENV] = "1" if clamp else "0"
    try:
        proc = subprocess.run(
            [
                "sh",
                str(ROOT / "scripts" / "run_window.sh"),
                str(c["period"]),
                str(c["duty"]),
                str(c["restore_period"]),
                str(c["restore_duty"] or c["duty"]),
                str(first),
                str(final),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            env=env,
            timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"周期越窗波形未能执行：{exc}"
    text = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    ok = proc.returncode == 0 and "TB_PASS" in text
    detail = ""
    for ln in text.splitlines():
        if ln.startswith("WINDOW_RESULT"):
            detail = ln
    return ok, detail


def waveform_matrix(clamp: bool | None = None) -> dict:
    """四套样本在当前口径下全部复现。"""
    if clamp is None:
        clamp = clamp_mode()
    rows = []
    all_ok = True
    for c in cases():
        ok, detail = run_waveform_sample(c, clamp)
        rows.append([c["name"], "亮绿" if ok else "未过", detail])
        all_ok = all_ok and ok
    return {"ok": all_ok, "rows": rows}


def mutual_matrix() -> dict:
    """同一份非法周期样本在两种口径下的成品有无互斥相反；合法对照两口径都绿。"""
    illegal = [
        c
        for c in cases()
        if not in_window(c["period"]) and not c["restore_period"]
    ]
    rows = []
    mutual = True
    for c in illegal:
        a = delivered_for(c["period"], False)
        b = delivered_for(c["period"], True)
        rows.append([c["name"], "有成品" if a else "无成品", "有成品" if b else "无成品"])
        mutual = mutual and (a != b)
    legal = [c for c in cases() if in_window(c["period"]) or c["restore_period"]]
    legal_green = all(
        delivered_for(c["restore_period"] or c["period"], False)
        and delivered_for(c["restore_period"] or c["period"], True)
        for c in legal
    )
    return {"rows": rows, "mutual": mutual, "legal_green": legal_green}
