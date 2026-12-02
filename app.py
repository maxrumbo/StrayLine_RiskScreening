"""Strayline — FastAPI backend & lightweight web app for transaction anomaly scoring."""

from __future__ import annotations

import io
import uuid
from pathlib import Path
from typing import Any

import pandas as pd
import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.risk_engine import BASE_FEATURES, RiskEngine

ROOT = Path(__file__).resolve().parent
ASSETS_DIR = ROOT / "assets"
TEMPLATE_PATH = ASSETS_DIR / "template_transaksi.csv"

APP_NAME = "Strayline"
TAGLINE = "Catch what strays before it clears."

LEVEL_LABEL = {"Rendah": "Aman", "Sedang": "Perlu dicek", "Tinggi": "Mencurigakan"}
LEVEL_TONE = {"Rendah": "low", "Sedang": "mid", "Tinggi": "high"}

FACTOR_LABELS = {
    "TransactionAmount": "Nilai transaksi",
    "AccountBalance": "Nilai transaksi dibanding saldo",
    "TransactionDuration": "Lama transaksi",
    "LoginAttempts": "Jumlah percobaan login",
    "CustomerAge": "Usia nasabah",
}

PRESETS: dict[str, dict[str, Any]] = {
    "wajar": {
        "key": "wajar",
        "short_label": "Belanja biasa",
        "title": "Belanja biasa",
        "subtitle": "Saldo memadai ($4.700), login 1 kali, durasi normal.",
        "amount_label": "$210",
        "tone": "low",
        "data": {
            "transaction_amount": 210.0,
            "account_balance": 4700.0,
            "transaction_duration": 110.0,
            "login_attempts": 1,
            "customer_age": 45,
            "channel": "ATM",
            "transaction_type": "Debit",
            "location": "Detroit",
        },
    },
    "besar": {
        "key": "besar",
        "short_label": "Nilai besar",
        "title": "Nilai melonjak",
        "subtitle": "Sekitar 7× nilai biasa dan mengambil separuh saldo.",
        "amount_label": "$1.500",
        "tone": "mid",
        "data": {
            "transaction_amount": 1500.0,
            "account_balance": 3000.0,
            "transaction_duration": 95.0,
            "login_attempts": 1,
            "customer_age": 38,
            "channel": "Online",
            "transaction_type": "Debit",
            "location": "Houston",
        },
    },
    "login": {
        "key": "login",
        "short_label": "Login 5×",
        "title": "Login berulang",
        "subtitle": "Nilai normal, tetapi ada 5 kali percobaan login.",
        "amount_label": "$240",
        "tone": "high",
        "data": {
            "transaction_amount": 240.0,
            "account_balance": 5200.0,
            "transaction_duration": 130.0,
            "login_attempts": 5,
            "customer_age": 45,
            "channel": "Online",
            "transaction_type": "Debit",
            "location": "Austin",
        },
    },
    "ekstrem": {
        "key": "ekstrem",
        "short_label": "Sangat janggal",
        "title": "Login 5× + kuras saldo",
        "subtitle": "Login berulang, nilai melebihi saldo, selesai sangat cepat.",
        "amount_label": "$1.800",
        "tone": "high",
        "data": {
            "transaction_amount": 1800.0,
            "account_balance": 900.0,
            "transaction_duration": 12.0,
            "login_attempts": 5,
            "customer_age": 22,
            "channel": "Online",
            "transaction_type": "Credit",
            "location": "Memphis",
        },
    },
}

engine = RiskEngine()
reference = (
    pd.read_csv(engine.data_path)
    .dropna(subset=BASE_FEATURES)
    .drop_duplicates()
    .reset_index(drop=True)
)
overview_df = engine.reference_overview()

# In-memory store for recent batch CSV downloads (capped at 12 entries).
BATCH_EXPORTS: dict[str, bytes] = {}


def _ensure_template() -> None:
    if not TEMPLATE_PATH.exists():
        sample = reference[
            [
                "TransactionID",
                "TransactionAmount",
                "AccountBalance",
                "TransactionDuration",
                "LoginAttempts",
                "CustomerAge",
                "Channel",
                "Location",
                "TransactionType",
            ]
        ].head(5)
        TEMPLATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        sample.to_csv(TEMPLATE_PATH, index=False)


