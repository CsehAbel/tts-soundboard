import asyncio
import io
from urllib.parse import quote
from flask import Flask, request, send_file, make_response
from deep_translator import GoogleTranslator
import edge_tts

app = Flask(__name__)

@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Expose-Headers"] = "X-Translated-Text"
    response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response

@app.route("/health", methods=["GET", "OPTIONS"])
def health():
    if request.method == "OPTIONS":
        return make_response("", 204)
    return {"status": "ok"}

@app.route("/tts", methods=["POST", "OPTIONS"])
def tts():
    if request.method == "OPTIONS":
        return make_response("", 204)

    data = request.get_json(force=True)
    text = (data.get("text") or "").strip()
    voice = data.get("voice") or "de-DE-KatjaNeural"
    rate = data.get("rate") or "+0%"
    pitch = data.get("pitch") or "+0Hz"
    translate_to = (data.get("translate_to") or "").strip()

    if not text:
        return {"error": "Kein Text angegeben"}, 400

    spoken_text = text
    if translate_to:
        try:
            spoken_text = GoogleTranslator(source="auto", target=translate_to).translate(text)
        except Exception as e:
            return {"error": f"Übersetzung fehlgeschlagen: {e}"}, 500

    async def generate():
        kwargs = {"text": spoken_text, "voice": voice}
        if rate and rate != "+0%":
            kwargs["rate"] = rate
        if pitch and pitch != "+0Hz":
            kwargs["pitch"] = pitch

        communicate = edge_tts.Communicate(**kwargs)
        audio_bytes = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_bytes.extend(chunk["data"])
        return bytes(audio_bytes)

    try:
        mp3_data = asyncio.run(generate())
        resp = make_response(send_file(
            io.BytesIO(mp3_data),
            mimetype="audio/mpeg",
            as_attachment=False,
            download_name="speech.mp3"
        ))
        resp.headers["X-Translated-Text"] = quote(spoken_text)
        return resp
    except Exception as e:
        return {"error": str(e)}, 500

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)

