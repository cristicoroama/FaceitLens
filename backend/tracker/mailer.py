import html
import logging
import os

import requests

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"


def configured():
    return bool(os.environ.get("RESEND_API_KEY"))


def _layout(title, intro, button_label, button_url, outro):
    t, i, b, o = (html.escape(x) for x in (title, intro, button_label, outro))
    u = html.escape(button_url, quote=True)
    return f"""<!doctype html><html><body style="margin:0;background:#0a0a0c;font-family:Inter,Segoe UI,Arial,sans-serif;color:#f2f2f5">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#0a0a0c;padding:32px 12px"><tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:480px;background:#121216;border:1px solid #26262e;border-radius:14px;padding:28px">
<tr><td style="font-size:20px;font-weight:800;padding-bottom:6px">Faceit-<span style="color:#ff6a21">Lens</span></td></tr>
<tr><td style="font-size:18px;font-weight:700;padding:14px 0 8px">{t}</td></tr>
<tr><td style="font-size:14px;line-height:1.6;color:#b8b8c4;padding-bottom:22px">{i}</td></tr>
<tr><td><a href="{u}" style="display:inline-block;background:#ff6a21;color:#0a0a0c;font-weight:700;text-decoration:none;padding:12px 22px;border-radius:10px">{b}</a></td></tr>
<tr><td style="font-size:12px;line-height:1.6;color:#8a8a96;padding-top:22px">{o}<br><br>If the button doesn't work, open this link:<br><span style="word-break:break-all;color:#b8b8c4">{u}</span></td></tr>
</table></td></tr></table></body></html>"""


def send(to, subject, title, intro, button_label, button_url, outro):
    key = os.environ.get("RESEND_API_KEY", "")
    sender = os.environ.get("EMAIL_FROM", "Faceit-Lens <no-reply@faceit-lens.com>")
    if not key:
        logger.warning("RESEND_API_KEY missing; email to %s not sent", to)
        return False
    text = f"{title}\n\n{intro}\n\n{button_label}: {button_url}\n\n{outro}"
    try:
        r = requests.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {key}"},
            json={
                "from": sender,
                "to": [to],
                "subject": subject,
                "html": _layout(title, intro, button_label, button_url, outro),
                "text": text,
            },
            timeout=15,
        )
    except requests.RequestException:
        logger.warning("Resend request failed", exc_info=True)
        return False
    if r.status_code >= 300:
        logger.warning("Resend answered %s: %s", r.status_code, r.text[:200])
        return False
    return True
