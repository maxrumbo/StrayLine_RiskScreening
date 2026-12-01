<p align="left">
  <img src="assets/logo.png" alt="Strayline Logo" width="56" />
</p>

# Strayline

> Catch what strays before it clears.

**Strayline** adalah aplikasi web yang menilai seberapa tidak biasa sebuah transaksi keuangan. Setiap transaksi mendapat **skor waspada 0–100**, status (**Aman** / **Perlu dicek** / **Mencurigakan**), saran tindakan, dan penjelasan faktor yang membuat skornya naik, dalam bahasa yang bisa dipahami non-teknis.

```bash
pip install -r requirements.txt
python app.py        # lalu buka http://127.0.0.1:7860
```

## Fitur

| Tab | Fungsi |
| :--- | :--- |
| **Beranda** | Halaman pengantar yang memandu pengguna baru: penjelasan singkat, skala skor waspada, dan 3 contoh nyata siap klik |
| **Cek Transaksi** | Periksa satu transaksi: skor waspada, status, saran tindakan, dan "Apa yang membuat skornya naik?" |
| **Cek Banyak (CSV)** | Unggah file CSV, lihat daftar transaksi diurutkan dari yang paling mencurigakan, filter per status, unduh hasil |
| **Ringkasan** | Gambaran umum data pembanding: sebaran status, perbandingan per jalur/jenis/pekerjaan, dan penyebab paling sering |
| **Tentang** | Cara kerja dalam bahasa awam, batasan data, dan catatan teknis (terlipat) |

## Cara Kerja Singkat

1. **Belajar dari data:** Isolation Forest mempelajari pola transaksi "biasa" dari data pembanding (nominal, saldo, durasi, percobaan login, usia, dan rasio nominal terhadap saldo).
2. **Mengukur kejanggalan:** skor mentah dikalibrasi ke persentil data pembanding lalu dipetakan ke 0–100. Ambang: Sedang ≥ 40, Tinggi ≥ 75.
3. **Menjelaskan alasannya:** tiap fitur diganti dengan nilai mediannya (analisis *what-if*) dan penurunan skor dihitung sebagai kontribusi faktor tersebut.

Model dilatih **tanpa membuang outlier**, karena outlier adalah hal yang dicari.

### Batasan

- **Skor anomali bukan bukti penipuan.** Dataset tidak memiliki label fraud asli.
- Hanya 5 angka yang memengaruhi skor: nominal, saldo, durasi, percobaan login, usia. Channel, lokasi, tipe transaksi, dan pekerjaan dipakai sebagai keterangan dan ringkasan.
- Data pembanding berupa 2.399 transaksi contoh dalam satu hari. Untuk penggunaan nyata, latih ulang dengan data historis sendiri.

### Format CSV untuk Pantau Transaksi

Kolom wajib: `TransactionAmount`, `AccountBalance`, `TransactionDuration`, `LoginAttempts`, `CustomerAge`.
Kolom opsional untuk keterangan: `TransactionID`, `Channel`, `Location`, `TransactionType`. Template ada di [assets/template_transaksi.csv](assets/template_transaksi.csv).

## Struktur Proyek

```text
├── app.py                          # Backend FastAPI + REST API & web server
├── assets/
│   ├── logo.svg                    # Logo vektor presisi Strayline
│   ├── logo.png                    # Logo PNG Strayline (512×512)
│   ├── favicon.png                 # Favicon rounded-square (64×64)
│   ├── index.html                  # Antarmuka web 5 halaman (Beranda, Cek, Batch, Ringkasan, Tentang)
│   ├── style.css                   # Sistem desain 1-tone (kartu 16px, kontrol 10px)
│   ├── app.js                      # Logika interaktif, drag-and-drop CSV, panel detail slide-over
│   └── template_transaksi.csv      # Template unggahan CSV
├── src/
│   ├── risk_engine.py              # Skor anomali + penjelasan faktor (dipakai aplikasi)
│   └── predictor.py                # Inferensi model riset awal (K-Means + RF)
├── data/
│   ├── transactions_raw.csv        # Data mentah (2.537 baris) untuk melatih skor anomali
│   ├── data_clustering.csv         # Hasil clustering (riset awal)
│   └── data_clustering_inverse.csv
├── models/
│   ├── risk_model.pkl              # Isolation Forest + kalibrasi (dipakai aplikasi)
│   └── *.h5                        # Model riset awal (K-Means, PCA, Decision Tree, Random Forest)
├── notebooks/                      # Notebook riset awal: clustering dan klasifikasi
├── images/                         # Visualisasi EDA
└── requirements.txt
```

Melatih ulang model skor anomali:

```bash
python -m src.risk_engine --train
```

## Riset Awal: K-Means + Random Forest

Folder `notebooks/` berisi pipeline awal proyek ini: EDA, preprocessing, K-Means (`k=3`, Silhouette 0.50), lalu klasifikasi segmen dengan Decision Tree dan Random Forest (akurasi uji 0.96 dan 0.99).

> [!IMPORTANT]
> Analisis lanjutan menunjukkan klaster tersebut hampir sepenuhnya ditentukan oleh `Location`: ke-43 lokasi masing-masing masuk tepat satu klaster, dan Random Forest yang hanya memakai fitur angka akurat 0.33 (setara tebakan acak). Penyebabnya, `Location` di-`LabelEncoder` menjadi angka 0–42 sebelum masuk K-Means. Akurasi 0.99 itu mengukur seberapa baik model menebak kelompok kota, bukan perilaku transaksi atau fraud. Karena itu model ini **tidak dipakai** pada aplikasi Strayline; notebook dipertahankan sebagai dokumentasi proses belajar.

Visualisasi EDA dari tahap tersebut:

![Correlation Matrix](images/Correlation%20Matrix.png)
![Feature Distribution](images/Feature%20Distribution.png)
