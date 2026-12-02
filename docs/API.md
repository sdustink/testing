# API NoDiabeto

Semua endpoint ada di bawah `/api`, memakai JSON, dan (kecuali yang ditandai publik) butuh login. Login memakai cookie `nodiabeto_session` (HttpOnly) yang dikirim browser otomatis selama frontend dibuka dari server yang sama. Dokumentasi interaktif: `/docs`.

Error selalu berbentuk `{"detail": "teks yang bisa langsung ditampilkan"}`. Kode yang dipakai: `401` belum login, `404` tidak ditemukan, `409` email sudah terdaftar, `422` input tidak valid, `429` terlalu banyak percobaan login.

## Auth

| Method | Path | Body | Respons |
|---|---|---|---|
| POST | `/api/auth/signup` | `{fullName, email, password}` (password 8–128 karakter) | `201 {user}`, sekaligus login |
| POST | `/api/auth/login` | `{email, password}` | `{user}` |
| POST | `/api/auth/logout` | | `204` |
| GET | `/api/auth/me` | | `{user}` atau `401` |

`user` = `{id, name, email}`. Email tidak membedakan huruf besar/kecil.

## Prediksi dan riwayat

| Method | Path | Keterangan |
|---|---|---|
| POST | `/api/predictions` | Body: 21 jawaban kuesioner (di bawah). Menjalankan model, menyimpan, mengembalikan hasil lengkap (`201`). |
| GET | `/api/predictions?limit=20&offset=0` | Riwayat, terbaru dulu: `{total, items:[{id, createdAt, riskLevel, riskScore, confidence}]}`. Untuk halaman **History**. |
| GET | `/api/predictions/latest` | Hasil lengkap terakhir, `404` kalau belum ada. |
| GET | `/api/predictions/{id}` | Hasil lengkap satu entri (hanya milik sendiri). |
| DELETE | `/api/predictions/{id}` | `204`. |
| GET | `/api/dashboard` | Satu panggilan untuk **Dashboard**: `{hasResult, total, latest, trend, changeSincePrevious}`. `trend` berisi hingga 12 entri terakhir dari lama ke baru (siap untuk grafik garis). `changeSincePrevious` dalam poin persen, negatif berarti membaik. |

### Body `POST /api/predictions`

Nama field sama dengan kuesioner. Ya/tidak dikirim `1`/`0`. Rentang di luar ini ditolak dengan `422`.

| Field | Nilai |
|---|---|
| `HighBP, HighChol, CholCheck, Smoker, Stroke, HeartDiseaseorAttack, PhysActivity, Fruits, Veggies, HvyAlcoholConsump, AnyHealthcare, NoDocbcCost, DiffWalk` | 0 atau 1 |
| `Sex` | 0 = perempuan, 1 = laki-laki |
| `BMI` | 12–98 (desimal boleh) |
| `GenHlth` | 1 (sangat baik) sampai 5 (buruk) |
| `MentHlth`, `PhysHlth` | 0–30 hari |
| `Age` | 1–13 (1 = 18–24, 2 = 25–29, … 13 = 80+) |
| `Education` | 1–6 |
| `Income` | 1–8 |

### Isi hasil lengkap

Contoh nyata (daftar dipotong agar ringkas):

