from beatreel import ytdlp


def test_certificates_do_not_depend_on_the_system(monkeypatch):
    """Il programma pubblicato per Mac non trovava i certificati e YouTube non funzionava."""
    monkeypatch.setenv("SSL_CERT_FILE", "/nessuno")
    monkeypatch.setenv("SSL_CERT_DIR", "/nessuno")
    assert len(ytdlp._tls().get_ca_certs()) > 100
