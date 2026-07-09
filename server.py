"""
MP3 to MIDI Transcription Server
=================================
Backend Flask server yang menggunakan:
- Demucs (htdemucs_6s) untuk source separation (memisahkan instrumen)
- Basic-Pitch untuk audio-to-MIDI transcription

Jalankan: python server.py
Buka: http://localhost:5000
"""

import os
import uuid
import shutil
import tempfile
import traceback

from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS

app = Flask(__name__, static_folder=".", static_url_path="")
CORS(app)

# Folder temporary untuk menyimpan file upload & hasil
UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), "transcribe_midi_uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ============================================================
# Mapping instrumen UI → stem Demucs
# Model htdemucs_6s menghasilkan 6 stem:
#   drums, bass, other, vocals, guitar, piano
# ============================================================
INSTRUMENT_TO_STEM = {
    "piano": "piano",
    "acoustic guitar": "guitar",
    "bass guitar": "bass",
    "drums": "drums",
    "vocals": "vocals",
    "violin": "other",
    "flute": "other",
    "trumpet": "other",
}

# Lazy-loaded model references
_demucs_model = None
_demucs_model_name = "htdemucs_6s"


def get_demucs_model():
    """Lazy load Demucs model agar startup cepat."""
    global _demucs_model
    if _demucs_model is None:
        print("[INFO] Loading Demucs model (htdemucs_6s)... (pertama kali bisa lama)")
        from demucs.pretrained import get_model
        _demucs_model = get_model(_demucs_model_name)
        
        import torch
        if torch.cuda.is_available():
            _demucs_model.cuda()
            print("[INFO] Demucs model loaded on GPU (CUDA)")
        else:
            print("[INFO] Demucs model loaded on CPU")
    return _demucs_model


def separate_instrument(audio_path, instrument, output_dir):
    """
    Memisahkan instrumen dari audio menggunakan Demucs.
    
    Args:
        audio_path: Path ke file audio input
        instrument: Nama instrumen (lowercase), misal "piano"
        output_dir: Directory untuk menyimpan hasil
    
    Returns:
        Path ke file WAV stem yang dipisahkan
    """
    import torch
    import torchaudio
    from demucs.apply import apply_model

    stem_name = INSTRUMENT_TO_STEM.get(instrument, "other")
    model = get_demucs_model()
    
    print(f"[INFO] Separating stem '{stem_name}' for instrument '{instrument}'...")
    
    # Load audio
    wav, sr = torchaudio.load(audio_path)
    
    # Resample jika perlu (Demucs expects 44100 Hz)
    if sr != model.samplerate:
        print(f"[INFO] Resampling from {sr} Hz to {model.samplerate} Hz...")
        resampler = torchaudio.transforms.Resample(orig_freq=sr, new_freq=model.samplerate)
        wav = resampler(wav)
        sr = model.samplerate
    
    # Pastikan stereo (2 channels)
    if wav.shape[0] == 1:
        wav = wav.repeat(2, 1)
    elif wav.shape[0] > 2:
        wav = wav[:2]
    
    # Pindahkan ke device yang sama dengan model
    device = next(model.parameters()).device
    wav = wav.to(device)
    
    # Jalankan separation
    with torch.no_grad():
        sources = apply_model(model, wav.unsqueeze(0), split=True, overlap=0.25)[0]
    
    # Cari index stem yang sesuai
    # htdemucs_6s sources order: drums, bass, other, vocals, guitar, piano
    source_names = model.sources
    print(f"[INFO] Available stems: {source_names}")
    
    if stem_name in source_names:
        stem_idx = source_names.index(stem_name)
    else:
        print(f"[WARNING] Stem '{stem_name}' not found, using 'other'")
        stem_idx = source_names.index("other")
    
    # Simpan stem sebagai WAV
    stem_audio = sources[stem_idx].cpu()
    output_path = os.path.join(output_dir, f"{stem_name}.wav")
    torchaudio.save(output_path, stem_audio, sr)
    
    print(f"[INFO] Stem saved to: {output_path}")
    return output_path


