"""HTTPS for Module 5. Certificate checking is always ON.
On Windows, `truststore` lets Windows verify certificates (and fetch missing ones),
which Python's default ssl module does not do."""
import ssl, urllib.request


def ssl_context():
    try:
        import truststore
    except ImportError:
        return ssl.create_default_context()
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def urlopen(req, timeout):
    return urllib.request.urlopen(req, timeout=timeout, context=ssl_context())
