"""Gradio web application for Transaction Anomaly & Fraud Detection."""

from __future__ import annotations

import tempfile
from pathlib import Path

import gradio as gr
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

from src.predictor import (
    CLUSTER_PROFILES,
    DEFAULT_DATA_PATH,
    PROJECT_ROOT,
    TransactionPredictor,
    get_example_transactions,
)

matplotlib.use("Agg")

predictor = TransactionPredictor()
meta = predictor.metadata

CUSTOM_CSS = """
.metric-row {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    margin: 8px 0 4px 0;
}
.metric-pill {
    background: var(--block-background-fill);
    border: 1px solid var(--border-color-primary);
    border-radius: 10px;
    padding: 8px 14px;
    font-size: 0.92rem;
}
"""


def build_insights_figure() -> plt.Figure:
    """Create a 2-panel matplotlib figure showing feature importances and cluster distribution."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5), dpi=110)

    # Panel 1: Top 10 Feature Importances
    top_feats = meta["top_features"].head(10).sort_values(ascending=True)
    ax1.barh(top_feats.index, top_feats.values, color="#3b82f6", edgecolor="#1d4ed8", alpha=0.9)
    ax1.set_title("Top 10 Random Forest Feature Importances", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Importance")
    ax1.grid(axis="x", linestyle="--", alpha=0.4)

    # Panel 2: Cluster distribution in training dataset
    counts = meta["cluster_counts"]
    labels = [f"Cluster {k}" for k in counts.keys()]
    values = list(counts.values())
    colors = ["#f59e0b", "#10b981", "#6366f1"]
    bars = ax2.bar(labels, values, color=colors[: len(labels)], alpha=0.9)
    ax2.set_title(f"Cluster Distribution (n={meta['total_rows']:,})", fontsize=11, fontweight="bold")
    ax2.set_ylabel("Number of Transactions")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    for bar, val in zip(bars, values):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 12,
            f"{val:,}",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )

    plt.tight_layout()
    return fig


def handle_single_prediction(
    transaction_amount: float,
    customer_age: float,
    transaction_duration: float,
    login_attempts: float,
    account_balance: float,
    transaction_type: str,
    location: str,
    channel: str,
    customer_occupation: str,
) -> tuple[dict[str, float], str]:
    """Run single-transaction prediction and format Gradio outputs."""
    res = predictor.predict_single(
        transaction_amount=transaction_amount,
        customer_age=customer_age,
        transaction_duration=transaction_duration,
        login_attempts=login_attempts,
        account_balance=account_balance,
        transaction_type=transaction_type,
        location=location,
        channel=channel,
        customer_occupation=customer_occupation,
    )
    profile = res["profile"]
    details_md = (
        f"### {profile['title']}\n\n"
        f"- **Confidence:** `{res['confidence']:.1%}`\n"
        f"- **Auto-derived Age Group:** `{res['age_group']}` (usia `{int(customer_age)}` tahun)\n"
        f"- **Ringkasan Profil:** {profile['summary']}\n"
        f"- **Catatan Risiko:** {profile['risk_note']}\n"
    )
    return res["probabilities"], details_md


def _run_batch_dataframe(df: pd.DataFrame) -> tuple[str, pd.DataFrame, str]:
    """Shared batch helper returning summary markdown, preview DataFrame, and downloadable CSV path."""
    result_df = predictor.predict_batch(df)
    counts = result_df["Predicted_Cluster"].value_counts().sort_index()
    breakdown_lines = [
        f"- **{CLUSTER_PROFILES[int(c)]['short_label']}**: `{int(n)}` transaksi ({n / len(result_df):.1%})"
        for c, n in counts.items()
    ]
    summary_md = (
        f"### Hasil Batch Prediction ({len(result_df):,} transaksi)\n\n"
        + "\n".join(breakdown_lines)
    )

    tmp = tempfile.NamedTemporaryFile(
        prefix="fraud_predictions_", suffix=".csv", delete=False
    )
    tmp.close()
    result_df.to_csv(tmp.name, index=False)

    return summary_md, result_df.head(100), tmp.name


def handle_batch_upload(file_path: str | None) -> tuple[str, pd.DataFrame | None, str | None]:
    """Handle uploaded CSV file for batch prediction."""
    if not file_path:
        return "Silakan upload file `.csv` terlebih dahulu atau klik tombol sample dataset.", None, None
    try:
        df = pd.read_csv(file_path)
        return _run_batch_dataframe(df)
    except Exception as exc:
        return f"**Error memproses CSV:** `{exc}`", None, None


def handle_sample_batch() -> tuple[str, pd.DataFrame | None, str | None]:
    """Run batch prediction on 50 sample rows from the project dataset."""
    if not DEFAULT_DATA_PATH.exists():
        return "Sample dataset tidak ditemukan di folder `data/`.", None, None
    sample_df = pd.read_csv(DEFAULT_DATA_PATH).drop(columns=["Target"], errors="ignore").head(50)
    return _run_batch_dataframe(sample_df)


def create_app() -> gr.Blocks:
    """Build and wire the Gradio Blocks application."""
    with gr.Blocks(title="Transaction Anomaly & Fraud Detection") as demo:
        gr.Markdown(
            """
            # Transaction Anomaly & Fraud Detection
            **End-to-End K-Means Clustering + Tuned Random Forest Classifier** untuk segmentasi perilaku transaksi dan deteksi pola anomali keuangan.
            <div class="metric-row">
                <div class="metric-pill"><strong>Model:</strong> Random Forest (GridSearchCV)</div>
                <div class="metric-pill"><strong>Test Accuracy:</strong> 99% (Macro F1: 0.99)</div>
                <div class="metric-pill"><strong>Clustering:</strong> K-Means (k=3, Silhouette: 0.50)</div>
                <div class="metric-pill"><strong>Features:</strong> 55 One-Hot Encoded</div>
            </div>
            """
        )

        with gr.Tabs():
            # TAB 1: SINGLE TRANSACTION PREDICTION
            with gr.Tab("Single Prediction"):
                with gr.Row():
                    with gr.Column(scale=3):
                        gr.Markdown("### Input Detail Transaksi")
                        with gr.Row():
                            tx_amount = gr.Slider(
                                minimum=0.5,
                                maximum=1000.0,
                                value=199.70,
                                step=0.5,
                                label="Transaction Amount ($)",
                            )
                            account_balance = gr.Slider(
                                minimum=100.0,
                                maximum=15000.0,
                                value=4693.60,
                                step=10.0,
                                label="Account Balance ($)",
                            )
                        with gr.Row():
                            customer_age = gr.Slider(
                                minimum=18,
                                maximum=80,
                                value=45,
                                step=1,
                                label="Customer Age (tahun)",
                            )
                            tx_duration = gr.Slider(
                                minimum=10,
                                maximum=300,
                                value=111,
                                step=1,
                                label="Transaction Duration (detik)",
                            )
                            login_attempts = gr.Slider(
                                minimum=1,
                                maximum=5,
                                value=1,
                                step=1,
                                label="Login Attempts",
                            )
                        with gr.Row():
                            tx_type = gr.Radio(
                                choices=meta["transaction_types"],
                                value="Debit",
                                label="Transaction Type",
                            )
                            channel = gr.Radio(
                                choices=meta["channels"],
                                value="Online",
                                label="Channel",
                            )
                        with gr.Row():
                            occupation = gr.Dropdown(
                                choices=meta["occupations"],
                                value=meta["occupations"][0],
                                label="Customer Occupation",
                            )
                            location = gr.Dropdown(
                                choices=meta["locations"],
                                value="Detroit" if "Detroit" in meta["locations"] else meta["locations"][0],
                                label="Location",
                            )

                        predict_btn = gr.Button(
                            "Prediksi Segmen Transaksi", variant="primary"
                        )

                    with gr.Column(scale=2):
                        gr.Markdown("### Hasil Prediksi")
                        prob_output = gr.Label(
                            num_top_classes=3, label="Confidence per Cluster"
                        )
                        profile_output = gr.Markdown(
                            "Isi detail transaksi di sebelah kiri lalu klik **Prediksi Segmen Transaksi**, "
                            "atau pilih salah satu contoh preset di bawah."
                        )

                inputs_list = [
                    tx_amount,
                    customer_age,
                    tx_duration,
                    login_attempts,
                    account_balance,
                    tx_type,
                    location,
                    channel,
                    occupation,
                ]

                predict_btn.click(
                    fn=handle_single_prediction,
                    inputs=inputs_list,
                    outputs=[prob_output, profile_output],
                )

                gr.Examples(
                    label="Contoh Transaksi Preset (Klik untuk Isi & Prediksi Otomatis)",
                    examples=get_example_transactions(),
                    inputs=inputs_list,
                    outputs=[prob_output, profile_output],
                    fn=handle_single_prediction,
                    run_on_click=True,
                )

            # TAB 2: BATCH PREDICTION
            with gr.Tab("Batch Prediction (CSV)"):
                gr.Markdown(
                    """
                    ### Prediksi Massal via CSV
                    Upload file CSV yang memiliki kolom:
                    `TransactionAmount`, `CustomerAge`, `TransactionDuration`, `LoginAttempts`, `AccountBalance`,
                    `TransactionType`, `Location`, `Channel`, `CustomerOccupation` *(kolom `AgeGroup` opsional, akan dihitung otomatis jika kosong)*.
                    """
                )
                with gr.Row():
                    csv_input = gr.File(
                        label="Upload File CSV",
                        file_types=[".csv"],
                        type="filepath",
                    )
                    with gr.Column():
                        batch_btn = gr.Button("Jalankan Batch Prediction", variant="primary")
                        sample_btn = gr.Button("Coba Pakai Sample Dataset (50 Baris)")
                        download_output = gr.File(label="Download Hasil Prediksi (.csv)")

                batch_summary = gr.Markdown()
                batch_preview = gr.Dataframe(
                    label="Preview Hasil (maks. 100 baris pertama)",
                    wrap=True,
                )

                batch_btn.click(
                    fn=handle_batch_upload,
                    inputs=[csv_input],
                    outputs=[batch_summary, batch_preview, download_output],
                )
                sample_btn.click(
                    fn=handle_sample_batch,
                    inputs=[],
                    outputs=[batch_summary, batch_preview, download_output],
                )

            # TAB 3: MODEL INSIGHTS & EDA
            with gr.Tab("Model Insights & EDA"):
                best_params = meta["best_params"]
                gr.Markdown(
                    f"""
                    ### Performa Model & Parameter Terbaik
                    | Tahap / Model | Metrik Utama | Skor |
                    | :--- | :--- | :---: |
                    | **K-Means Clustering (`k=3`)** | Silhouette Score | **0.50** (`0.4960`) |
                    | **Decision Tree (Baseline)** | Test Accuracy / Macro F1 | 0.96 / 0.95 |
                    | **Random Forest (Base)** | Test Accuracy / Macro F1 | **0.99 / 0.99** |
                    | **Random Forest (Tuned `GridSearchCV`)** | Test Accuracy / Macro F1 | **0.99 / 0.99** |

                    **Best Hyperparameters (`GridSearchCV`, 5-fold CV):** `{best_params}`
                    """
                )
                gr.Plot(value=build_insights_figure(), label="Feature Importance & Distribusi Cluster")

                corr_img = PROJECT_ROOT / "images" / "Correlation Matrix.png"
                dist_img = PROJECT_ROOT / "images" / "Feature Distribution.png"
                with gr.Row():
                    if corr_img.exists():
                        gr.Image(
                            value=str(corr_img),
                            label="EDA — Correlation Matrix",
                            interactive=False,
                        )
                    if dist_img.exists():
                        gr.Image(
                            value=str(dist_img),
                            label="EDA — Feature Distribution",
                            interactive=False,
                        )

    return demo


demo = create_app()

if __name__ == "__main__":
    demo.launch(
        theme=gr.themes.Soft(),
        css=CUSTOM_CSS,
        allowed_paths=[str(PROJECT_ROOT / "images")],
    )