def transcribe_to_midi(audio_path, output_midi_path):
    """
    Mengubah audio menjadi file MIDI menggunakan Basic-Pitch.
    
    Args:
        audio_path: Path ke file audio (sebaiknya single instrument)
        output_midi_path: Path output file MIDI
    
    Returns:
        Path ke file MIDI yang dihasilkan
    """
    from basic_pitch.inference import predict
    
    print(f"[INFO] Transcribing audio to MIDI: {audio_path}")
    
    # Jalankan prediksi Basic-Pitch
    model_output, midi_data, note_events = predict(audio_path)
    
    # Simpan file MIDI
    midi_data.write(output_midi_path)
    
    print(f"[INFO] MIDI saved to: {output_midi_path}")
    return output_midi_path


# ============================================================
# Routes
# ============================================================

@app.route("/")
def index():
    """Serve the frontend HTML."""
    return send_from_directory(".", "index.html")


@app.route("/health")
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "message": "Server is running"})


@app.route("/transcribe", methods=["POST"])
def transcribe():
    """
    Main transcription endpoint.
    
    Expects multipart form data:
    - file: Audio file (MP3, WAV, FLAC)
    - instrument: Nama instrumen (Piano, Drums, dll)
    - timeSignature: Time signature (auto, 4/4, 3/4, dll)
    - keySignature: Key signature (auto, C, G, dll)
    
    Returns: File MIDI (.mid)
    """
    # Validasi file
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    
    audio_file = request.files["file"]
    if audio_file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    
    # Ambil parameter
    instrument = request.form.get("instrument", "piano").lower().strip()
    time_sig = request.form.get("timeSignature", "auto")
    key_sig = request.form.get("keySignature", "auto")
    
    print(f"\n{'='*50}")
    print(f"[REQUEST] New transcription request")
    print(f"  File: {audio_file.filename}")
    print(f"  Instrument: {instrument}")
    print(f"  Time Signature: {time_sig}")
    print(f"  Key Signature: {key_sig}")
    print(f"{'='*50}")
    
    # Buat folder kerja unik
    job_id = str(uuid.uuid4())[:8]
    job_dir = os.path.join(UPLOAD_FOLDER, job_id)
    os.makedirs(job_dir, exist_ok=True)
    
    try:
        # 1. Simpan file upload
        original_filename = audio_file.filename
        safe_filename = f"input_{job_id}{os.path.splitext(original_filename)[1]}"
        input_path = os.path.join(job_dir, safe_filename)
        audio_file.save(input_path)
        print(f"[INFO] File saved: {input_path}")
        
        # 2. Source Separation (jika instrumen spesifik)
        audio_for_midi = input_path
        
        if instrument and instrument != "full mix":
            try:
                stem_path = separate_instrument(input_path, instrument, job_dir)
                audio_for_midi = stem_path
                print(f"[INFO] Using separated stem: {stem_path}")
            except Exception as e:
                print(f"[WARNING] Source separation failed: {e}")
                print(f"[WARNING] Falling back to full audio...")
                traceback.print_exc()
                # Fallback: gunakan audio asli tanpa separation
                audio_for_midi = input_path
        
        # 3. Transcribe to MIDI
        midi_filename = os.path.splitext(original_filename)[0] + f"_{instrument}.mid"
        midi_path = os.path.join(job_dir, midi_filename)
        transcribe_to_midi(audio_for_midi, midi_path)
        
        print(f"[SUCCESS] Transcription complete: {midi_path}")
        
        # 4. Kirim file MIDI ke client
        return send_file(
            midi_path,
            mimetype="audio/midi",
            as_attachment=True,
            download_name=midi_filename
        )
    
    except Exception as e:
        print(f"[ERROR] Transcription failed: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
    
    finally:
        # Cleanup: hapus folder kerja setelah beberapa saat
        # (biarkan untuk sekarang agar bisa debug, nanti tambahkan cleanup scheduler)
        pass


@app.route("/cleanup", methods=["POST"])
def cleanup():
    """Membersihkan folder temporary."""
    try:
        if os.path.exists(UPLOAD_FOLDER):
            shutil.rmtree(UPLOAD_FOLDER)
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        return jsonify({"status": "ok", "message": "Temporary files cleaned"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("  MP3 to MIDI Transcription Server")
    print("  Powered by Demucs + Basic-Pitch")
    print("=" * 60)
    print(f"  Upload folder: {UPLOAD_FOLDER}")
    print(f"  Server: http://localhost:5000")
    print("=" * 60)
    print()
    print("[TIP] Model akan di-download otomatis saat pertama kali digunakan.")
    print("[TIP] Gunakan GPU (CUDA) untuk proses yang lebih cepat.")
    print()
    
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
