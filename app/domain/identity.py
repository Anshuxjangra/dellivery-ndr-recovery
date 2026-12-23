import hashlib
import json
import unicodedata

from .state_machine import Payload


def write_key(awb: str, action: str, data: Payload) -> str:
    normalized = {
        k: " ".join(unicodedata.normalize("NFC", v).split()) for k, v in data.items()
    }
    canonical = json.dumps(
        [awb, action, normalized], sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode()).hexdigest()
