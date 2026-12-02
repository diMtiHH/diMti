"""Portable form features: the full question, never a selected safe fragment."""
from collections import Counter
import math


def normalize_form(text):
    return ' '.join(text.lower().replace('ё', 'е').split())


def form_features(text, spec):
    text = normalize_form(text)
    counts = Counter(text[i:i+n] for n in range(spec['ngram_min'], spec['ngram_max'] + 1)
                     for i in range(len(text) - n + 1))
    values = [counts[gram] * weight for gram, weight in zip(spec['vocabulary'], spec['idf'], strict=True)]
    norm = math.sqrt(sum(value * value for value in values))
    return [value / norm for value in values] if norm else values
