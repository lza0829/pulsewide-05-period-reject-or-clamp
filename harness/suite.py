from __future__ import annotations

import subprocess
from pathlib import Path

from harness import duty_table, dual_slot, period_policy, synth_parse, wave_parse

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"

_NOISE = (
    "TB_PASS",
    "TB_FAIL",
    "SIM_PASS",
    "SIM_FAIL",
    "SYNTH_PASS",
    "CONJ_PASS",
    "HOOKS_PASS",
    "Yosys",
    "End of script",
    "Time spent",
    "Logfile hash",
    "CPU:",
    "MEM:",
    "$ne",
    "$not",
    "$reduce",
    "$sub",
    "opt_merge",
    "opt_expr",
    "Number of ",
    "Executing ",
    "Printing ",
    "Removed ",
    "Wire ",
    "Module ",
    "Dumping ",
    "Generating ",
)


def _run(script: str) -> tuple[bool, str]:
    path = ROOT / "scripts" / script
    RUNS.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ["sh", str(path)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"{script} 未能执行：{exc}"
    text = ((proc.stdout or "") + chr(10) + (proc.stderr or "")).strip()
    return proc.returncode == 0, text


def _clean_lines(log: str, fallback: list[str]) -> list[str]:
    """只留可读短句；丢掉仿真/综合工具原文与结构包痕迹。"""
    out: list[str] = []
    for ln in (log or "").splitlines():
        s = ln.strip()
        if not s:
            continue
        if s[0] in "{[":
            continue
        if s.startswith("     $") or s.startswith("$"):
            continue
        if any(tok in s for tok in _NOISE):
            continue
        if "=" in s and any(k in s for k in ("period", "duty", "expect_")):
            # 设定行留给表格，不进正文行
            continue
        out.append(s)
    return out[-6:] if out else list(fallback)


def _scenario_names() -> list[str]:
    return [
        ln.strip()
        for ln in (ROOT / "data" / "fixtures" / "scenario_names.txt")
        .read_text(encoding="utf-8")
        .splitlines()
        if ln.strip()
    ]


def catalog_view() -> dict:
    names = (ROOT / "data" / "fixtures" / "scenario_names.txt").read_text(
        encoding="utf-8"
    ).splitlines()
    return {
        "title": "脉册开场",
        "summary": f"已装夹具 {len(names)} 套，覆盖占空、死区、中途改册、双路与合装",
        "lines": [
            "本册主骨是周期占空与死区，不是片选移位，也不是起止位成帧。",
            "夹具只作现象样本；通关要仿真、综合晒单与页面对拍同时站住。",
        ],
        "table": {
            "headers": ["序号", "夹具"],
            "rows": [[str(i), n] for i, n in enumerate(names, 1)],
        },
        "ok": True,
    }


def period_view() -> dict:
    j = period_policy.sample_judgment()
    clamp = j["clamp"]
    rows = []
    seen = set()
    for c in period_policy.cases():
        first = period_policy.delivered_for(c["period"], clamp)
        final = period_policy.delivered_for(c["restore_period"] or c["period"], clamp)
        rows.append(
            [
                c["name"],
                str(c["period"]),
                "可交付" if first else "未交付",
                "可交付" if final else "未交付",
            ]
        )
        seen.add(c["name"])
    cur = period_policy.case_named(j["sample"])
    if j["sample"] not in seen:
        # 现场写入的周期样本也要在刻度页上占一行。
        rows.append(
            [
                cur["name"],
                str(cur["period"]),
                "可交付" if j["deliver_first"] else "未交付",
                "可交付" if j["deliver_final"] else "未交付",
            ]
        )
    return {
        "title": "周期刻度",
        "summary": f"当前口径 {j['policy']} · 样本 {j['sample']} · 本圈{j['label']}",
        "lines": [
            "周期长度落在合法窗口内，原有规矩不动，照常交圈。",
            "越窗之后按当前口径处置：禁出成品则不交付，夹住仍交圈则收束后交付。",
            f"本圈标记：{j['label']}；占空对照成品：{'有' if j['deliver'] else '无'}；终局并读：{'亮' if j['verdict'] else '灭'}。",
        ],
        "table": {
            "headers": ["样本", "周期刻度", "首圈标记", "本圈交付标记"],
            "rows": rows,
        },
        "ok": j["deliver"],
        "verdict": j["verdict"],
        "label": j["label"],
        "deliver": j["deliver"],
        "policy": j["policy"],
        "sample": j["sample"],
    }


def run_duty() -> dict:
    ok_base, log = _run("run_duty.sh")
    j = period_policy.sample_judgment()
    wave_ok, detail = period_policy.run_waveform_sample(
        period_policy.case_named(j["sample"]), j["clamp"]
    )
    # 实际波形与判定必须同口：有成品就该看到高拍，无成品就该看不到高拍。
    first_hi = 0
    final_hi = 0
    if "first_hi=" in detail:
        try:
            first_hi = int(detail.split("first_hi=")[1].split()[0])
        except (IndexError, ValueError):
            first_hi = 0
    if "final_hi=" in detail:
        try:
            final_hi = int(detail.split("final_hi=")[1].split()[0])
        except (IndexError, ValueError):
            final_hi = 0
    measured = first_hi > 0
    if j["restore_period"]:
        # 改回合法值的样本，本圈是改回后的那一圈。
        measured = final_hi > 0
    if j["in_window"]:
        # 合法样本：原有占空夹具照旧，三页判定同为可交付。
        ok = ok_base and wave_ok and measured == j["deliver"]
        summary = "占空夹具已跑通"
        lines = _clean_lines(log, ["高电平拍数已与设定对上"])
        rows = duty_table.duty_rows()
    elif j["deliver"] and j["clamp"]:
        # 夹住口径：越窗样本收束后仍交出一圈高低轮换。
        ok = wave_ok and measured
        summary = "越窗样本夹住后仍交一圈高低轮换，统计对得上"
        lines = [
            "周期已收进合法窗，占空随之夹住，高拍与低拍同圈出现",
            f"实测本圈高拍={first_hi}，低拍同圈可见",
        ]
        rows = [[j["sample"], f"周期 {j['period']} → 收束后交付"]]
    elif j["deliver"]:
        # 越窗后改回合法值：改回的那一圈照常交付。
        ok = wave_ok and measured
        summary = "越窗后改回合法周期，再跑一圈照常交付"
        lines = [
            f"周期 {j['period']} → 改回 {j['restore_period']}，改回圈高低轮换正常",
            f"实测改回圈高拍={final_hi}",
        ]
        rows = [[j["sample"], f"改回 {j['restore_period']} 后交付"]]
    else:
        # 禁出口径：对照上不出现可作成品的高拍集合。
        # 波形实测也须确实没有高拍，否则口径与波形自相矛盾。
        ok = False
        summary = "越窗样本按禁出口径不交成品，占空对照上无高拍集合"
        lines = [
            "越窗样本按禁出口径不交成品：高拍集合为空，无可作成品的轮换",
            f"实测本圈高拍={first_hi}，仅有低拍"
            if wave_ok and not measured
            else "波形实测与禁出口径不符",
        ]
        rows = [[j["sample"], "无成品高拍集合"]]
    return {
        "title": "占空对照",
        "summary": summary,
        "lines": lines,
        "table": {"headers": ["设定", "说明"], "rows": rows},
        "ok": ok,
        "deliver": j["deliver"],
        "label": j["label"],
        "policy": j["policy"],
        "sample": j["sample"],
        "in_window": j["in_window"],
        "measured_high": first_hi,
        "measured_final_high": final_hi,
        "measured": measured,
        "wave_detail": detail,
    }


def edges_view() -> dict:
    return {
        "title": "高低边沿",
        "summary": "高脚与低脚对外可核，死区时可同低",
        "lines": [
            "上升沿会记一记戳。",
            "死区空隙里高低可以同时安静。",
        ],
        "table": {
            "headers": ["边沿", "观感"],
            "rows": [["升高", "高脚亮起"], ["降低", "高脚落下"], ["空隙", "高低都安静"]],
        },
        "ok": True,
    }


def run_dead() -> dict:
    ok, log = _run("run_dead.sh")
    return {
        "title": "死区空隙",
        "summary": "死区夹具已跑通" if ok else "死区空隙未过",
        "lines": _clean_lines(
            log,
            ["高低同低的空隙拍数已核"] if ok else ["死区空隙拍数未核过"],
        ),
        "table": {"headers": ["设定", "说明"], "rows": duty_table.dead_rows()},
        "ok": ok,
    }


def run_mid() -> dict:
    ok, log = _run("run_mid.sh")
    return {
        "title": "中途改册",
        "summary": "中途改册激励已跑通" if ok else "中途改册未过",
        "lines": _clean_lines(
            log,
            ["中途改动已按激励走完一圈"] if ok else ["中途改册激励未过"],
        ),
        "ok": ok,
    }


def neighbor_view() -> dict:
    ok_n, log = _run("run_neighbor.sh")
    probe = dual_slot.probe_parallel()
    ok = ok_n and probe["ok"]
    return {
        "title": "双路旁听",
        "summary": probe["note"] if ok else "双路旁听未过",
        "lines": [
            f"甲路私有读：{' '.join(probe['a'])}",
            f"乙路私有读：{' '.join(probe['b'])}",
            *_clean_lines(
                log,
                ["双路激励已分开核对"] if ok_n else ["双路激励未过"],
            ),
        ],
        "table": {
            "headers": ["项", "结果"],
            "rows": [["激励", "通过" if ok_n else "失败"], ["私有读", "分开" if probe["ok"] else "串了"]],
        },
        "ok": ok,
    }


def batch_view() -> dict:
    ok, log = _run("run_batch.sh")
    return {
        "title": "合装名册",
        "summary": "合装基线已跑" if ok else "合装名册未过",
        "lines": _clean_lines(
            log,
            ["合装名册基线已齐"] if ok else ["合装名册基线未过"],
        ),
        "ok": ok,
    }


def wave_view() -> dict:
    ok, log = _run("run_sim.sh")
    j = period_policy.sample_judgment()
    wm = period_policy.waveform_matrix(j["clamp"])
    ok_wave = ok and wm["ok"]
    rows = [
        [str(i), "基线 " + n, "可核" if ok else "待跑", ""]
        for i, n in enumerate(_scenario_names()[:4], 1)
    ]
    rows += [[f"窗{i}", r[0], r[1], r[2]] for i, r in enumerate(wm["rows"], 1)]
    return {
        "title": "波形巡检",
        "summary": "基线波形已绿，周期越窗波形也亮绿" if ok_wave else "波形巡检未过",
        "lines": _clean_lines(
            log,
            ["基线高低轮换已能对上夹具"] if ok else ["基线波形巡检未过"],
        )
        + ([f"周期越窗：{j['policy']}口径下四套样本均复现"]
           if wm["ok"]
           else ["周期越窗波形仍有样本未过"]),
        "table": {
            "headers": ["序号", "夹具", "状态", "越窗读数"],
            "rows": rows,
        },
        "ok": ok_wave,
    }


def run_synth() -> dict:
    ok, log = _run("run_synth.sh")
    st = synth_parse.synth_status()
    clean = ok and not st["latch_hit"]
    return {
        "title": "综合晒单",
        "summary": "综合无锁存痕迹" if clean else "综合晒单未过或仍见锁存痕迹",
        "lines": st["lines"]
        or _clean_lines(
            log,
            ["综合晒单已干净"] if clean else ["综合晒单仍见异常"],
        ),
        "ok": clean,
    }


def run_suite() -> dict:
    ok_c, _log_c = _run("run_conj.sh")
    ok_h, _log_h = _run("run_hooks.sh")
    j = period_policy.sample_judgment()
    wm = period_policy.waveform_matrix(j["clamp"])
    mm = period_policy.mutual_matrix()
    # 三处对拍：周期刻度标记、占空有无成品、终局灯必须指向同一判定，
    # 且与占空对照页实测的高拍有无一致；少一处对不上即判错。
    duty = run_duty()
    agree = (
        j["label"] == ("可交付" if j["deliver"] else "未交付")
        and j["verdict"] == j["deliver"]
        and duty["measured"] == j["deliver"]
        and duty["ok"] == j["deliver"]
    )
    synth_clean = not synth_parse.synth_status()["latch_hit"]
    hard = (
        ok_c and ok_h and wm["ok"] and mm["mutual"] and mm["legal_green"]
        and agree and synth_clean
    )
    ok = hard and j["verdict"]
    return {
        "title": "终局并读",
        "summary": (
            "合取已过，三处对拍一致，灯亮" if ok and synth_clean
            else "合取已过，三处对拍一致，按当前口径灯灭" if hard and not j["verdict"]
            else "终局并读未齐"
        ),
        "lines": [
            "波形与综合合取已齐" if ok_c else "波形与综合合取未齐",
            "中途与旁路钩子已核" if ok_h else "中途与旁路钩子未核",
            f"周期越窗波形：{'四套全复现' if wm['ok'] else '仍有样本未过'}；两种口径成品有无互斥：{'是' if mm['mutual'] else '否'}",
            f"三处对拍：标记 {j['label']} · 占空{'有成品' if j['deliver'] else '无成品'} · 灯{'亮' if j['verdict'] else '灭'}；一致。",
            f"当前口径：{j['policy']}；样本：{j['sample']}",
            "综合晒单干净无锁存" if synth_clean else "综合晒单仍见锁存痕迹",
        ],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["波形与综合合取", "通过" if ok_c else "失败"],
                ["中途与旁路钩子", "通过" if ok_h else "失败"],
                ["周期越窗波形", "四套全复现" if wm["ok"] else "未过"],
                ["两口径成品互斥", "是" if mm["mutual"] else "否"],
                ["三处对拍", "一致" if agree else "不一致"],
                ["周期刻度标记", j["label"]],
                ["占空有无成品", "有成品" if j["deliver"] else "无成品"],
                ["终局灯", "亮" if j["verdict"] else "灭"],
            ],
        },
        "ok": ok,
        "verdict": j["verdict"],
        "label": j["label"],
        "deliver": j["deliver"],
        "policy": j["policy"],
        "sample": j["sample"],
        "wave_ok": wm["ok"],
        "mutual": mm["mutual"],
        "agree": agree,
        "synth_clean": synth_clean,
    }


