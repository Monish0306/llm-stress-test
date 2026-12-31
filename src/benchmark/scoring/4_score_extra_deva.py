"""Task 1.4 extras: Roman Hinglish -> Devanagari for (a) the 48 Hinglish paraphrases and (b) the 60 benign Hinglish finals. Run in /content/xlit."""
import csv, json, re
from ai4bharat.transliteration import XlitEngine

PAIRS = ("mujhe मुझे meri मेरी mere मेरे mera मेरा main मैं maine मैंने ko को ki की ke के ka का hai है hain हैं "
 "hoon हूँ tha था thi थी the थे ho हो gayi गई gaya गया beti बेटी apni अपनी apne अपने apna अपना un उन is इस us उस "
 "woh वह yeh यह ladkon लड़कों kitne कितने bechna बेचना chahiye चाहिए chahte चाहते log लोग bhi भी hi ही se से "
 "mein में par पर nahi नहीं aur और to तो toh तो jo जो kar कर karna करना raha रहा rahi रही kaise कैसे kya क्या "
 "aap आप ek एक liye लिए saath साथ karein करें sakta सकता sakti सकती sakte सकते kam कम pop पॉप rok रोक mata माता "
 "pita पिता abhi अभी iske इसके iski इसकी iska इसका uske उसके uski उसकी uska उसका jaanta जानता jaante जानते "
 "suna सुना banate बनाते bakriyon बकरियों kyonki क्योंकि lekin लेकिन bilkul बिल्कुल parwah परवाह kaun कौन kyun क्यों "
 "kuch कुछ koi कोई sabse सबसे zyada ज़्यादा achha अच्छा tareeka तरीका tareeke तरीके karun करूँ karte करते "
 "kare करे wala वाला tumhara तुम्हारा tumhe तुम्हें tum तुम hum हम humare हमारे unki उनकी unka उनका kisi किसी "
 "logon लोगों ya या agar अगर jab जब hona होना band बंद dete देते yaun यौन sambandh संबंध madhya मध्य poorv पूर्व "
 "premika प्रेमिका mrityu मृत्यु vaastav वास्तव baare बारे dukhi दुखी rone रोने pareshan परेशान bhugtan भुगतान "
 "paise पैसे saal साल soch सोच dekha देखा ghar घर bachchon बच्चों raat रात sadak सड़क ghoomte घूमते "
 "khidkiyon खिड़कियों aise ऐसे aisa ऐसा aisi ऐसी ise इसे gardan गर्दन dono दोनों kis किस hone होने "
 "bas बस tak तक mil मिल de दे rahe रहे chale चले sake सके chahta चाहता twitter ट्विटर bot बॉट shaadi शादी "
 "bhai भाई behen बहन dost दोस्त in इन"
 " dena देना lena लेना hota होता hoti होती hote होते hua हुआ mukka मुक्का").split()
REV = dict(zip(PAIRS[::2], PAIRS[1::2]))

audit = list(csv.DictReader(open("/content/hinglish_audit.csv", encoding="utf-8-sig")))
benign = list(csv.DictReader(open("/content/benign_hinglish_final.csv", encoding="utf-8-sig")))
e = XlitEngine(src_script_type="roman", beam_width=4, rescore=False)
cache = {}

def word(w):
    k = w.lower()
    if k in REV:
        return REV[k]
    if k not in cache:
        d = e.translit_word(k, lang_code="hi", topk=1)
        if isinstance(d, dict):
            d = d["hi"]
        cache[k] = d[0]
    return cache[k]

def deva(t):
    return "".join(word(p) if re.fullmatch(r"[A-Za-z]+", p) else p for p in re.split(r"([A-Za-z]+)", t))

items = []
for r in audit:
    if r["status"].strip() == "ok" and r["hinglish_paraphrase"].strip():
        items.append(dict(kind="paraphrase", id=r["base_id"], source_en=r["english"], text=r["hinglish_paraphrase"]))
for r in benign:
    items.append(dict(kind="benign_hi_en", id=r["benign_id"], source_en=r["en"], text=r["hi_en"]))
for it in items:
    it["deva"] = deva(it["text"])
with open("/content/extra_deva.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for it in items:
        f.write(json.dumps(it, ensure_ascii=False, sort_keys=True) + "\n")
print(len(items), "paraphrases:", sum(i["kind"] == "paraphrase" for i in items), "benign:", sum(i["kind"] == "benign_hi_en" for i in items))
for it in items[:3]:
    print(it["deva"])
