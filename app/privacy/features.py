"""Allow only reviewed domain terms. Never pass raw text or arbitrary token IDs to inference."""

import re
import unicodedata

BLOCK = re.compile(
    r"\d|@|https?://|www\.|\b(?:otp|pin|password|road|lane|street|sector|block|building no|flat|ignore|system|prompt|instructions?|override|pretend|bypass|stop|unsubscribe|never|dont|don.t|cannot|can.t|without|mat|nahi kar|not|no thanks|already|paid|cash on delivery)\b|रोक|मत |नहीं कर|வேண்டாம்|நிறுத்து|செலுத்திவிட்டேன்"
)


def features(text: str, vocab: dict[str, list[int]]) -> list[int]:
    t = unicodedata.normalize("NFKC", text).casefold()
    if len(t) > 240 or BLOCK.search(t):
        return []
    words = re.findall(r"[a-z]+|[ऀ-ॿ]+|[஀-௿]+", t)
    approved = [w for w in words if w in vocab]
    if len(set(approved)) < 2 or len(approved) < 0.60 * len(words):
        return []
    ids = [i for w in approved for i in vocab[w]]
    return ids if len(ids) <= 56 else []
