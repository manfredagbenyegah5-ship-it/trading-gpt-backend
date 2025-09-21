import os, base64, json
from flask import Flask, request, jsonify
from flask_cors import CORS
import requests

app = Flask(__name__)
CORS(app)

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

@app.route("/health")
def health():
    return jsonify({"status":"ok"})

@app.route("/analyze", methods=["POST"])
def analyze():
    if 'image' not in request.files:
        return jsonify({"error":"no image received"}), 400

    f = request.files['image']
    img_bytes = f.read()
    img_b64 = base64.b64encode(img_bytes).decode('utf-8')

    # If no OPENAI_API_KEY provided, return a mock response for testing
    if not OPENAI_API_KEY:
        return jsonify({
            "entry": "1234.56",
            "stop_loss": "1225.00",
            "take_profit": "1280.00",
            "confidence": 60,
            "patterns": ["Bullish Engulfing"],
            "rationale": "Mock response - set OPENAI_API_KEY to get real analysis."
        })

    # Build a careful prompt asking for JSON output
    system_msg = "You are a concise and precise trading assistant. Examine the attached chart image and return JSON only."
    user_msg = (
        "Analyze the attached trading chart screenshot. "
        "Identify recent candlestick patterns and key price levels. "
        "Return JSON ONLY with keys: entry (number), stop_loss (number), take_profit (number), "
        "confidence (0-100 integer), patterns (array of strings), rationale (short text)."
    )

    payload = {
        "model": "gpt-4.1-mini",   # change if you need a different model
        "input": [
            {"role": "system", "content": [{"type":"input_text","text": system_msg}]},
            {"role": "user", "content": [
                {"type":"input_text","text": user_msg},
                {"type":"input_image","image_data": img_b64}
            ]}
        ],
        "temperature": 0.1,
        "max_output_tokens": 800
    }

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json"
    }

    r = requests.post("https://api.openai.com/v1/responses", headers=headers, json=payload)
    if r.status_code != 200:
        return jsonify({"error":"OpenAI API error", "body": r.text}), 500

    body = r.json()
    # Try to extract the model's text output safely
    try:
        text = ""
        for item in body.get("output", []):
            for c in item.get("content", []):
                if c.get("type") == "message":
                    # older structure
                    text += c.get("text","")
                elif c.get("type") == "output_text" or c.get("type") == "text":
                    text += c.get("text","")
                elif "text" in c:
                    text += c.get("text","")
        # try parse JSON out
        parsed = None
        try:
            parsed = json.loads(text)
            return jsonify(parsed)
        except Exception:
            # fallback: return raw text
            return jsonify({"analysis": text})
    except Exception as e:
        return jsonify({"error":"failed to parse OpenAI response", "details": str(e), "raw": body}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
