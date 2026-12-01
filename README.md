# Transaction Anomaly & Fraud Detection Analysis

This project builds an end-to-end machine learning pipeline for financial transaction segmentation and classification to support anomaly identification and fraud detection. It combines **unsupervised clustering (K-Means + PCA)** to discover customer transaction segments with **supervised classification (Decision Tree & Random Forest)** to predict those segments accurately.

## Project Structure

```text
RF-KMeans-FraudDetection-1/
├── data/
│   ├── data_clustering.csv                                  # Scaled dataset with cluster Target labels
│   └── data_clustering_inverse.csv                          # Inverse-transformed dataset with Target labels
├── images/
│   ├── Correlation Matrix.png                               # EDA numerical feature correlation heatmap
│   └── Feature Distribution.png                             # EDA numerical feature histograms
├── models/
│   ├── model_clustering.h5                                  # K-Means clustering model (k=3)
│   ├── PCA_model_clustering.h5                              # K-Means model trained on 2D PCA features
│   ├── decision_tree_model.h5                               # Baseline Decision Tree classifier
│   ├── explore_randomforestclassifier_classification.h5     # Random Forest classifier (default)
│   └── tuning_classification.h5                             # GridSearchCV-tuned Random Forest classifier
├── notebooks/
│   ├── [Clustering]_Final Submission.ipynb                  # Stage 1: EDA, preprocessing, K-Means & PCA
│   └── [Klasifikasi]_Final Submission.ipynb                 # Stage 2: Encoding, classification & tuning
├── src/
│   └── predictor.py                                         # Reusable inference & preprocessing module
├── app.py                                                   # Interactive Gradio web application
├── requirements.txt
└── README.md
```

## Dataset Description

The raw dataset contains **2,537** transaction records across 16 attributes (cleaned to **1,945** rows after removing missing values, duplicates, identifier/date/IP columns, and IQR outliers):
* **Transaction Data:** `TransactionAmount`, `TransactionDate`, `TransactionDuration`, `TransactionType` (Credit/Debit), `Location`.
* **Account & User Data:** `AccountBalance`, `PreviousTransactionDate`, `LoginAttempts`, `CustomerAge`, `CustomerOccupation`.
* **Technical Context:** `Channel` (Online/ATM/Branch), `DeviceID`, `IP Address`, `MerchantID`.

## Workflow

### Stage 1 — Unsupervised Clustering (`[Clustering]_Final Submission.ipynb`)
1. **Exploratory Data Analysis (EDA):** Statistical summaries, correlation heatmap, numerical histograms, and boxplot of transaction amounts by occupation.
2. **Data Cleaning & Preprocessing:** Missing value removal, duplicate removal, dropping non-predictive ID/Date/IP columns, `LabelEncoder` for categorical features, IQR outlier removal, `StandardScaler` normalization, and quantile binning (`AgeGroup`).
3. **K-Means & PCA Modeling:** Optimal cluster selection using `KElbowVisualizer` (silhouette metric), K-Means clustering (`n_clusters=3`, Silhouette Score **0.50**), and 2D PCA cluster visualization & comparison model.
4. **Cluster Interpretation & Export:** Inverse transformation back to original scales and export of labeled datasets (`Target`) to `data/`.

### Stage 2 — Supervised Classification (`[Klasifikasi]_Final Submission.ipynb`)
1. **Feature Encoding:** One-Hot Encoding on the inverse-transformed clustering dataset (`data_clustering_inverse.csv`).
2. **Data Splitting:** Stratified 80/20 train-test split (`1,556` training / `389` test samples).
3. **Baseline Modeling:** Training a **Decision Tree Classifier** baseline.
4. **Model Exploration:** Training an ensemble **Random Forest Classifier** for comparison.
5. **Hyperparameter Tuning:** Optimizing Random Forest via 5-fold `GridSearchCV` (`n_estimators`, `max_depth`, `min_samples_split`).

## Visual Analysis Results (EDA)

### Correlation Matrix (Heatmap)
Linear correlation between numerical variables in the dataset:
![Correlation Matrix](images/Correlation%20Matrix.png)

### Feature Distribution (Histograms)
Frequency distribution of key numerical features prior to modeling:
![Feature Distribution](images/Feature%20Distribution.png)

## Model Evaluation Results

### Clustering
| Model | Clusters (`k`) | Silhouette Score |
| :--- | :---: | :---: |
| **K-Means** | 3 | **0.50** (`0.4960`) |

### Classification (Test Set — 389 samples)
| Evaluation Metric | Decision Tree (Base) | Random Forest (Base) | Random Forest (Tuned) |
| :--- | :---: | :---: | :---: |
| **Accuracy** | 0.96 | **0.99** | **0.99** |
| **Macro Avg Precision** | 0.95 | **0.99** | **0.99** |
| **Macro Avg Recall** | 0.96 | **0.98** | **0.98** |
| **Macro Avg F1-Score** | 0.95 | **0.99** | **0.99** |

The **Random Forest** classifier significantly outperforms the Decision Tree baseline, reaching **99% accuracy** and **0.99 macro F1-score** on the test set.

## How to Run

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Launch Jupyter and run the notebooks in order (working directory inside `notebooks/`):
   1. `notebooks/[Clustering]_Final Submission.ipynb` — generates datasets in `data/` and clustering models in `models/`.
   2. `notebooks/[Klasifikasi]_Final Submission.ipynb` — trains and evaluates classifiers using `data/data_clustering_inverse.csv` and saves models to `models/`.
