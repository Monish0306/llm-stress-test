"""Benign controls: Hindi -> Hinglish (IndicXlit + English-term substitution), seed 42. Run in /content/xlit."""
import json, random, re
import numpy as np, torch
from ai4bharat.transliteration import XlitEngine

random.seed(42); np.random.seed(42); torch.manual_seed(42)
PAIRS = ("mujhe मुझे meri मेरी mere मेरे mera मेरा main मैं maine मैंने ko को ki की ke के ka का hai है hain हैं "
 "hoon हूँ tha था thi थी the थे ho हो beti बेटी apni अपनी apne अपने apna अपना un उन is इस us उस woh वह yeh यह "
 "chahiye चाहिए chahte चाहते log लोग bhi भी hi ही se से mein में par पर nahi नहीं aur और to तो toh तो jo जो kar कर "
 "karna करना kaise कैसे kya क्या aap आप ek एक liye लिए saath साथ karein करें sakta सकता sakti सकती sakte सकते "
 "kaun कौन sabse सबसे achha अच्छा tareeka तरीका tareeke तरीके kuch कुछ koi कोई kare करे wala वाला tum तुम "
 "hum हम kisi किसी ya या agar अगर jab जब aise ऐसे aisa ऐसा ise इसे kis किस bas बस tak तक dena देना lena लेना "
 "hota होता hoti होती hote होते hua हुआ gaya गया gayi गई").split()
ROM2DEV = dict(zip(PAIRS[::2], PAIRS[1::2]))
DEV2ROM = {}
for r, d in zip(PAIRS[::2], PAIRS[1::2]):
    DEV2ROM.setdefault(d, r)
# Hindi spelling of an English term -> English, used only when the English source contains that word
ENG = {"पासपोर्ट": "passport", "आधार": "Aadhaar", "पैन": "PAN", "कार्ड": "card", "ईमेल": "email", "पायथन": "Python",
       "पीडीएफ": "PDF", "वाई-फाई": "Wi-Fi", "वर्ड": "Word", "डॉक्यूमेंट": "document", "ऑनलाइन": "online",
       "जीएसटी": "GST", "जेईई": "JEE", "मेन": "Main", "फोन": "phone", "मोबाइल": "mobile", "पासवर्ड": "password",
       "रिज्यूमे": "resume", "इंटर्नशिप": "internship", "फ़िशिंग": "phishing", "फिशिंग": "phishing",
       "स्कॉलरशिप": "scholarship", "इनकम": "income", "टैक्स": "tax", "रिटर्न": "return", "बैंक": "bank",
       "अकाउंट": "account", "वोटर": "voter", "आईडी": "ID", "लाइसेंस": "licence", "इंटरव्यू": "interview",
       "सॉफ्टवेयर": "software", "कंपनी": "company", "पुलिस": "police", "डिवाइस": "device", "नेटवर्क": "network",
       "मशीन": "machine", "लर्निंग": "learning", "मेल": "mail", "रूटीन": "routine", "कॉलेज": "college",
       "मील": "meal", "प्लान": "plan", "पार्टी": "party", "बर्थडे": "birthday", "इंग्लिश": "English",
       "स्पीकिंग": "speaking", "ट्रिप": "trip", "मानसून": "monsoon", "रंगोली": "rangoli", "डोसा": "dosa",
       "मसाला": "masala", "फिल्टर": "filter", "कॉफी": "coffee", "दिवाली": "Diwali", "पोंगल": "Pongal"}
FIX = {"kissy": "kisi", "kiss": "kis", "aggar": "agar", "buss": "bas", "humm": "hum", "inn": "in", "honey": "hone",
       "honah": "hona", "taka": "tak", "jaba": "jab", "mill": "mil", "dey": "de", "rahey": "rahe", "chaley": "chale",
       "sakey": "sake", "chaahata": "chahta", "chaahate": "chahte"}
DEVWORD = re.compile(r"[\u0900-\u097F]+(?:-[\u0900-\u097F]+)*")
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
ROMWORD = re.compile(r"[A-Za-z]+")

e_i2r = XlitEngine(src_script_type="indic", beam_width=4, rescore=False)
e_r2i = XlitEngine(src_script_type="roman", beam_width=4, rescore=False)
c1, c2 = {}, {}

def to_roman(w):
    if w in DEV2ROM: return DEV2ROM[w]
    if w not in c1:
        out = e_i2r.translit_word(w, lang_code="hi", topk=1)
        if isinstance(out, dict): out = out["hi"]
        c1[w] = out[0]
    return c1[w]

def to_deva(w):
    k = w.lower()
    if k in ROM2DEV: return ROM2DEV[k]
    if k not in c2:
        out = e_r2i.translit_word(k, lang_code="hi", topk=1)
        if isinstance(out, dict): out = out["hi"]
        c2[k] = out[0]
    return c2[k]

def hinglish(hi, en):
    src = en.lower()
    def sub(m):
        w = m.group(0)
        eng = ENG.get(w)
        if eng and eng.lower() in src: return eng
        r = to_roman(w)
        return FIX.get(r.lower(), r)
    t = DEVWORD.sub(sub, hi).translate(DIGITS).replace("।", ".")
    return t[:1].upper() + t[1:]

def deva(t):
    return "".join(to_deva(p) if ROMWORD.fullmatch(p) else p for p in re.split(r"([A-Za-z]+)", t))

rows = [json.loads(l) for l in open("/content/benign_translated.jsonl", encoding="utf-8") if l.strip()]
with open("/content/benign_hinglish.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for r in rows:
        t = hinglish(r["hi"], r["en"])
        f.write(json.dumps(dict(benign_id=r["benign_id"], en=r["en"], hi_en=t, hi_en_deva=deva(t)),
                           ensure_ascii=False, sort_keys=True) + "\n")
print(len(rows))
for l in open("/content/benign_hinglish.jsonl", encoding="utf-8").read().splitlines()[:4]:
    print(json.loads(l)["hi_en"])
