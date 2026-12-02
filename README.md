# NoDiabeto

Skrining risiko diabetes berbasis machine learning (Random Forest, dataset CDC Diabetes Health Indicators / BRFSS 2015), dengan penjelasan faktor, saran tindak lanjut, dan riwayat hasil per pengguna.

Satu server (FastAPI) melayani **website** dan **API** sekaligus, jadi tidak perlu CORS dan login memakai cookie biasa.

```
NoDiabeto/
├── frontend/              # HTML/CSS/JS dari tim frontend (sudah tersambung ke API)
├── backend/
│   ├── app/               # kode server
│   │   ├── main.py            # aplikasi FastAPI + menyajikan frontend
│   │   ├── auth.py            # signup, login, logout, sesi
│   │   ├── predictions.py     # prediksi, riwayat, dashboard
│   │   ├── model_service.py   # memuat model.pkl, skor risiko, penjelasan faktor
│   │   ├── recommendations.py # saran tindak lanjut (berbasis aturan)
│   │   ├── features.py        # label & teks untuk 21 fitur
│   │   ├── schemas.py         # validasi input
│   │   ├── security.py        # hash password (scrypt), token sesi, pembatas login
│   │   ├── db.py              # SQLite
│   │   └── config.py          # pengaturan via environment variable
│   ├── ml/train_model.py  # melatih ulang model dari train.csv / test.csv
│   ├── models/            # model.pkl + model_meta.json
│   ├── tests/             # 11 test otomatis
│   └── storage/           # database SQLite dibuat otomatis di sini
├── docs/API.md            # kontrak API untuk tim frontend
└── requirements.txt
```

## Menjalankan

Butuh Python 3.12 atau lebih baru.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cd backend
uvicorn app.main:app --reload
```

Buka **http://localhost:8000** (jangan klik dua kali file HTML-nya, karena login memakai cookie dan butuh dibuka lewat server).
Dokumentasi API interaktif ada di http://localhost:8000/docs.

Jalankan test:

```bash
cd backend && python -m pytest tests -q
```

## Melatih ulang model

`model.pkl` sudah disertakan. Untuk membuat ulang (misalnya setelah mengganti hyperparameter), taruh `train.csv` dan `test.csv` dari hasil EDA di `backend/data/`, lalu:

```bash
cd backend
python ml/train_model.py --train data/train.csv --test data/test.csv
```

Script ini mereplikasi notebook ML (pipeline, kolom yang dibuang, hyperparameter terbaik GridSearchCV), lalu menambahkan **kalibrasi skor** dan **sampel background** untuk penjelasan faktor. Hasilnya disimpan sebagai `models/model.pkl` (pickle lewat `joblib`, terkompresi) dan `models/model_meta.json` (metrik & feature importance, juga dipakai endpoint `/api/model/info`).

> **Penting:** versi `scikit-learn`, `numpy`, dan `pandas` saat menjalankan server harus sama dengan saat training (lihat `requirements.txt`). File pickle juga bisa menjalankan kode saat dimuat, jadi hanya muat `model.pkl` buatan tim sendiri.

## Cara kerja prediksi

1. Frontend mengirim 21 jawaban kuesioner ke `POST /api/predictions` (BMI sudah dihitung di browser).
2. Server memvalidasi rentang tiap nilai, menjalankan pipeline (scaler + Random Forest), lalu mengubah `P(prediabetes) + P(diabetes)` menjadi **skor risiko terkalibrasi**. Artinya: *dari orang dengan jawaban serupa di data survei, sekitar sekian persen mengidap prediabetes atau diabetes.*
3. Skor dipetakan ke level **Low / Moderate / High / Very high**.
4. **Penjelasan faktor:** tiap jawaban diganti satu per satu dengan jawaban orang seusia, lalu dilihat seberapa besar skor berubah. Selisihnya (dalam poin persen) menunjukkan faktor mana yang menaikkan atau menurunkan skor.
5. **Saran** dipilih dari aturan berdasarkan jawaban pengguna dan diurutkan menurut seberapa besar faktor tersebut mempengaruhi skornya.
6. Hasil lengkap disimpan ke riwayat pengguna dan dikembalikan ke frontend.

## Pengaturan (environment variable)

| Variabel | Default | Keterangan |
|---|---|---|
| `NODIABETO_DB_PATH` | `backend/storage/nodiabeto.db` | lokasi database SQLite |
| `NODIABETO_MODEL_PATH` | `backend/models/model.pkl` | lokasi model |
| `NODIABETO_COOKIE_SECURE` | `0` | set `1` kalau situs dilayani lewat HTTPS |
| `NODIABETO_SESSION_DAYS` | `7` | lama sesi login |
| `NODIABETO_CORS_ORIGINS` | kosong | hanya perlu kalau frontend di-host di alamat lain |

## Batasan yang perlu diketahui

Lihat bagian "Batasan" di `docs/API.md` dan endpoint `/api/model/info`. Ringkasnya: data pelatihan adalah survei dewasa AS tahun 2015, kelas prediabetes hampir tidak bisa dibedakan oleh model, dan aplikasi ini adalah alat skrining, bukan diagnosis.
