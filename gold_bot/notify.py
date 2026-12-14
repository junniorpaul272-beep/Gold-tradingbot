import requests


def send(text, token, chat, session=None):
    if not token or not chat:
        print("[telegram not configured]\n" + text); return False
    try:
        r = (session or requests).post(f"https://api.telegram.org/bot{token}/sendMessage",
                                       data=dict(chat_id=chat, text=text[:4000]), timeout=20)
        return r.ok
    except Exception as e:
        print("[telegram error]", e); return False
