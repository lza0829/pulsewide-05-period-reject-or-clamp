"""脉宽控制面：只回 title/summary/lines/table/report，禁止把原始结构包甩给页面。"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from harness import suite

app = FastAPI(title="脉宽", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def ui_only(payload: dict) -> dict:
    out: dict[str, Any] = {
        "title": payload.get("title") or "",
        "summary": payload.get("summary") or "",
        "lines": list(payload.get("lines") or []),
    }
    if payload.get("table") is not None:
        out["table"] = payload["table"]
    if payload.get("report"):
        out["report"] = payload["report"]
    if "ok" in payload:
        out["ok"] = bool(payload["ok"])
    # 判定用的标量字段原样透传，页面不出现原始结构包即可。
    for key in (
        "verdict",
        "label",
        "deliver",
        "policy",
        "sample",
        "in_window",
        "clamp",
        "measured",
        "measured_high",
        "measured_final_high",
    ):
        if key in payload:
            out[key] = payload[key]
    return out


@app.get("/api/health")
def health():
    return ui_only(
        {
            "title": "健康",
            "summary": "脉宽控制面可用",
            "lines": ["周期占空观测就绪"],
            "ok": True,
        }
    )


@app.get("/api/catalog")
def api_catalog():
    return ui_only(suite.catalog_view())


@app.get("/api/period")
def api_period():
    return ui_only(suite.period_view())


@app.get("/api/policy")
def api_policy():
    return ui_only(suite.policy_view())


@app.post("/api/policy")
def api_policy_set(body: dict | None = None):
    body = body or {}
    return ui_only(
        suite.set_policy(
            clamp=body.get("clamp"),
            sample=body.get("sample"),
            case=body.get("case"),
        )
    )


@app.post("/api/period")
def api_period_write(body: dict | None = None):
    """写入一份周期样本；随后周期刻度/占空对照/终局并读按同一口径判定。"""
    body = body or {}
    return ui_only(
        suite.set_policy(
            clamp=body.get("clamp"),
            case={
                "period": body.get("period", 16),
                "duty": body.get("duty", 6),
                "restore_period": body.get("restore_period", 0),
                "restore_duty": body.get("restore_duty", 0),
                "name": body.get("name") or "写入样本",
            },
        )
    )


@app.post("/api/duty")
def api_duty():
    return ui_only(suite.run_duty())


@app.get("/api/edges")
def api_edges():
    return ui_only(suite.edges_view())


@app.post("/api/dead")
def api_dead():
    return ui_only(suite.run_dead())


@app.post("/api/mid")
def api_mid():
    return ui_only(suite.run_mid())


@app.post("/api/neighbor")
def api_neighbor():
    return ui_only(suite.neighbor_view())


@app.post("/api/batch")
def api_batch():
    return ui_only(suite.batch_view())


@app.post("/api/wave")
def api_wave():
    return ui_only(suite.wave_view())


@app.post("/api/synth")
def api_synth():
    return ui_only(suite.run_synth())


@app.post("/api/suite")
def api_suite():
    return ui_only(suite.run_suite())


@app.get("/api/guide")
def api_guide():
    return ui_only(suite.guide_view())
