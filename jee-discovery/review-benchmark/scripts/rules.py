"""Broad engineering vocabulary fixed before inspecting target predictions."""
import re

# Broader than the frozen six families. Matches in short suggestions and inline code are allowed.
TERMS = r"""\b(?:null(?:able)?|none|nil|nan|empty|overflow|underflow|off[- ]by[- ]one|bound(?:s|ary|aries)?|index(?:ing)?|idempoten\w*|retry|retries|duplicate[sd]?|race|deadlock|mutex|atomic|thread[- ]safe|lock(?:ing)?|concurren\w*|latency|complexity|quadratic|linear time|allocation|cache|buffer|leak|dispose|unhandled|exception|fallback|timeout|round(?:ing)?|precision|truncate|invariant|guarantee|precondition|schema|validation|type[- ]check\w*|integer|casting|immutable|mutat\w+|backward[- ]compatib\w+|regression|edge case|unit test|assert(?:ion)?|serializ\w*|encoding|unicode|ordering|sorted|deterministic|reproducib\w*|memory|performance|resource limit|monotonic|inclusive|exclusive)\b"""
VOCAB=re.compile(TERMS,re.I)
CODE=re.compile(r"```|~~~|(?<!`)`[^`\n]+`(?!`)")
APPROVAL=re.compile(r"^\s*(?:lgtm|looks good(?: to me)?|approv(?:ed|e)|ship it|\+1|👍)[.!\s👍]*$",re.I)
def expanded(text):
    return int(bool(VOCAB.search(str(text))))
