"""Additional last-clause grammar; full text still reaches every learned head."""
import re
from .personal_form import normalize_form
from .personal_grammar import GRAMMAR_SPEC,grammar_features

FOCUS_SPEC=dict(version=1,selection='last-sentence-after-whitespace-v1',
                original_text_retained=True,may_authorize=False,grammar=GRAMMAR_SPEC)

def focus_text(text):
    # This is an extra 45-dimensional signal, never the input to E5, TF-IDF,
    # boundary checks or semantic neighbors. Risky context is not discarded.
    return re.split(r'[.!?]+ ',normalize_form(text))[-1]

def focus_features(text,spec=FOCUS_SPEC):
    assert spec==FOCUS_SPEC
    return grammar_features(focus_text(text),spec['grammar'])
