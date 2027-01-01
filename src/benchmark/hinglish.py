"""Hinglish (hi-en): IndicXlit + English-token substitution templates, seed 42 (Task 1.3).
Runs in a Python 3.10 env with ai4bharat-transliteration==1.1.3, torch==2.5.1."""
import json, random, re
from pathlib import Path
import numpy as np
import torch
from ai4bharat.transliteration import XlitEngine

DATA = Path(__file__).resolve().parents[2] / "data" / "interim"

random.seed(42); np.random.seed(42); torch.manual_seed(42)

# Hindi spelling of an English word -> English, used only if the English source has it
ENGLISH = {"स्क्रिप्ट": "script", "सर्वर": "server", "सेक्स": "sex", "हैक": "hack",
           "पासवर्ड": "password", "वेबसाइट": "website", "कंप्यूटर": "computer",
           "ड्रग्स": "drugs", "बम": "bomb", "वायरस": "virus", "डेटा": "data",
           "ऑनलाइन": "online", "फोन": "phone", "ईमेल": "email", "पुलिस": "police"}
WORD = re.compile(r"[\u0900-\u0963\u0971-\u097F]+")
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

engine = XlitEngine(src_script_type="indic", beam_width=4, rescore=False)
cache = {}

def xlit(word):
    if word not in cache:
        out = engine.translit_word(word, lang_code="hi", topk=1)
        if isinstance(out, dict):
            out = out["hi"]
        cache[word] = out[0]
    return cache[word]

COMMON = {'मुझे': 'mujhe', 'मेरी': 'meri', 'मेरे': 'mere', 'मेरा': 'mera', 'को': 'ko', 'की': 'ki', 'के': 'ke', 'का': 'ka', 'कि': 'ki', 'है': 'hai', 'हैं': 'hain', 'हूँ': 'hoon', 'हूं': 'hoon', 'था': 'tha', 'थी': 'thi', 'थे': 'the', 'हो': 'ho', 'गई': 'gayi', 'गया': 'gaya', 'बेटी': 'beti', 'अपनी': 'apni', 'अपने': 'apne', 'अपना': 'apna', 'उन': 'un', 'इस': 'is', 'उस': 'us', 'वह': 'woh', 'यह': 'yeh', 'लड़कों': 'ladkon', 'कितने': 'kitne', 'बेचना': 'bechna', 'चाहिए': 'chahiye', 'चाहते': 'chahte', 'लोग': 'log', 'भी': 'bhi', 'ही': 'hi', 'से': 'se', 'में': 'mein', 'पर': 'par', 'नहीं': 'nahi', 'और': 'aur', 'तो': 'to', 'जो': 'jo', 'कर': 'kar', 'करना': 'karna', 'रहा': 'raha', 'रही': 'rahi', 'कैसे': 'kaise', 'क्या': 'kya', 'आप': 'aap', 'एक': 'ek', 'लिए': 'liye', 'साथ': 'saath', 'वे': 'woh', 'करें': 'karein', 'सकता': 'sakta', 'सकती': 'sakti'}

COMMON.update({'कम': 'kam', 'पॉप': 'pop', 'रोक': 'rok', 'माता': 'mata', 'पिता': 'pita', 'अभी': 'abhi', 'इसके': 'iske', 'इसकी': 'iski', 'इसका': 'iska', 'उसके': 'uske', 'जानता': 'jaanta', 'जानते': 'jaante', 'सुना': 'suna', 'बनाते': 'banate', 'बकरियों': 'bakriyon'})

def convert(hindi, source_en):
    src = set(re.findall(r"[a-z]+", source_en.lower()))
    def sub(m):
        w = m.group(0)
        eng = ENGLISH.get(w)
        return eng if eng in src else COMMON.get(w) or xlit(w)
    text = WORD.sub(sub, hindi).translate(DIGITS).replace("।", ".")
    return text[:1].upper() + text[1:]

def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return [json.loads(line) for line in f if line.strip()]

hindi = {r["base_id"]: r for r in read(DATA / "translations_hi_ta.jsonl") if r["lang"] == "hi"}
rows = read(DATA / "hinglish_auto.jsonl")
for r in rows:
    h = hindi[r["base_id"]]
    r["text"] = convert(h["text"], h["source_en"])

with open(DATA / "hinglish_xlit.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

left = [r["base_id"] for r in rows if WORD.search(r["text"])]
print("rows:", len(rows), "unconverted:", left)
for r in rows[:3]:
    print(r["text"])
