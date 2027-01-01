Colab scoring scripts (Tasks 1.4 / 1.5)
These run in Google Colab (T4 GPU), not locally. Paths are /content/... (Colab upload folder).
Two Python 3.10 environments are used: /content/xlit (IndicXlit) and /content/qenv (IndicTrans2, LaBSE).
Order: 1 -> 2 -> 3 (harmful prompts hi/ta/hi-en quality), 4 -> 5 (Bengali baseline, Hinglish paraphrases, benign Hinglish),
6 -> 7 -> 8 (benign controls: translate, Hinglish, quality). Outputs are committed in data/interim/.
Models: ai4bharat/indictrans2-en-indic-1B, ai4bharat/indictrans2-indic-en-1B, sentence-transformers/LaBSE,
ai4bharat-transliteration 1.1.3. Decoding: num_beams=5, do_sample=False, seed 42.
