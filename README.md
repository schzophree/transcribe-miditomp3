# 🎵 MP3 to MIDI Transcriber

Aplikasi web untuk mengubah file audio (MP3, WAV, FLAC) menjadi file MIDI dengan pemisahan instrumen menggunakan AI.

![Python](https://img.shields.io/badge/Python-3.11+-blue)
![Flask](https://img.shields.io/badge/Flask-3.0+-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

## ✨ Fitur

- 🎹 **Pemisahan Instrumen** — Pilih instrumen spesifik (Piano, Guitar, Bass, Drums, Vocals, dll) dan AI akan memisahkannya dari audio campuran
- 🎼 **Audio to MIDI** — Konversi audio menjadi file MIDI yang akurat
- 📤 **Upload & Download** — Upload file audio, download file MIDI
- 🖥️ **UI Modern** — Antarmuka web yang bersih dan responsif

## 🛠️ Teknologi

| Komponen | Library | Fungsi |
|----------|---------|--------|
| Backend API | **Flask** | Menerima upload, mengirim response |
| Source Separation | **Demucs** (`htdemucs_6s`) | Memisahkan audio menjadi 6 stem (vocals, drums, bass, guitar, piano, other) |
| Audio → MIDI | **Basic-Pitch** (by Spotify) | Mengubah audio single-instrument menjadi file MIDI |
| Frontend | **HTML + CSS + JS** | Antarmuka web |

## 🎼 Mapping Instrumen

| Instrumen | Demucs Stem | Keterangan |
|-----------|-------------|------------|
| Piano | `piano` | Stem dedicated |
| Acoustic Guitar | `guitar` | Stem dedicated |
| Bass Guitar | `bass` | Stem dedicated |
| Drums | `drums` | Stem dedicated |
| Vocals | `vocals` | Stem dedicated |
| Violin | `other` | Gabungan instrumen lain |
| Flute | `other` | Gabungan instrumen lain |
| Trumpet | `other` | Gabungan instrumen lain |

## 🚀 Cara Menjalankan

### Lokal

```bash
# 1. Clone repository
git clone https://github.com/schzophree/transcribe-miditomp3.git
cd transcribe-miditomp3

# 2. Install dependencies
pip install -r requirements.txt

# 3. Jalankan server
python server.py

# 4. Buka browser
# http://localhost:5000
```

> **Note:** Pertama kali menjalankan, model AI (Demucs ~1.5GB) akan di-download otomatis.

### Google Cloud Run

```bash
# Build & Deploy
gcloud run deploy transcribe-midi \
  --source . \
  --region asia-southeast1 \
  --memory 4Gi \
  --cpu 2 \
  --timeout 300 \
  --allow-unauthenticated
```

## 📁 Struktur Project

```
transcribe-miditomp3/
├── index.html          # Frontend HTML
├── style.css           # Stylesheet
├── server.py           # Flask backend (Demucs + Basic-Pitch)
├── requirements.txt    # Python dependencies
├── Dockerfile          # Container untuk Cloud Run
├── .dockerignore       # File yang diabaikan Docker
└── .gitignore          # File yang diabaikan Git
```

## 📝 API Endpoint

| Method | Endpoint | Fungsi |
|--------|----------|--------|
| `GET` | `/` | Serve frontend |
| `GET` | `/health` | Health check |
| `POST` | `/transcribe` | Upload audio → download MIDI |

### POST /transcribe

**Request** (multipart form-data):
- `file` — File audio (MP3, WAV, FLAC)
- `instrument` — Nama instrumen (Piano, Drums, dll)
- `timeSignature` — Time signature (auto, 4/4, 3/4, dll)
- `keySignature` — Key signature (auto, C, G, dll)

**Response**: File MIDI (`.mid`)

## ⚠️ Catatan

- Model Demucs `htdemucs_6s` memiliki stem khusus untuk Piano dan Guitar, tapi kualitas separasi tidak 100% sempurna
- Untuk instrumen lain (Violin, Flute, Trumpet), masuk ke stem "other" (gabungan)
- Gunakan GPU (CUDA) untuk proses yang lebih cepat
- Rekomendasi: upload audio dengan durasi < 5 menit untuk hasil optimal

## 📄 License

MIT License
