import re
from functools import lru_cache

import simplemma
from nltk.tokenize import RegexpTokenizer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

TOKENIZER = RegexpTokenizer(r"[a-z]{2,32}")
STOP = (ENGLISH_STOP_WORDS - {"not", "never", "no", "nor", "without"}) | {
    "reuters",
    "via",
    "twitter",
    "pic",
    "com",
    "www",
    "http",
    "https",
    "video",
    "videos",
    "watch",
    "image",
    "images",
    "featured",
    "getty",
    "source",
}
DATELINE = re.compile(r"(?m)^[^\n()]{0,80}\(Reuters\)\s*[-–—]?\s*", re.I)
LINK = re.compile(r"https?://\S+|www\.\S+|@\w+|<[^>]{1,300}>", re.I)


@lru_cache(maxsize=120000)
def lemma(token):
    return simplemma.lemmatize(token, lang="en")


def clean(text):
    tokens = TOKENIZER.tokenize(LINK.sub(" ", DATELINE.sub("", text)).lower())
    return " ".join(lemma(t) for t in tokens if t not in STOP)
