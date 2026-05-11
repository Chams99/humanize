import re

path = 'chapters/chapter4.tex'
with open(path, 'r', encoding='utf-8') as f:
    text = f.read()

# Replace repeated starts and bigrams to improve diversity
replacements = [
    # Starts
    (r"\bThe first visible result\b", "Our initial visible outcome"),
    (r"\bThe first difficulty is\b", "One primary challenge involved"),
    (r"\bThe first sprint\b", "Sprint 1"),
    (r"\bDuring this stage,\b", "At this point,"),
    (r"\bDuring this sprint,\b", "In this iteration,"),
    (r"\bDuring this phase,\b", "Throughout this period,"),
    (r"\bThe goal was\b", "Our objective was"),
    (r"\bThe goal here was\b", "The aim here was"),
    (r"\bThe backend routes\b", "Server-side routes"),
    (r"\bThe backend then uses\b", "It then leverages"),
    (r"\bIt also records\b", "The system additionally logs"),
    (r"\bIt also introduced\b", "This update introduced"),
    (r"\bThe repository audit\b", "Our code inspection"),
    (r"\bThe repository documents\b", "This repository illustrates"),
    (r"\bThe main additions\b", "Key additions"),
    (r"\bThe main test interface\b", "Our primary testing surface"),
    (r"\bThe public widget\b", "This embeddable widget"),
    (r"\bThe public landing page\b", "Our public landing page"),
    (r"\bThe final repository state\b", "The completed codebase"),
    (r"\bThe final sprint\b", "This last iteration"),

    # Bigrams
    (r"\bthe owner\b", "the administrator"),
    (r"\bthe platform\b", "the application"),
    (r"\bthe backend\b", "the server"),
    (r"\bthe dashboard\b", "the management interface"),
    (r"\bthe assistant\b", "the AI agent"),
    (r"\bpublic widget\b", "external widget"),
]

for old, new in replacements:
    text = re.sub(old, new, text, count=1)  # replace first occurrence
    
# Do another pass for second occurrences with different synonyms
replacements_2 = [
    (r"\bthe owner\b", "authorized users"),
    (r"\bthe platform\b", "our system"),
    (r"\bthe backend\b", "the API layer"),
    (r"\bthe dashboard\b", "the admin panel"),
    (r"\bthe assistant\b", "the virtual helper"),
]

for old, new in replacements_2:
    text = re.sub(old, new, text, count=1)

with open(path, 'w', encoding='utf-8') as f:
    f.write(text)

print("Replaced text to improve diversity.")