```json
{
  "riskLevel": "Very high",
  "riskScore": 56.7,
  "confidence": 56.7,
  "meaning": "Your answers look similar to a group where most had prediabetes or diabetes. Please get a blood sugar test from a health professional soon.",
  "riskLevels": [
    {
      "name": "Low",
      "minScore": 0
    },
    {
      "name": "Moderate",
      "minScore": 12
    },
    {
      "name": "High",
      "minScore": 30
    },
    {
      "name": "Very high",
      "minScore": 50
    }
  ],
  "factorsRaising": [
    {
      "feature": "GenHlth",
      "label": "General health",
      "value": 4,
      "valueText": "Fair",
      "impact": 14.6,
      "direction": "raises",
      "consistentWithData": true,
      "kind": "health",
      "modifiable": true
    },
    {
      "feature": "BMI",
      "label": "Body mass index (BMI)",
      "value": 32.3,
      "valueText": "32.3",
      "impact": 13.8,
      "direction": "raises",
      "consistentWithData": true,
      "kind": "health",
      "modifiable": true
    }
  ],
  "factorsLowering": [],
  "allFactors": [
    {
      "feature": "GenHlth",
      "label": "General health",
      "value": 4,
      "valueText": "Fair",
      "impact": 14.6,
      "direction": "raises",
      "consistentWithData": true,
      "kind": "health",
      "modifiable": true
    },
    {
      "feature": "BMI",
      "label": "Body mass index (BMI)",
      "value": 32.3,
      "valueText": "32.3",
      "impact": 13.8,
      "direction": "raises",
      "consistentWithData": true,
      "kind": "health",
      "modifiable": true
    },
    "... 19 more, same shape ..."
  ],
  "recommendations": [
    {
      "id": "test",
      "title": "Get a blood sugar test",
      "reason": "Your answers resemble a group where many people had prediabetes or diabetes. A fasting glucose or HbA1c test at a clinic or Puskesmas is quick and gives a real answer."
    },
    {
      "id": "weight",
      "title": "Work toward a gradual weight loss",
      "reason": "Your BMI is 32.3. Losing even 5 to 7% of body weight lowers diabetes risk, and small steady changes work better than crash diets."
    }
  ],
  "modelDetails": {
    "modelName": "RandomForest",
    "modelVersion": "20261130",
    "predictedClass": "Diabetes",
    "rawClassProbabilities": {
      "No diabetes": 0.1246,
      "Prediabetes": 0.2828,
      "Diabetes": 0.5926
    },
    "note": "Raw probabilities come from a class-balanced model and are NOT calibrated; use riskScore for display."
  },
  "disclaimer": "NoDiabeto is a screening and education tool, not a diagnosis. Only a blood test (fasting glucose or HbA1c) ordered by a health professional can confirm diabetes."
}

```

Hasil tersimpan juga memuat `id`, `createdAt` (UTC, ISO), `answers` (jawaban mentah), dan `answersReadable` (`[{feature, label, value, valueText}]`, untuk daftar "Your answers").

| Field | Arti |
|---|---|
| `riskLevel` | `Low`, `Moderate`, `High`, `Very high` (ambang di `riskLevels`, dalam persen skor) |
| `riskScore` | Persen. Dari orang dengan jawaban serupa di data survei, sekitar segini yang mengidap prediabetes atau diabetes. **Bukan** probabilitas pasti individu. |
| `confidence` | Persen. Didefinisikan `max(skor, 100 - skor)`, yaitu seberapa tegas model condong ke sisi "berisiko" atau "tidak berisiko". Skor 50% berarti 50%. Kalau label "Confidence" di UI dirasa menyesatkan, ganti saja labelnya. |
| `factorsRaising` / `factorsLowering` | Faktor yang boleh ditampilkan ke pengguna (maks 5 dan 3). `impact` dalam **poin persen** terhadap skor dibanding orang seusia. |
| `allFactors` | Semua 21 fitur beserta `impact` dan `consistentWithData`. Untuk debugging atau visualisasi, bukan untuk ditampilkan mentah. |
| `recommendations` | 1–4 saran `{id, title, reason}`, sudah berurutan prioritas. |
| `modelDetails` | Info teknis. `rawClassProbabilities` **tidak terkalibrasi**, jangan ditampilkan ke pengguna. |

Aturan penjelasan faktor: faktor yang arahnya bertentangan dengan tren di data (misalnya "punya penyakit jantung menurunkan risiko") disembunyikan dari `factorsRaising/Lowering` (`consistentWithData: false`). Enam fitur tidak pernah ditampilkan: `CholCheck`, `HvyAlcoholConsump` (artefak menurut EDA), `AnyHealthcare`, `Sex`, `Education`, `Income`.

## Publik

| Path | Isi |
|---|---|
| `GET /api/health` | `{status, modelLoaded}` |
| `GET /api/model/info` | Metrik test, laporan klasifikasi, feature importance (dengan label), ambang level, dan daftar batasan. Cocok untuk bagian "Tentang model" / visualisasi data. |

## Batasan

- Model dilatih dari survei dewasa Amerika Serikat 2015 (BRFSS, setelah deduplikasi). Pola risiko untuk anak muda di Indonesia bisa berbeda, dan angka skor mengikuti proporsi data tersebut, bukan prevalensi Indonesia.
- Kelas prediabetes hanya 2% data dan hampir tidak bisa dibedakan model (precision ~2,5%, recall ~5% di test), sehingga skor menggabungkan prediabetes dan diabetes.
- Jawaban bersifat self-report. `GenHlth`, `DiffWalk`, dan `PhysHlth` bisa sebagian mencerminkan diagnosis yang sudah ada.
- Aplikasi ini alat skrining dan edukasi, bukan diagnosis.
