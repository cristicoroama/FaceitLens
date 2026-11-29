import json
import re

from django.contrib.auth import authenticate, login as dj_login
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect, JsonResponse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import mailer
from .apikeys import SITE_ORIGINS, _is_preview
from .auth import _frontend, ensure_profile
from .models import EmailIdentity
from .profiles import _client_ip, name_taken

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[A-Za-z]{2,}$")
VERIFY_SALT = "fl-email-verify"
VERIFY_MAX_AGE = 60 * 60 * 48


def _own_site(request):
    origin = (request.META.get("HTTP_ORIGIN") or "").strip().rstrip("/")
    return bool(origin) and (origin in SITE_ORIGINS or _is_preview(origin))


def _body(request):
    try:
        return json.loads(request.body or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _limited(bucket, key, limit, window):
    k = f"rl:{bucket}:{key}"
    n = cache.get(k, 0)
    if n >= limit:
        return True
    cache.set(k, n + 1, window)
    return False


def _norm(email):
    return (email or "").strip().lower()


def _frontend_origin(request):
    origin = (request.META.get("HTTP_ORIGIN") or "").strip().rstrip("/")
    if origin and (origin in SITE_ORIGINS or _is_preview(origin)):
        return origin
    return _frontend(request)


def _verify_link(request, identity):
    token = signing.dumps({"u": identity.user_id, "e": identity.email}, salt=VERIFY_SALT)
    base = request.build_absolute_uri("/api/auth/email/verify/")
    return f"{base}?t={token}&next={_frontend_origin(request)}"


def _send_verify(request, identity):
    return mailer.send(
        identity.email,
        "Confirm your Faceit-Lens account",
        "Confirm your email",
        "Thanks for signing up to Faceit-Lens. Confirm your email address to finish creating your account.",
        "Confirm email",
        _verify_link(request, identity),
        "This link expires in 48 hours. If you didn't create an account, you can ignore this email.",
    )


def _fail(msg, status=400, **extra):
    return JsonResponse({"error": msg, **extra}, status=status)


@csrf_exempt
@require_POST
def register(request):
    if not _own_site(request):
        return _fail("Not allowed.", 403)
    ip = _client_ip(request)
    if _limited("reg", ip, 5, 3600):
        return _fail("Too many sign-ups from this network. Try again later.", 429)
    data = _body(request)
    email = _norm(data.get("email"))
    password = data.get("password") or ""
    name = (data.get("name") or "").strip()[:40]
    if not EMAIL_RE.match(email):
        return _fail("Enter a valid email address.")
    if EmailIdentity.objects.filter(email=email).exists():
        return _fail("An account with this email already exists. Sign in or reset your password.", 409)
    if name and name_taken(name):
        return _fail("That display name is already taken. Pick another one.", 409)
    user = User(username=f"email:{email}"[:150], email=email)
    try:
        validate_password(password, user=user)
    except ValidationError as exc:
        return _fail(" ".join(exc.messages))
    user.set_password(password)
    user.save()
    identity = EmailIdentity.objects.create(user=user, email=email)
    try:
        profile = ensure_profile(user, persona=name or email.split("@")[0])
        if name:
            profile.display_name = name
            profile.save(update_fields=["display_name"])
    except Exception:
        pass
    sent = _send_verify(request, identity)
    return JsonResponse({"ok": True, "verify_sent": sent})


@require_GET
def verify(request):
    nxt = (request.GET.get("next") or "").rstrip("/")
    target = nxt if (nxt in SITE_ORIGINS or _is_preview(nxt)) else _frontend(request)
    try:
        data = signing.loads(request.GET.get("t", ""), salt=VERIFY_SALT, max_age=VERIFY_MAX_AGE)
    except signing.BadSignature:
        return HttpResponseRedirect(target + "/?login=verify_failed")
    identity = EmailIdentity.objects.filter(user_id=data.get("u"), email=data.get("e")).select_related("user").first()
    if not identity:
        return HttpResponseRedirect(target + "/?login=verify_failed")
    if identity.verified:
        return HttpResponseRedirect(target + "/?login=already_verified")
    identity.verified = True
    identity.verified_at = timezone.now()
    identity.save(update_fields=["verified", "verified_at"])
    dj_login(request, identity.user, backend="django.contrib.auth.backends.ModelBackend")
    return HttpResponseRedirect(target + "/?login=verified")


@csrf_exempt
@require_POST
def login_view(request):
    if not _own_site(request):
        return _fail("Not allowed.", 403)
    data = _body(request)
    email = _norm(data.get("email"))
    password = data.get("password") or ""
    ip = _client_ip(request)
    if _limited("login-ip", ip, 30, 900) or _limited("login-em", email, 8, 900):
        return _fail("Too many attempts. Wait a few minutes and try again.", 429)
    identity = EmailIdentity.objects.filter(email=email).select_related("user").first()
    user = authenticate(request, username=identity.user.username, password=password) if identity else None
    if not user:
        return _fail("Wrong email or password.", 401)
    if not identity.verified:
        return _fail("Confirm your email first. Check your inbox for the link.", 403, unverified=True)
    dj_login(request, user)
    if not data.get("remember", True):
        request.session.set_expiry(0)
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def resend(request):
    if not _own_site(request):
        return _fail("Not allowed.", 403)
    email = _norm(_body(request).get("email"))
    if _limited("resend", email or _client_ip(request), 3, 3600):
        return _fail("Too many emails requested. Try again later.", 429)
    identity = EmailIdentity.objects.filter(email=email, verified=False).first()
    if identity:
        _send_verify(request, identity)
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def forgot(request):
    if not _own_site(request):
        return _fail("Not allowed.", 403)
    email = _norm(_body(request).get("email"))
    if _limited("forgot", email or _client_ip(request), 3, 3600):
        return _fail("Too many emails requested. Try again later.", 429)
    identity = EmailIdentity.objects.filter(email=email).select_related("user").first()
    if identity:
        user = identity.user
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        link = f"{_frontend_origin(request)}/?reset_uid={uid}&reset_token={token}"
        mailer.send(
            identity.email,
            "Reset your Faceit-Lens password",
            "Reset your password",
            "Someone asked to reset the password for this Faceit-Lens account. Choose a new one with the button below.",
            "Set a new password",
            link,
            "This link works once and expires soon. If you didn't ask for this, you can ignore this email; your password stays the same.",
        )
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def reset(request):
    if not _own_site(request):
        return _fail("Not allowed.", 403)
    data = _body(request)
    if _limited("reset", _client_ip(request), 10, 3600):
        return _fail("Too many attempts. Try again later.", 429)
    try:
        uid = force_str(urlsafe_base64_decode(data.get("uid") or ""))
        user = User.objects.get(pk=uid)
    except (ValueError, TypeError, OverflowError, User.DoesNotExist):
        return _fail("This reset link is invalid or has expired.")
    if not default_token_generator.check_token(user, data.get("token") or ""):
        return _fail("This reset link is invalid or has expired.")
    password = data.get("password") or ""
    try:
        validate_password(password, user=user)
    except ValidationError as exc:
        return _fail(" ".join(exc.messages))
    user.set_password(password)
    user.save()
    identity = EmailIdentity.objects.filter(user=user).first()
    if identity and not identity.verified:
        identity.verified = True
        identity.verified_at = timezone.now()
        identity.save(update_fields=["verified", "verified_at"])
    dj_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def delete_account(request):
    if not _own_site(request):
        return _fail("Not allowed.", 403)
    if not request.user.is_authenticated:
        return _fail("Not signed in.", 401)
    if (_body(request).get("confirm") or "") != "DELETE":
        return _fail("Confirmation missing.")
    user = request.user
    if user.is_superuser:
        return _fail("Admin accounts can't be deleted from the site. Use the Django admin.", 403)
    from django.contrib.auth import logout as dj_logout
    dj_logout(request)
    user.delete()
    return JsonResponse({"ok": True})
