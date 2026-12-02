# Medusa Movie Factory (प्रारंभिक कार्यशील सोर्स)

यह ऐप आपके द्वारा तैयार की गई सीन वीडियो क्लिप को 01 से 30 के क्रम में अपलोड करने और FFmpeg से एक MP4 Rough Cut बनाने के लिए है।

## ईमानदार सीमा
यह ऐप अपने आप AI वीडियो नहीं बनाता। 90 मिनट की AI फुटेज जनरेट करने के लिए अलग वीडियो जनरेशन मॉडल/API चाहिए। इस repository में अभी कोई मुफ्त, असीमित 90-मिनट जनरेशन सेवा शामिल नहीं है। ऐप तभी पूरी फिल्म जोड़ पाएगा जब सभी 30 सीन की फुटेज अपलोड हों।

## चलाने का तरीका
Python 3.10+ और FFmpeg आवश्यक हैं।

```bash
cd movie_factory
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ffmpeg -version
uvicorn app:app --host 0.0.0.0 --port 8000
```

ब्राउज़र में `http://127.0.0.1:8000` खोलें। हर सीन में क्लिप अपलोड करें। सभी 30 सीन उपलब्ध होने पर **Rough Cut बनाएं** दबाएँ। MP4 `data/output/medusa-rough-cut.mp4` में बनेगी और डाउनलोड लिंक दिखेगा।

## फोल्डर संरचना
- `manifest.json`: 30 सीन की सूची
- `data/clips/scene-01` ... `scene-30`: अपलोड की गई क्लिप
- `data/output/`: concat सूची और तैयार MP4

## फोन पर
यह सोर्स GitHub से डाउनलोड किया जा सकता है, लेकिन Android पर इसे चलाने के लिए Python, निर्भरताएँ और FFmpeg वाला वातावरण चाहिए। GitHub repository स्वयं ऐप सर्वर या वीडियो रेंडरर नहीं है। बड़ी MP4 के लिए GitHub repository के बजाय फोन/Drive जैसे स्टोरेज में आउटपुट रखना बेहतर है।

## सुरक्षा/सीमाएँ
- प्रत्येक अपलोड क्लिप की सीमा 2 GB है।
- MP4, MOV, MKV, WebM और M4V स्वीकार हैं।
- सभी स्रोत क्लिप के ऑडियो/वीडियो को H.264/AAC MP4 में पुनः encode किया जाता है।
- अभी कोई final colour grade, transitions, subtitles, dialogue generation या AI footage generation शामिल नहीं है। यह पहला assembly tool है।
