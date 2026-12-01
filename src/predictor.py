"""Reusable inference module for the RF-KMeans Fraud Detection pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "tuning_classification.h5"
DEFAULT_DATA_PATH = PROJECT_ROOT / "data" / "data_clustering_inverse.csv"

CATEGORICAL_COLUMNS = [
    "AgeGroup",
    "Channel",
    "CustomerOccupation",
    "Location",
    "TransactionType",
]

REQUIRED_INPUT_COLUMNS = [
    "TransactionAmount",
    "CustomerAge",
    "TransactionDuration",
    "LoginAttempts",
    "AccountBalance",
    "TransactionType",
    "Location",
    "Channel",
    "CustomerOccupation",
]

CLUSTER_PROFILES: dict[int, dict[str, str]] = {
    0: {
        "short_label": "Cluster 0 — Conservative / Lower Balance",
        "title": "Cluster 0: Nasabah Saldo Rendah (Konservatif)",
        "summary": (
            "Profil nasabah dengan rata-rata saldo rekening sedikit lebih rendah "
            "(~$5,001), nominal transaksi moderat (~$255), usia rata-rata 44.8 tahun, "
            "dan durasi transaksi normal."
        ),
        "risk_note": "Aktivitas moderat dan stabil; pantau bila nominal transaksi melonjak jauh di atas kebiasaan.",
    },
    1: {
        "short_label": "Cluster 1 — Young & Fast Transactors",
        "title": "Cluster 1: Nasabah Usia Muda — Transaksi Cepat",
        "summary": (
            "Profil nasabah relatif lebih muda (rata-rata 43.9 tahun) dengan durasi "
            "transaksi lebih cepat (~117 detik), nominal rata-rata ~$258, dan saldo "
            "menengah (~$5,110)."
        ),
        "risk_note": "Efisiensi transaksi tinggi dan profil risiko rendah pada kondisi normal.",
    },
    2: {
        "short_label": "Cluster 2 — Mature / Higher Balance",
        "title": "Cluster 2: Nasabah Saldo Tinggi — Lebih Mature",
        "summary": (
            "Profil nasabah lebih berpengalaman (rata-rata 45.4 tahun) dengan saldo "
            "rekening tertinggi antar cluster (~$5,171), nominal transaksi ~$257, dan "
            "durasi transaksi sedikit lebih panjang."
        ),
        "risk_note": "Profil keuangan paling stabil; cocok diprioritaskan untuk proteksi akun bernilai tinggi.",
    },
}


def infer_age_group(age: float) -> str:
    """Map numeric CustomerAge to the quantile AgeGroup bins used during training."""
    if age <= 32:
        return "Muda"
    if age <= 55:
        return "Dewasa"
    return "Senior"


class TransactionPredictor:
    """Loads the tuned Random Forest model and performs single & batch inference."""

    def __init__(
        self,
        model_path: Path | str = DEFAULT_MODEL_PATH,
        data_path: Path | str = DEFAULT_DATA_PATH,
    ) -> None:
        self.model_path = Path(model_path)
        self.data_path = Path(data_path)
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model file not found: {self.model_path}")

        self.model = joblib.load(self.model_path)
        self.estimator = (
            self.model.best_estimator_
            if hasattr(self.model, "best_estimator_")
            else self.model
        )
        self.feature_cols: list[str] = list(self.estimator.feature_names_in_)
        self._metadata = self._build_metadata()

    def _build_metadata(self) -> dict[str, Any]:
        """Extract dropdown categories and dataset statistics for the UI."""
        if self.data_path.exists():
            df = pd.read_csv(self.data_path)
            locations = sorted(df["Location"].dropna().unique().tolist())
            channels = sorted(df["Channel"].dropna().unique().tolist())
            occupations = sorted(df["CustomerOccupation"].dropna().unique().tolist())
            tx_types = sorted(df["TransactionType"].dropna().unique().tolist())
            total_rows = len(df)
            cluster_counts = df["Target"].value_counts().sort_index().to_dict()
        else:
            locations = ["Atlanta", "Boston", "Charlotte", "Chicago", "Detroit", "Houston", "Memphis", "Oklahoma City", "San Diego"]
            channels = ["ATM", "Branch", "Online"]
            occupations = ["Doctor", "Engineer", "Retired", "Student"]
            tx_types = ["Credit", "Debit"]
            total_rows = 1945
            cluster_counts = {0: 554, 1: 691, 2: 700}

        importances = pd.Series(
            self.estimator.feature_importances_, index=self.feature_cols
        ).sort_values(ascending=False)

        return {
            "locations": locations,
            "channels": channels,
            "occupations": occupations,
            "transaction_types": tx_types,
            "total_rows": total_rows,
            "cluster_counts": cluster_counts,
            "best_params": getattr(self.model, "best_params_", {}),
            "num_features": len(self.feature_cols),
            "top_features": importances.head(12),
        }

    @property
    def metadata(self) -> dict[str, Any]:
        return self._metadata

    def prepare_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply consistent AgeGroup derivation and One-Hot Encoding aligned to training features."""
        work = df.copy()
        if "AgeGroup" not in work.columns or work["AgeGroup"].isna().any():
            inferred = work["CustomerAge"].astype(float).apply(infer_age_group)
            if "AgeGroup" not in work.columns:
                work["AgeGroup"] = inferred
            else:
                work["AgeGroup"] = work["AgeGroup"].fillna(inferred)

        # Use drop_first=False so single-row inputs retain their category indicator;
        # reindex(columns=self.feature_cols) automatically drops reference categories
        # and aligns all 55 columns exactly as seen during training.
        encoded = pd.get_dummies(work, columns=CATEGORICAL_COLUMNS, drop_first=False)
        aligned = encoded.reindex(columns=self.feature_cols, fill_value=0)
        return aligned

    def predict_single(
        self,
        transaction_amount: float,
        customer_age: float,
        transaction_duration: float,
        login_attempts: float,
        account_balance: float,
        transaction_type: str,
        location: str,
        channel: str,
        customer_occupation: str,
    ) -> dict[str, Any]:
        """Predict cluster assignment and probabilities for a single transaction."""
        age_group = infer_age_group(customer_age)
        row = pd.DataFrame(
            [
                {
                    "TransactionAmount": float(transaction_amount),
                    "CustomerAge": float(customer_age),
                    "TransactionDuration": float(transaction_duration),
                    "LoginAttempts": float(login_attempts),
                    "AccountBalance": float(account_balance),
                    "TransactionType": transaction_type,
                    "Location": location,
                    "Channel": channel,
                    "CustomerOccupation": customer_occupation,
                    "AgeGroup": age_group,
                }
            ]
        )

        X_ready = self.prepare_features(row)
        pred_cluster = int(self.model.predict(X_ready)[0])
        proba = self.model.predict_proba(X_ready)[0]
        classes = [int(c) for c in self.estimator.classes_]

        probabilities = {
            CLUSTER_PROFILES[cls]["short_label"]: float(prob)
            for cls, prob in zip(classes, proba)
        }

        return {
            "cluster": pred_cluster,
            "age_group": age_group,
            "confidence": float(proba[classes.index(pred_cluster)]),
            "probabilities": probabilities,
            "profile": CLUSTER_PROFILES[pred_cluster],
        }

    def predict_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        """Run vectorized predictions on a DataFrame of transactions."""
        missing = [col for col in REQUIRED_INPUT_COLUMNS if col not in df.columns]
        if missing:
            raise ValueError(
                f"Kolom wajib tidak ditemukan di CSV: {', '.join(missing)}"
            )

        work = df.copy()
        if "Target" in work.columns:
            features_input = work.drop(columns=["Target"])
        else:
            features_input = work

        X_ready = self.prepare_features(features_input)
        preds = self.model.predict(X_ready)
        probas = self.model.predict_proba(X_ready).max(axis=1)

        result = df.copy()
        result["Predicted_Cluster"] = preds.astype(int)
        result["Cluster_Profile"] = [
            CLUSTER_PROFILES[int(c)]["short_label"] for c in preds
        ]
        result["Confidence"] = [round(float(p), 4) for p in probas]
        return result


def get_example_transactions() -> list[list[Any]]:
    """Return 3 verified example transactions covering Clusters 0, 1, and 2."""
    return [
        # Cluster 0 example
        [106.23, 51, 86, 1, 9095.14, "Credit", "Detroit", "Branch", "Engineer"],
        # Cluster 1 example
        [92.15, 18, 172, 1, 781.68, "Debit", "Oklahoma City", "ATM", "Student"],
        # Cluster 2 example
        [190.02, 21, 173, 1, 1528.81, "Debit", "Memphis", "Online", "Student"],
    ]
