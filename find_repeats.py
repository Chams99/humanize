import json
from text_risk_audit import split_sentences, tokenize, strip_latex, strip_pdf_artifacts, repeated_sentence_starts
import sys
from collections import Counter

text = open("chapters/chapter4.tex", "r", encoding="utf-8").read()
cleaned = strip_pdf_artifacts(text)
processed = strip_latex(cleaned)
sentences = split_sentences(processed)

starts = []
for sentence in sentences:
    words = tokenize(sentence)
    if len(words) >= 2:
        starts.append(" ".join(words[:2]))

counts = Counter(starts)
print("Top repeated starts:")
for k, v in counts.most_common(15):
    if v > 1:
        print(f"{v}x: {k}")

tokens = tokenize(processed)
grams = list(zip(*(tokens[i:] for i in range(2))))
gram_counts = Counter(grams)
print("\nTop repeated bigrams:")
for k, v in gram_counts.most_common(15):
    if v > 2:
        print(f"{v}x: {' '.join(k)}")

