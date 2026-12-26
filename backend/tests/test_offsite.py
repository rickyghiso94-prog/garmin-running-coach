"""Copia dei backup su Object Storage (PAR): server HTTP finto in locale, file SINTETICI."""

import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from running_coach import cli_ops, offsite


class _Fake:
    def __init__(self, statuses: list[int]) -> None:
        self.statuses = list(statuses)
        self.received: list[tuple[str, bytes]] = []


@pytest.fixture
def fake_store():
    state = _Fake([])

    class Handler(BaseHTTPRequestHandler):
        def do_PUT(self) -> None:  # noqa: N802
            body = self.rfile.read(int(self.headers["Content-Length"]))
            status = state.statuses.pop(0) if state.statuses else 200
            if status == 200:
                state.received.append((self.path, body))
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *_args) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state.base = f"http://127.0.0.1:{server.server_address[1]}/p/SEGRETO/n/ns/b/backup/o/"
    yield state
    server.shutdown()


def _file(tmp_path):
    f = tmp_path / "running-coach-20260101-090000.rcbak"
    f.write_bytes(b"dati-cifrati-finti" * 100)
    return f


def test_upload_puts_file_under_its_name(fake_store, tmp_path) -> None:
    f = _file(tmp_path)
    assert offsite.upload(f, fake_store.base, backoff=(0,)) == 1800
    path, body = fake_store.received[0]
    assert path.endswith("/o/running-coach-20260101-090000.rcbak") and body == f.read_bytes()


def test_upload_retries_server_errors(fake_store, tmp_path) -> None:
    fake_store.statuses = [503, 500]
    assert offsite.upload(_file(tmp_path), fake_store.base, backoff=(0,)) == 1800
    assert len(fake_store.received) == 1


def test_upload_stops_on_forbidden_and_hides_url(fake_store, tmp_path) -> None:
    fake_store.statuses = [403, 200]
    with pytest.raises(offsite.OffsiteError) as e:
        offsite.upload(_file(tmp_path), fake_store.base, backoff=(0,))
    assert "403" in str(e.value) and "SEGRETO" not in str(e.value)
    assert fake_store.received == []  # nessun secondo tentativo dopo un 403


def test_url_validation(tmp_path) -> None:
    f = _file(tmp_path)
    with pytest.raises(offsite.OffsiteError, match="https"):
        offsite.upload(f, "http://esempio.it/p/x/n/ns/b/b/o/")
    with pytest.raises(offsite.OffsiteError, match="/o/"):
        offsite.upload(f, "https://objectstorage.eu-milan-1.oraclecloud.com/p/x/n/ns/b/b/o/oggetto")


def test_daily_copy_logs_without_url(fake_store, tmp_path, monkeypatch, caplog) -> None:
    f = _file(tmp_path)
    monkeypatch.setattr(offsite, "par_url", lambda: fake_store.base)
    monkeypatch.setattr(offsite, "BACKOFF_S", (0.0,))
    with caplog.at_level(logging.INFO, logger="running_coach.daily"):
        assert cli_ops._copy_offsite(f) is True
        fake_store.statuses = [404]
        assert cli_ops._copy_offsite(f) is False
    assert "copia esterna: running-coach-20260101-090000.rcbak" in caplog.text
    assert "HTTP 404" in caplog.text and "SEGRETO" not in caplog.text
    monkeypatch.setattr(offsite, "par_url", lambda: None)
    assert cli_ops._copy_offsite(f) is False
