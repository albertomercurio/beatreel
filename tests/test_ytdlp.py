from beatreel import ytdlp


def test_certificates_do_not_depend_on_the_system(monkeypatch):
    """The published Mac app couldn't find the certificates and YouTube didn't work."""
    monkeypatch.setenv("SSL_CERT_FILE", "/nowhere")
    monkeypatch.setenv("SSL_CERT_DIR", "/nowhere")
    assert len(ytdlp._tls().get_ca_certs()) > 100