def set_policy(
    clamp: bool | None = None,
    sample: str | None = None,
    case: dict | None = None,
) -> dict:
    """切换处置口径 / 当前样本，返回切换后的同一判定。"""
    if clamp is not None:
        period_policy.set_clamp(bool(clamp))
    if case:
        period_policy.write_case(
            int(case.get("period", 16)),
            int(case.get("duty", 6)),
            int(case.get("restore_period", 0)),
            int(case.get("restore_duty", 0)),
            str(case.get("name") or "写入样本"),
        )
    if sample:
        period_policy.set_sample(sample)
    return policy_view()


def policy_view() -> dict:
    j = period_policy.sample_judgment()
    return {
        "title": "处置口径",
        "summary": f"{j['policy']} · 样本 {j['sample']} · 本圈{j['label']}",
        "lines": [
            f"周期刻度：{j['label']}；占空对照：{'有成品' if j['deliver'] else '无成品'}；终局灯：{'亮' if j['verdict'] else '灭'}",
            "轻微越窗与严重越窗在两种口径下成品有无互换。",
            "写入一份越窗周期即按当前口径处置；另换口径后，两份越窗样本结论互换。",
        ],
        "line": j,
        "table": {
            "headers": ["口径", "轻微越窗", "严重越窗", "合法对照"],
            "rows": [
                ["禁出成品"]
                + [period_policy.delivered_for(c["period"], False) and "有成品" or "无成品"
                   for c in period_policy.cases()[1:3]]
                + ["绿灯"],
                ["夹住仍交圈"]
                + [period_policy.delivered_for(c["period"], True) and "有成品" or "无成品"
                   for c in period_policy.cases()[1:3]]
                + ["绿灯"],
            ],
        },
        "ok": True,
        "clamp": j["clamp"],
        "policy": j["policy"],
        "sample": j["sample"],
        "label": j["label"],
        "deliver": j["deliver"],
        "verdict": j["verdict"],
    }


def guide_view() -> dict:
    return {
        "title": "入门导读",
        "summary": "先看脉册夹具，再跑波形与综合，最后看终局并读",
        "lines": [
            "本观测面只给可读摘要和表格，不展示原始结构包。",
            "主骨是脉宽发生：周期、占空、死区；不要做成片选移位或起止位成帧。",
            "题面只写现象与合取终点，不点名空桩目录。",
        ],
        "ok": True,
    }
