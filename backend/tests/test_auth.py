"""Login della fase 4: password, sessioni firmate, blocco dopo troppi tentativi, middleware. Nessun dato reale."""

from datetime import datetime

import pytest

from running_coach import auth
from running_coach.cli_ops import seconds_until


@pytest.fixture
def fast_scrypt(monkeypatch):
    monkeypatch.setattr(auth, "_SCRYPT", {"n": 2**10, "r": 8, "p": 1})


def test_token_roundtrip_and_tamper() -> None:
    secret = "ab" * 32
    tok = auth.make_token(secret, now=1000)
    assert auth.check_token(secret, tok, now=2000)
    assert not auth.check_token(secret, tok, now=1000 + auth.SESSION_S + 1)  # scaduto
    assert not auth.check_token("cd" * 32, tok, now=2000)  # altro segreto
    exp, sig = tok.split(".")
    assert not auth.check_token(secret, f"{int(exp) + 999}.{sig}", now=2000)  # scadenza manomessa
    assert not auth.check_token(secret, None) and not auth.check_token(None, tok)


def test_limiter_locks_after_five_fails() -> None:
    lim = auth.LoginLimiter()
    for i in range(4):
        lim.fail(now=100 + i)
    assert lim.locked_for(now=110) == 0
    lim.fail(now=110)
    assert lim.locked_for(now=111) > 0
    assert lim.locked_for(now=110 + auth.LOCK_S + 1) == 0


def test_seconds_until() -> None:
    assert seconds_until("09:00", datetime(2027, 1, 1, 8, 0)) == 3600
    assert seconds_until("09:00", datetime(2027, 1, 1, 9, 0)) == 24 * 3600


def test_login_flow(client, db, monkeypatch, fast_scrypt) -> None:
    monkeypatch.setenv("RUNNING_COACH_REQUIRE_LOGIN", "1")
    monkeypatch.setenv("RUNNING_COACH_INSECURE_COOKIE", "1")  # il TestClient parla http
    auth.limiter.success()
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/health").status_code == 200
    assert client.post("/api/auth/login", json={"password": "qualsiasi-cosa"}).status_code == 503

    with db() as s:
        with pytest.raises(ValueError):
            auth.set_password(s, "corta")
        auth.set_password(s, "una-password-lunga-di-prova")
    assert client.get("/api/auth/state").json() == {"required": True, "authenticated": False, "configured": True}
    assert client.post("/api/auth/login", json={"password": "sbagliata"}).status_code == 401
    r = client.post("/api/auth/login", json={"password": "una-password-lunga-di-prova"})
    assert r.status_code == 200
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert client.get("/api/status").status_code == 200
    assert client.get("/api/status").headers["cache-control"] == "no-store"

    # Cambiare password chiude le sessioni aperte
    with db() as s:
        auth.set_password(s, "un-altra-password-lunga")
    assert client.get("/api/status").status_code == 401

    for _ in range(auth.MAX_FAILS):
        client.post("/api/auth/login", json={"password": "sbagliata"})
    assert client.post("/api/auth/login", json={"password": "un-altra-password-lunga"}).status_code == 429
    auth.limiter.success()
    auth.limiter._locked_until = 0  # noqa: SLF001


def test_without_login_everything_is_open(client, monkeypatch) -> None:
    monkeypatch.delenv("RUNNING_COACH_REQUIRE_LOGIN", raising=False)
    assert client.get("/api/status").status_code == 200
    assert client.get("/api/auth/state").json()["authenticated"] is True
