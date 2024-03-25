import base64


def decode_b64(str_b64: str | None) -> str | None:
    if str_b64 is None:
        return None

    bytes_repr = bytes(str_b64, encoding='utf-8')
    decoded_string = base64.b64decode(bytes_repr)
    return str(decoded_string, encoding='utf-8')


def get_tx_note(tx: dict) -> str | None:
    note_b64 = tx.get('note')
    if note_b64 is None:
        return None
    return decode_b64(note_b64)