_ensure_template()


def _rarity_text(pct: float) -> str:
    rare = (1.0 - pct) * 100.0
    if pct < 0.5:
        return "Pola seperti ini umum ditemui pada transaksi pembanding."
    if rare < 1.0:
        return "Kurang dari 1 dari 100 transaksi pembanding yang sejanggal ini."
    return f"Hanya sekitar {rare:.0f} dari 100 transaksi pembanding yang sejanggal ini."


def _format_assessment(res: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    level = res["level"]
    factors = [
        {
            "feature": f["feature"],
            "label": FACTOR_LABELS.get(f["feature"], f["label"]),
            "points": round(float(f["points"]), 1),
            "text": f["text"],
        }
        for f in res["factors"]
    ]
    ctx_parts = [
        p
        for p in (
            context.get("transaction_type"),
            f"lewat {context['channel']}" if context.get("channel") else "",
            context.get("location"),
        )
        if p
    ]
    return {
        "score": int(res["score"]),
        "level": level,
        "status": LEVEL_LABEL[level],
        "tone": LEVEL_TONE[level],
        "verdict": res["verdict"],
        "advice": res["advice"],
        "action": res["action"],
        "rarity_text": _rarity_text(float(res["percentile"])),
        "context": " · ".join(ctx_parts),
        "factors": factors,
    }


def _build_batch_payload(df: pd.DataFrame) -> dict[str, Any]:
    scored = engine.score_frame(df.head(5000).reset_index(drop=True))
    n = len(scored)
    high = int((scored["RiskLevel"] == "Tinggi").sum())
    mid = int((scored["RiskLevel"] == "Sedang").sum())
    low = int((scored["RiskLevel"] == "Rendah").sum())
    avg_score = round(float(scored["RiskScore"].mean()), 1) if n else 0.0

    # Prepare downloadable CSV
    export_df = scored.drop(columns=["TopFactor"], errors="ignore").copy()
    export_df["Status"] = export_df["RiskLevel"].map(LEVEL_LABEL)
    export_id = uuid.uuid4().hex[:12]
    BATCH_EXPORTS[export_id] = export_df.to_csv(index=False).encode("utf-8")
    if len(BATCH_EXPORTS) > 12:
        BATCH_EXPORTS.pop(next(iter(BATCH_EXPORTS)))

    sorted_df = scored.sort_values("RiskScore", ascending=False).head(300)
    rows = []
    for idx, r in sorted_df.iterrows():
        tx_id = (
            str(r["TransactionID"])
            if "TransactionID" in sorted_df.columns and pd.notna(r["TransactionID"])
            else f"TRX-{int(idx) + 1:04d}"
        )
        level = str(r["RiskLevel"])
        rows.append(
            {
                "id": tx_id,
                "amount": round(float(r["TransactionAmount"]), 2),
                "balance": round(float(r["AccountBalance"]), 2),
                "duration": round(float(r["TransactionDuration"]), 0),
                "login_attempts": int(round(float(r["LoginAttempts"]))),
                "age": int(round(float(r["CustomerAge"]))),
                "channel": str(r["Channel"]) if "Channel" in sorted_df.columns and pd.notna(r["Channel"]) else "",
                "location": str(r["Location"]) if "Location" in sorted_df.columns and pd.notna(r["Location"]) else "",
                "transaction_type": (
                    str(r["TransactionType"])
                    if "TransactionType" in sorted_df.columns and pd.notna(r["TransactionType"])
                    else ""
                ),
                "score": int(r["RiskScore"]),
                "level": level,
                "status": LEVEL_LABEL[level],
                "tone": LEVEL_TONE[level],
                "reason": str(r["TopReason"]),
            }
        )

    return {
        "total": n,
        "shown": len(rows),
        "counts": {"high": high, "mid": mid, "low": low},
        "avg_score": avg_score,
        "export_id": export_id,
        "rows": rows,
    }


def _group_breakdown(df: pd.DataFrame, col: str, title: str, noun: str) -> dict[str, Any]:
    clean = df.dropna(subset=[col])
    flagged = clean["RiskLevel"].isin(["Sedang", "Tinggi"])
    share = flagged.groupby(clean[col]).mean().sort_values(ascending=False)
    items = [{"label": str(k), "pct": round(float(v) * 100.0, 1)} for k, v in share.items()]
    spread = float(share.max() - share.min()) if len(share) > 1 else 0.0
    if len(share) > 1 and spread < 0.04:
        insight = f"Persentasenya hampir sama untuk semua {noun}, jadi tidak ada yang menonjol."
    elif len(share) > 1:
        insight = (
            f"{share.index[0]} paling sering ditandai ({share.iloc[0]:.0%}), "
            f"sedangkan {share.index[-1]} paling jarang ({share.iloc[-1]:.0%})."
        )
    else:
        insight = ""
    return {"title": title, "items": items, "insight": insight}


def _row_to_dict(idx: int, r: pd.Series, cols: pd.Index) -> dict[str, Any]:
    tx_id = str(r["TransactionID"]) if "TransactionID" in cols and pd.notna(r["TransactionID"]) else f"TRX-{int(idx) + 1:04d}"
    level = str(r["RiskLevel"])
    return {
        "id": tx_id,
        "amount": round(float(r["TransactionAmount"]), 2),
        "balance": round(float(r["AccountBalance"]), 2),
        "duration": round(float(r["TransactionDuration"]), 0),
        "login_attempts": int(round(float(r["LoginAttempts"]))),
        "age": int(round(float(r["CustomerAge"]))),
        "channel": str(r["Channel"]) if "Channel" in cols and pd.notna(r["Channel"]) else "",
        "location": str(r["Location"]) if "Location" in cols and pd.notna(r["Location"]) else "",
        "transaction_type": str(r["TransactionType"]) if "TransactionType" in cols and pd.notna(r["TransactionType"]) else "",
        "score": int(r["RiskScore"]),
        "level": level,
        "status": LEVEL_LABEL[level],
        "tone": LEVEL_TONE[level],
        "reason": str(r["TopReason"]),
    }


def _build_overview_payload() -> dict[str, Any]:
    n = len(overview_df)
    high = int((overview_df["RiskLevel"] == "Tinggi").sum())
    mid = int((overview_df["RiskLevel"] == "Sedang").sum())
    low = int((overview_df["RiskLevel"] == "Rendah").sum())

    flagged = overview_df[overview_df["RiskLevel"].isin(["Sedang", "Tinggi"]) & (overview_df["TopFactor"] != "")]
    reason_counts = flagged["TopFactor"].value_counts()
    r_total = max(int(reason_counts.sum()), 1)
    reasons_items = [
        {"label": FACTOR_LABELS.get(str(k), str(k)), "pct": round(100.0 * int(v) / r_total, 1)}
        for k, v in reason_counts.items()
    ]
    lead_reason = reasons_items[0]["label"].lower() if reasons_items else ""
    lead_pct = reasons_items[0]["pct"] if reasons_items else 0.0

    # 7 real amount brackets for the bento bar chart
    bins = [0, 50, 150, 300, 500, 750, 1000, 100000]
    b_labels = ["<$50", "$50–150", "$150–300", "$300–500", "$500–750", "$750–1k", "$1k+"]
    tmp = overview_df.copy()
    tmp["bracket"] = pd.cut(tmp["TransactionAmount"], bins=bins, labels=b_labels, include_lowest=True)
    grouped = tmp.groupby("bracket", observed=False)
    amount_buckets = []
    for label, g in grouped:
        cnt = int(len(g))
        fpct = round(100.0 * float(g["RiskLevel"].isin(["Sedang", "Tinggi"]).mean()), 1) if cnt else 0.0
        avg_s = round(float(g["RiskScore"].mean()), 1) if cnt else 0.0
        amount_buckets.append({"label": str(label), "count": cnt, "flagged_pct": fpct, "avg_score": avg_s})

    # Balanced recent feed for left bento column (3 high, 2 mid, 2 low)
    feed_parts = [
        overview_df[overview_df["RiskLevel"] == "Tinggi"].sort_values("RiskScore", ascending=False).head(3),
        overview_df[overview_df["RiskLevel"] == "Sedang"].sort_values("RiskScore", ascending=False).head(2),
        overview_df[overview_df["RiskLevel"] == "Rendah"].head(2),
    ]
    feed_df = pd.concat(feed_parts)
    recent_transactions = [_row_to_dict(idx, r, feed_df.columns) for idx, r in feed_df.iterrows()]

    return {
        "total": n,
        "total_volume": round(float(overview_df["TransactionAmount"].sum()), 2),
        "avg_score": round(float(overview_df["RiskScore"].mean()), 1),
        "counts": {"low": low, "mid": mid, "high": high},
        "shares": {
            "low": round(100.0 * low / max(n, 1), 1),
            "mid": round(100.0 * mid / max(n, 1), 1),
            "high": round(100.0 * high / max(n, 1), 1),
        },
        "amount_buckets": amount_buckets,
        "recent_transactions": recent_transactions,
        "reasons": {
            "title": "Penyebab paling sering ditandai",
            "items": reasons_items,
            "insight": (
                f"Penyebab terbanyak adalah {lead_reason} ({lead_pct:.0f}% dari transaksi yang ditandai)."
                if lead_reason
                else ""
            ),
        },
        "groups": [
            _group_breakdown(overview_df, "Channel", "Perbandingan per jalur transaksi", "jalur transaksi"),
            _group_breakdown(overview_df, "TransactionType", "Perbandingan per jenis transaksi", "jenis transaksi"),
            _group_breakdown(overview_df, "CustomerOccupation", "Perbandingan per pekerjaan nasabah", "pekerjaan"),
        ],
    }


OVERVIEW_CACHE = _build_overview_payload()


class AssessRequest(BaseModel):
    transaction_amount: float = Field(..., ge=0)
    account_balance: float = Field(..., ge=0)
    transaction_duration: float = Field(110.0, ge=1)
    login_attempts: float = Field(1.0, ge=1)
    customer_age: float = Field(45.0, ge=18, le=120)
    channel: str = ""
    transaction_type: str = ""
    location: str = ""


app = FastAPI(title=f"{APP_NAME} — {TAGLINE}", version="2.0.0")
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")


@app.middleware("http")
async def _no_stale_assets(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_file = ASSETS_DIR / "index.html"
    return HTMLResponse(content=html_file.read_text(encoding="utf-8"))


@app.get("/api/meta")
def get_meta() -> dict[str, Any]:
    hero_sample = engine.assess(
        transaction_amount=1500,
        account_balance=3000,
        transaction_duration=95,
        login_attempts=1,
        customer_age=38,
    )
    return {
        "app_name": APP_NAME,
        "tagline": TAGLINE,
        "reference_count": engine.n_train,
        "channels": sorted(reference["Channel"].dropna().unique().tolist()),
        "transaction_types": sorted(reference["TransactionType"].dropna().unique().tolist()),
        "locations": sorted(reference["Location"].dropna().unique().tolist()),
        "presets": list(PRESETS.values()),
        "hero_preview": _format_assessment(
            hero_sample,
            {"transaction_type": "Debit", "channel": "Online", "location": "Houston"},
        ),
    }


@app.post("/api/assess")
def assess_transaction(payload: AssessRequest) -> dict[str, Any]:
    res = engine.assess(
        transaction_amount=payload.transaction_amount,
        account_balance=payload.account_balance,
        transaction_duration=payload.transaction_duration,
        login_attempts=payload.login_attempts,
        customer_age=payload.customer_age,
    )
    return _format_assessment(res, payload.model_dump())


@app.post("/api/batch")
async def batch_upload(file: UploadFile = File(...)) -> dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="File harus berformat .csv")
    raw = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"File CSV tidak bisa dibaca: {exc}") from exc
    try:
        return _build_batch_payload(df)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/batch/sample")
def batch_sample() -> dict[str, Any]:
    return _build_batch_payload(reference.sample(150, random_state=7))


@app.get("/api/batch/export/{export_id}")
def download_export(export_id: str) -> Response:
    data = BATCH_EXPORTS.get(export_id)
    if data is None:
        raise HTTPException(status_code=404, detail="File ekspor tidak ditemukan atau sudah kedaluwarsa.")
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="strayline_results.csv"'},
    )


@app.get("/api/template")
def download_template() -> FileResponse:
    return FileResponse(
        path=str(TEMPLATE_PATH),
        media_type="text/csv",
        filename="strayline_sample_template.csv",
    )


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    return OVERVIEW_CACHE


if __name__ == "__main__":
    print(f"\n  {APP_NAME} berjalan di http://127.0.0.1:7860\n", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=7860, log_level="warning")
