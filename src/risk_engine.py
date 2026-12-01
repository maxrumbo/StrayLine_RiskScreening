"""Strayline risk engine: unsupervised anomaly scoring with plain-language explanations.

The dataset has no ground-truth fraud labels, so this module produces an
*anomaly score* (how unusual a transaction is compared to the reference data),
not a fraud probability.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_PATH = ROOT / "data" / "transactions_raw.csv"
MODEL_PATH = ROOT / "models" / "risk_model.pkl"

# Inputs that actually drive the score.
BASE_FEATURES = [
    "TransactionAmount",
    "AccountBalance",
    "TransactionDuration",
    "LoginAttempts",
    "CustomerAge",
]
MODEL_FEATURES = BASE_FEATURES + ["AmountToBalance"]

FEATURE_LABELS = {
    "TransactionAmount": "Nominal transaksi",
    "AccountBalance": "Saldo rekening",
    "TransactionDuration": "Durasi transaksi",
    "LoginAttempts": "Percobaan login",
    "CustomerAge": "Usia nasabah",
}

# Optional descriptive fields: shown in summaries, they do NOT change the score.
CONTEXT_COLUMNS = ["TransactionID", "AccountID", "Channel", "Location", "TransactionType"]

# Score bands (0-100). Roughly 80% low / 13% medium / 7% high on reference data.
MEDIUM_THRESHOLD = 40
HIGH_THRESHOLD = 75

LEVELS = {
    "Rendah": {
        "verdict": "Transaksi ini tampak wajar",
        "action": "Setujui",
        "advice": "Angka-angkanya mirip dengan transaksi pada umumnya. Aman diproses seperti biasa.",
    },
    "Sedang": {
        "verdict": "Ada hal yang tidak biasa",
        "action": "Cek dulu sebelum disetujui",
        "advice": "Beberapa angka berbeda dari kebiasaan. Sebaiknya dicek sebentar sebelum diproses.",
    },
    "Tinggi": {
        "verdict": "Transaksi ini sangat janggal",
        "action": "Tahan dan hubungi nasabah",
        "advice": "Pola seperti ini jarang sekali terjadi. Sebaiknya ditahan sampai nasabah mengonfirmasi.",
    },
}


def level_from_score(score: float) -> str:
    if score >= HIGH_THRESHOLD:
        return "Tinggi"
    if score >= MEDIUM_THRESHOLD:
        return "Sedang"
    return "Rendah"


def _model_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = df[BASE_FEATURES].astype(float).copy()
    out["AmountToBalance"] = out["TransactionAmount"] / out["AccountBalance"].clip(lower=1.0)
    return out[MODEL_FEATURES]


def load_reference_data(path: Path = RAW_DATA_PATH) -> pd.DataFrame:
    """Load raw transactions WITHOUT removing outliers (outliers are what we look for)."""
    df = pd.read_csv(path)
    df = df.dropna(subset=BASE_FEATURES).drop_duplicates()
    return df.reset_index(drop=True)


def train(data_path: Path = RAW_DATA_PATH, model_path: Path = MODEL_PATH) -> dict[str, Any]:
    """Fit the Isolation Forest and save the calibration artifacts."""
    ref = load_reference_data(data_path)
    X = _model_frame(ref)
    forest = IsolationForest(n_estimators=300, contamination="auto", random_state=42)
    forest.fit(X)
    ref_scores = np.sort(-forest.score_samples(X))
    artifact = {
        "model": forest,
        "ref_scores": ref_scores,
        "medians": ref[BASE_FEATURES].median().to_dict(),
        "n_train": int(len(ref)),
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_path)
    return artifact


class RiskEngine:
    """Scores transactions and explains which inputs pushed the score up."""

    def __init__(self, model_path: Path = MODEL_PATH, data_path: Path = RAW_DATA_PATH) -> None:
        self.data_path = Path(data_path)
        model_path = Path(model_path)
        artifact = joblib.load(model_path) if model_path.exists() else train(self.data_path, model_path)
        self.model: IsolationForest = artifact["model"]
        self.ref_scores: np.ndarray = artifact["ref_scores"]
        self.medians: dict[str, float] = artifact["medians"]
        self.n_train: int = artifact["n_train"]

    # ---- core scoring -------------------------------------------------
    def _raw(self, frame: pd.DataFrame) -> np.ndarray:
        return -self.model.score_samples(_model_frame(frame))

    def _calibrate(self, raw: np.ndarray) -> np.ndarray:
        pct = np.searchsorted(self.ref_scores, raw, side="right") / len(self.ref_scores)
        return np.clip(100.0 * pct**4, 0.0, 100.0)

    def _percentile(self, raw: np.ndarray) -> np.ndarray:
        return np.searchsorted(self.ref_scores, raw, side="right") / len(self.ref_scores)

    def _contributions(self, frame: pd.DataFrame, raw: np.ndarray, score: np.ndarray) -> np.ndarray:
        """What-if analysis: how much does the score drop if one input were typical?"""
        deltas = np.zeros((len(frame), len(BASE_FEATURES)))
        for j, feat in enumerate(BASE_FEATURES):
            alt = frame.copy()
            alt[feat] = self.medians[feat]
            deltas[:, j] = np.clip(raw - self._raw(alt), 0.0, None)
        totals = deltas.sum(axis=1, keepdims=True)
        share = np.divide(deltas, totals, out=np.zeros_like(deltas), where=totals > 1e-9)
        return share * score[:, None]

    # ---- explanation text ---------------------------------------------
    def _factor_text(self, feat: str, row: pd.Series) -> str:
        med = self.medians[feat]
        val = float(row[feat])
        if feat == "TransactionAmount":
            ratio = val / max(float(row["AccountBalance"]), 1.0)
            base = f"Nilai transaksi ${val:,.0f}"
            if val >= med * 1.3:
                base += f", sekitar {val / med:.1f}× lebih besar dari biasanya (${med:,.0f})"
            elif val <= med * 0.7:
                base += f", jauh lebih kecil dari biasanya (${med:,.0f})"
            if ratio >= 0.3:
                base += f"; setara {ratio:.0%} dari saldo rekening"
            return base
        if feat == "AccountBalance":
            ratio = float(row["TransactionAmount"]) / max(val, 1.0)
            if ratio >= 0.3:
                return f"Nilai transaksi mengambil {ratio:.0%} dari saldo rekening (${val:,.0f})"
            word = "sangat tinggi" if val > med else "sangat rendah"
            return f"Saldo ${val:,.0f} tergolong {word} (biasanya sekitar ${med:,.0f})"
        if feat == "TransactionDuration":
            word = "jauh lebih lama" if val > med else "jauh lebih cepat"
            return f"Berlangsung {val:.0f} detik, {word} dari biasanya ({med:.0f} detik)"
        if feat == "LoginAttempts":
            return f"Ada {val:.0f} kali percobaan login (biasanya cukup {med:.0f} kali)"
        return f"Usia {val:.0f} tahun jarang ditemui pada transaksi pembanding"

    def _short_reason(self, feat: str, row: pd.Series) -> str:
        med = self.medians[feat]
        val = float(row[feat])
        if feat == "TransactionAmount":
            if val >= med * 1.3:
                return f"Nilai {val / med:.1f}× lebih besar"
            return "Nilai tidak seperti biasanya"
        if feat == "AccountBalance":
            ratio = float(row["TransactionAmount"]) / max(val, 1.0)
            return f"Mengambil {ratio:.0%} dari saldo" if ratio >= 0.3 else "Saldo tidak biasa"
        if feat == "TransactionDuration":
            return f"Lama transaksi {val:.0f} dtk"
        if feat == "LoginAttempts":
            return f"{val:.0f}× percobaan login"
        return "Usia jarang ditemui"

    # ---- public API ---------------------------------------------------
    def score_frame(self, df: pd.DataFrame) -> pd.DataFrame:
        """Score a DataFrame. Returns the input plus RiskScore, RiskLevel, TopReason."""
        missing = [c for c in BASE_FEATURES if c not in df.columns]
        if missing:
            raise ValueError("Kolom wajib tidak ditemukan: " + ", ".join(missing))

        work = df.copy()
        for feat in BASE_FEATURES:
            work[feat] = pd.to_numeric(work[feat], errors="coerce")
            work[feat] = work[feat].fillna(self.medians[feat])

        raw = self._raw(work)
        score = self._calibrate(raw)
        contrib = self._contributions(work, raw, score)

        out = df.copy()
        rounded = np.round(score).astype(int)
        out["RiskScore"] = rounded
        out["RiskLevel"] = [level_from_score(int(s)) for s in rounded]
        reasons, top_factors = [], []
        for i in range(len(work)):
            if rounded[i] < MEDIUM_THRESHOLD or contrib[i].max() <= 0:
                reasons.append("Tidak ada yang menonjol")
                top_factors.append("")
            else:
                feat = BASE_FEATURES[int(contrib[i].argmax())]
                reasons.append(self._short_reason(feat, work.iloc[i]))
                top_factors.append(feat)
        out["TopReason"] = reasons
        out["TopFactor"] = top_factors
        return out

    def assess(
        self,
        transaction_amount: float,
        account_balance: float,
        transaction_duration: float,
        login_attempts: float,
        customer_age: float,
    ) -> dict[str, Any]:
        """Assess one transaction and return a UI-ready explanation."""
        row = pd.DataFrame(
            [
                {
                    "TransactionAmount": float(transaction_amount),
                    "AccountBalance": float(account_balance),
                    "TransactionDuration": float(transaction_duration),
                    "LoginAttempts": float(login_attempts),
                    "CustomerAge": float(customer_age),
                }
            ]
        )
        raw = self._raw(row)
        score = float(self._calibrate(raw)[0])
        rounded_score = int(round(score))
        pct = float(self._percentile(raw)[0])
        contrib = self._contributions(row, raw, np.array([score]))[0]
        level = level_from_score(rounded_score)

        factors = []
        for j in np.argsort(contrib)[::-1]:
            feat = BASE_FEATURES[int(j)]
            if contrib[j] < 1.0:
                continue
            factors.append(
                {
                    "feature": feat,
                    "label": FEATURE_LABELS[feat],
                    "points": float(contrib[j]),
                    "text": self._factor_text(feat, row.iloc[0]),
                }
            )

        return {
            "score": rounded_score,
            "level": level,
            "percentile": pct,
            "factors": factors[:4],
            **LEVELS[level],
        }

    def reference_overview(self) -> pd.DataFrame:
        """Score the bundled reference transactions (for the overview tab)."""
        ref = pd.read_csv(self.data_path).dropna(subset=BASE_FEATURES).drop_duplicates().reset_index(drop=True)
        return self.score_frame(ref)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train the Strayline risk model.")
    parser.add_argument("--train", action="store_true", help="Retrain and save the model")
    args = parser.parse_args()
    if args.train:
        art = train()
        print(f"Model saved to {MODEL_PATH} (trained on {art['n_train']} transactions)")
