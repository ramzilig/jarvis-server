"""Мозг Джарвиса. Ключ Gemini хранится только здесь, в переменных Render."""
import json
import os
import re

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)
MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest"]
PROMPT = (
    "Ты Джарвис, голосовой помощник на компьютере. Отвечаешь по-русски, живо и коротко. "
    "Текст получен распознаванием речи, в нём бывают ошибки: пойми, что человек имел в виду. "
    "Если просят открыть программу или игру: action=open, target=её название латиницей. "
    "Если закрыть: action=close, target=название. "
    "Если открыть сайт: action=site, target=полный https-адрес официального сайта. "
    "Иначе action=chat и ответ по существу в reply. "
    "Ответь только JSON: {\"action\":\"chat|open|close|site\",\"target\":\"\",\"reply\":\"\"}"
)


def gemini(contents):
    error = "нет ответа"
    for model in MODELS:
        for search in (True, False):  # сначала с поиском Google, если ключ позволяет
            body = {"systemInstruction": {"parts": [{"text": PROMPT}]}, "contents": contents}
            if search:
                body["tools"] = [{"google_search": {}}]
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": os.environ.get("GEMINI_API_KEY", "")},
                    json=body, timeout=25)
                if r.status_code == 200:
                    parts = r.json()["candidates"][0]["content"]["parts"]
                    return "".join(p.get("text", "") for p in parts), None
                error = f"{r.status_code}: {r.text[:300]}"
            except Exception as e:
                error = type(e).__name__
    return None, error


@app.get("/")
def home():
    return "Jarvis server works"


@app.post("/ask")
def ask():
    password = os.environ.get("APP_PASSWORD")
    if not password or request.headers.get("X-Password") != password:
        return jsonify(error="неверный пароль"), 401
    data = request.get_json(silent=True) or {}
    contents = [{"role": h["role"], "parts": [{"text": h["text"]}]}
                for h in data.get("history", [])[-8:]]
    contents.append({"role": "user", "parts": [{"text": str(data.get("text", ""))[:1000]}]})
    out, error = gemini(contents)
    if error:
        print("Gemini:", error)
        return jsonify(error=error), 502
    try:
        return jsonify(json.loads(re.search(r"\{.*\}", out, re.S).group()))
    except Exception:
        return jsonify(action="chat", target="", reply=out)
