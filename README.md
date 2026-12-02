<h1>
  <img src="assets/logo.png" alt="Strayline Logo" height="30" align="absmiddle" />  Strayline
</h1>

**Catch what strays before it clears.** — Aplikasi web *risk screening* untuk memeriksa seberapa tidak biasa sebuah transaksi keuangan, lengkap dengan **skor waspada (0–100)**, status risiko, saran tindakan, dan penjelasan penyebabnya dalam bahasa yang mudah dipahami.

![Strayline Dashboard](images/strayline-dashboard.png)

---

## Cara Kerja

```mermaid
flowchart LR
    A["Input Transaksi / File .csv"] --> B["Isolation Forest (6 Fitur Perilaku)"]
    B --> C["Skor Waspada 0–100"]
    C --> D["Status: Aman · Perlu dicek · Mencurigakan"]
    C --> E["Analisis What-If: Faktor Penyebab"]
```

|    Rentang Skor    | Status                    | Arti & Tindakan                                              |
| :-----------------: | :------------------------ | :----------------------------------------------------------- |
|  **0 – 39**  | 🟢 **Aman**         | Pola transaksi wajar; dapat langsung disetujui               |
| **40 – 74** | 🟡 **Perlu dicek**  | Ada angka yang menyimpang dari kebiasaan; tinjau singkat     |
| **75 – 100** | 🔴 **Mencurigakan** | Pola jarang ditemui; tahan sementara & konfirmasi ke nasabah |

---

## Fitur Utama

| Halaman                 | Fungsi                                                                                                                                                                                          |
| :---------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Dashboard**     | Ringkasan volume & keamanan data acuan, **Transaksi Sorotan** (cincin skor + arah mutasi), donat sebaran risiko, **Quick Check** *real-time*, dan grafik rasio risiko per nominal |
| **Cek Transaksi** | Formulir pemeriksaan detail dengan 4 contoh cepat, gauge skor, faktor penyebab, serta pencatatan keputusan sesi                                                                                 |
| **Impor Data**    | Unggah daftar transaksi (`.csv`) untuk menyaring banyak transaksi sekaligus, filter per status, klik baris untuk detail, dan unduh hasil                                                      |
| **Analitik**      | Breakdown penyebab transaksi paling sering ditandai serta perbandingan risiko per jalur, jenis transaksi, dan pekerjaan                                                                         |
| **Tentang**       | Penjelasan cara kerja dalam bahasa awam, batasan data, dan catatan arsitektur model                                                                                                             |

---

## Menjalankan Aplikasi

```bash
pip install -r requirements.txt
python app.py
```

Buka **`http://127.0.0.1:7860`** di browser *(dokumentasi REST API tersedia di `/docs`)*.

---

## Struktur Proyek

```text
├── app.py                     # FastAPI backend & REST API
├── assets/
│   ├── logo.png               # Logo & favicon Strayline
│   ├── index.html             # Antarmuka bento 5 halaman
│   ├── style.css              # Dark matte design system
│   ├── app.js                 # Grafik SVG & interaksi live
│   └── template_transaksi.csv # Contoh format impor (.csv)
├── src/
│   ├── risk_engine.py         # IsolationForest + kalibrasi skor + faktor penyebab
│   └── predictor.py           # Modul inferensi riset awal (K-Means + RF)
├── data/                      # Dataset mentah (2.537 baris) & hasil clustering
├── models/                    # risk_model.pkl (aktif) & model riset awal (*.h5)
├── notebooks/                 # Notebook eksplorasi K-Means & Random Forest
├── images/                    # Screenshot dashboard & visualisasi EDA
└── requirements.txt
```

<details>
<summary><strong>Format Impor (.csv), Batasan & Latih Ulang Model</strong></summary>

- **Kolom wajib `.csv`:** `TransactionAmount`, `AccountBalance`, `TransactionDuration`, `LoginAttempts`, `CustomerAge`.
- **Kolom opsional:** `TransactionID`, `Channel`, `Location`, `TransactionType` *(template tersedia di [assets/template_transaksi.csv](assets/template_transaksi.csv))*.
- **Batasan:** Dataset contoh tidak memiliki label fraud asli, sehingga skor menunjukkan tingkat *anomali* (seberapa tidak biasa suatu transaksi), bukan bukti penipuan. Hanya 5 fitur numerik di atas yang memengaruhi skor; data acuan terdiri dari 2.399 transaksi bersih (dilatih tanpa membuang outlier).
- **Latih ulang model:**
  ```bash
  python -m src.risk_engine --train
  ```

</details>

<details>
<summary><strong>Riset Awal: K-Means + Random Forest (Notebooks & EDA)</strong></summary>

Folder `notebooks/` mendokumentasikan eksperimen awal proyek ini (EDA, K-Means `k=3` dengan Silhouette `0.50`, serta klasifikasi Decision Tree `0.96` & Random Forest `0.99`).

> [!NOTE]
> Evaluasi lanjutan menemukan bahwa klaster pada notebook tersebut 100% ditentukan oleh fitur `Location` (karena di-`LabelEncoder` menjadi angka sebelum K-Means), sedangkan akurasi fitur numerik saja sebesar `0.33`. Karena itu, model tersebut tidak dipakai pada mesin skor Strayline dan dipertahankan sebagai dokumentasi riset.

![Correlation Matrix](<images/Correlation%20Matrix.png>)
![Feature Distribution](<images/Feature%20Distribution.png>)

</details>
