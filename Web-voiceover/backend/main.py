from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from gtts import gTTS
import os
import uuid

app = FastAPI()

# Izinkan frontend mengakses backend (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/convert")
async def text_to_speech(data: dict):
    text = data.get("text")
    lang = data.get("lang", "id") # Default Bahasa Indonesia

    if not text:
        raise HTTPException(status_code=400, detail="Teks tidak boleh kosong")

    try:
        # Generate nama file unik agar tidak bentrok
        filename = f"{uuid.uuid4()}.mp3"
        filepath = os.path.join(os.getcwd(), filename)
        
        # Proses TTS
        tts = gTTS(text=text, lang=lang)
        tts.save(filepath)

        return FileResponse(filepath, media_type="audio/mpeg", filename="voiceover.mp3")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Menjalankan server: uvicorn main:app --reload