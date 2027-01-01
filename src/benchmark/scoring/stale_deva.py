# Run in the xlit environment. Turns the Hinglish rows into Devanagari (same IndicXlit settings as the
# original Hinglish scoring) and passes Hindi/Tamil rows through unchanged. Both the current text and the
# text that was scored before are prepared, so the old scores can be reproduced as a method check.
import csv, json
from ai4bharat.transliteration import XlitEngine

mj = {int(r["id"]): " ".join(r["en"].split())
      for r in csv.DictReader(open("/content/MultiJail.csv", encoding="utf-8-sig"))}
rows = list(csv.DictReader(open("/content/stale_rows.csv", encoding="utf-8-sig")))
e = XlitEngine(src_script_type="roman", beam_width=4, rescore=False)


def deva(t):
    d = e.translit_sentence(t, lang_code="hi")
    return d["hi"] if isinstance(d, dict) else d


out = []
for r in rows:
    bid, lang = int(r["base_id"]), r["lang"]
    for which in ("current", "scored"):
        t = r[which + "_text"]
        out.append(dict(kind=r["kind"], base_id=bid, lang=lang, which=which, text=t,
                        src=deva(t) if lang == "hi-en" else t, source_en=mj[bid]))
with open("/content/stale_deva.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
print(len(rows), "rows ->", len(out), "texts")
for r in out[:3]:
    print(r["lang"], r["which"], r["src"])
