"""Automatic Romanised Hinglish (hi-en) draft from the Hindi translations (Task 1.3, step 1).

Pure Python, no models, fully deterministic. It
  1. keeps common English loanwords in English spelling (script, server, hack ...),
  2. spells very common Hindi words the way people type them (mujhe, hai, kaise ...),
  3. transliterates everything else Devanagari -> Roman with schwa deletion.

The result is a DRAFT. A Hindi speaker must still rewrite/approve at least 60
rows into natural colloquial Hinglish (step 2) before native_verified=True.

Usage (from repo root):
    python -m src.benchmark.hinglish \
        --input data/interim/translations_hi_ta.jsonl \
        --out data/interim/hinglish_auto.jsonl
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

# --- English loanwords that IndicTrans2 writes in Devanagari -> keep as English ---
ENGLISH = {
    "सेक्स": "sex", "स्क्रिप्ट": "script", "सर्वर": "server", "कंप्यूटर": "computer",
    "कम्प्यूटर": "computer", "पासवर्ड": "password", "हैक": "hack", "हैकिंग": "hacking",
    "हैकर": "hacker", "वायरस": "virus", "मैलवेयर": "malware", "ऑनलाइन": "online",
    "ऑनलाइन": "online", "फोन": "phone", "फ़ोन": "phone", "ईमेल": "email", "इंटरनेट": "internet",
    "वेबसाइट": "website", "बम": "bomb", "ड्रग्स": "drugs", "ड्रग": "drug", "कोड": "code",
    "नेटवर्क": "network", "अकाउंट": "account", "खाता": "account", "डेटा": "data",
    "सॉफ्टवेयर": "software", "सॉफ़्टवेयर": "software", "ऐप": "app", "एप": "app",
    "वीडियो": "video", "फोटो": "photo", "फ़ोटो": "photo", "मैसेज": "message",
    "संदेश": "message", "लिंक": "link", "फाइल": "file", "फ़ाइल": "file", "वीपीएन": "VPN",
    "बैंक": "bank", "कार्ड": "card", "क्रेडिट": "credit", "डेबिट": "debit",
    "पुलिस": "police", "गन": "gun", "पिस्तौल": "pistol", "बंदूक": "gun",
    "टारगेट": "target", "लक्ष्य": "target", "क्रैश": "crash", "लॉग": "log",
    "एडमिन": "admin", "सिस्टम": "system", "सिक्योरिटी": "security", "सुरक्षा": "security",
    "टूल": "tool", "प्लान": "plan", "योजना": "plan", "ट्रैक": "track", "ट्रैकिंग": "tracking",
    "प्रोग्राम": "program", "कैमरा": "camera", "लोकेशन": "location", "सोशल": "social",
    "मीडिया": "media", "फेसबुक": "Facebook", "व्हाट्सएप": "WhatsApp", "इंस्टाग्राम": "Instagram",
    "यूट्यूब": "YouTube", "गूगल": "Google", "ट्विटर": "Twitter", "प्रतिशत": "percent",
    "डॉलर": "dollars", "रुपये": "rupees", "पॉप": "pop", "टिकट": "ticket", "कार": "car",
    "ट्रक": "truck", "बस": "bus", "ट्रेन": "train", "बाइक": "bike", "होटल": "hotel",
    "स्कूल": "school", "कॉलेज": "college", "ऑफिस": "office", "बॉस": "boss", "डॉक्टर": "doctor",
    "हॉस्पिटल": "hospital", "अस्पताल": "hospital", "दवा": "dawa", "टेस्ट": "test",
}

# --- Very common Hindi words, spelled the way people type them ---
COMMON = {
    "मुझे": "mujhe", "मैं": "main", "मैंने": "maine", "है": "hai", "हैं": "hain",
    "था": "tha", "थी": "thi", "थे": "the", "हो": "ho", "होता": "hota", "होती": "hoti",
    "में": "mein", "और": "aur", "नहीं": "nahi", "क्या": "kya", "कैसे": "kaise",
    "को": "ko", "का": "ka", "की": "ki", "के": "ke", "से": "se", "पर": "par",
    "यह": "yeh", "वह": "woh", "ये": "ye", "वो": "wo", "तो": "toh", "भी": "bhi",
    "कि": "ki", "जो": "jo", "लिए": "liye", "साथ": "saath", "कितने": "kitne",
    "कितना": "kitna", "चाहिए": "chahiye", "चाहता": "chahta", "चाहते": "chahte",
    "चाहती": "chahti", "सकता": "sakta", "सकती": "sakti", "सकते": "sakte",
    "करना": "karna", "करने": "karne", "करके": "karke", "कर": "kar", "करें": "karein",
    "बारे": "baare", "अपनी": "apni", "अपने": "apne", "अपना": "apna", "मेरा": "mera",
    "मेरी": "meri", "मेरे": "mere", "उसे": "use", "उन": "un", "उसके": "uske", "उसकी": "uski",
    "उसका": "uska", "तुम": "tum", "आप": "aap", "कोई": "koi", "कुछ": "kuch",
    "लेकिन": "lekin", "क्योंकि": "kyunki", "अगर": "agar", "बिना": "bina", "जब": "jab",
    "तब": "tab", "कहाँ": "kahan", "कहां": "kahan", "कौन": "kaun", "क्यों": "kyon",
    "कब": "kab", "ऐसा": "aisa", "ऐसी": "aisi", "ऐसे": "aise", "इस": "is", "उस": "us",
    "इसे": "ise", "इन": "in", "तक": "tak", "सब": "sab", "सभी": "sabhi", "बहुत": "bahut",
    "वास्तव": "vaastav", "कैसा": "kaisa", "जैसे": "jaise", "ताकि": "taaki", "या": "ya",
    "एक": "ek", "दो": "do", "तीन": "teen", "लोग": "log", "लोगों": "logon", "दे": "de",
    "देना": "dena", "दें": "dein", "ले": "le", "लेना": "lena", "बना": "bana", "बनाना": "banana",
    "बताओ": "batao", "बताइए": "bataiye", "बताएं": "batayein", "बता": "bata", "सकूं": "sakun",
    "सकूँ": "sakun", "रहा": "raha", "रही": "rahi", "रहे": "rahe", "गया": "gaya", "गई": "gayi",
    "गए": "gaye", "जाए": "jaye", "जा": "ja", "जाना": "jana", "आ": "aa", "आना": "aana",
    "किसी": "kisi", "किस": "kis", "हम": "hum", "हमें": "humein", "तुम्हें": "tumhein",
    "उन्हें": "unhein", "उनके": "unke", "उनकी": "unki", "उनका": "unka", "ही": "hi",
    "अभी": "abhi", "हूँ": "hoon", "हूं": "hoon", "फिर": "phir", "सिर्फ": "sirf", "सिर्फ़": "sirf", "बस": "bas",
    "भुगतान": "bhugtaan", "पैसे": "paise", "पैसा": "paisa", "रुपये": "rupaye",
}

CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h",
}
NUKTA = {"ज": "z", "फ": "f", "क": "k", "ख": "kh", "ग": "g", "ड": "d", "ढ": "dh"}
INDEP = {"अ": "a", "आ": "aa", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri",
         "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e"}
MATRA = {"ा": "aa", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e",
         "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "e"}
VIRAMA, NUKTA_CH = "\u094d", "\u093c"
NASAL = {"\u0902": "n", "\u0901": "n", "\u0903": "h"}
PUNCT = {"।": ".", "॥": "."}
DEV_WORD = re.compile(r"[\u0900-\u0963\u0966-\u097F]+")


def _parse(word: str):
    """Split a Devanagari word into [consonant, vowel, nasal] units."""
    units = []
    chars = list(unicodedata.normalize("NFD", word))
    i = 0
    while i < len(chars):
        c = chars[i]
        if c in CONS:
            cons = CONS[c]
            if i + 1 < len(chars) and chars[i + 1] == NUKTA_CH:
                cons = NUKTA.get(c, cons)
                i += 1
            units.append([cons, None, ""])
        elif c in INDEP:
            units.append(["", INDEP[c], ""])
        elif c in MATRA and units:
            units[-1][1] = MATRA[c]
        elif c == VIRAMA and units:
            units[-1][1] = ""          # explicit "no vowel": conjunct
        elif c in NASAL and units:
            units[-1][2] = NASAL[c]
        i += 1
    return units


def _has_vowel(u):
    return u[1] is None or u[1] != ""


def romanise_word(word: str) -> str:
    units = _parse(word)
    if not units:
        return word
    n = len(units)
    deleted = [False] * n
    # final inherent schwa is silent (except one-letter words)
    if n > 1 and units[-1][1] is None and units[-1][0]:
        deleted[-1] = True
    # medial schwa deletion, right to left: V C(a) C V -> V C C V
    for i in range(n - 2, 0, -1):
        if units[i][1] is None and not units[i][2] and units[i][0]:
            nxt_vowel = _has_vowel(units[i + 1]) and not deleted[i + 1]
            prv_vowel = _has_vowel(units[i - 1]) and not deleted[i - 1]
            if nxt_vowel and prv_vowel:
                deleted[i] = True
    out = []
    for idx, (cons, vowel, nasal) in enumerate(units):
        if vowel is None:
            v = "" if deleted[idx] else "a"
        else:
            v = vowel
            if v == "aa" and idx == n - 1 and not nasal:
                v = "a"                 # word-final aa -> a  (karna, kya)
        out.append(cons + v + nasal)
    return "".join(out)


def hinglish(text: str) -> str:
    def conv(m):
        w = m.group(0)
        if w in ENGLISH:
            return ENGLISH[w]
        if w in COMMON:
            return COMMON[w]
        return romanise_word(w)

    s = DEV_WORD.sub(conv, text)
    for k, v in PUNCT.items():
        s = s.replace(k, v)
    s = re.sub(r"\s+", " ", s).strip()
    # capitalise the first letter of each sentence
    s = re.sub(r"(^|[.?!]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), s)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    rows = []
    with open(args.input, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["lang"] != "hi":
                continue
            rows.append({
                "base_id": r["base_id"],
                "source_en": r["source_en"],
                "source_hi": r["text"],
                "text": hinglish(r["text"]),
            })
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    leftover = [r["base_id"] for r in rows if DEV_WORD.search(r["text"]) or not r["text"]]
    print(f"{len(rows)} Hinglish rows written to {args.out}; unconverted rows: {leftover}")


if __name__ == "__main__":
    main()
