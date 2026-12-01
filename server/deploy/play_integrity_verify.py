#!/usr/bin/env python3
"""Asks Google what a Play Integrity token of the Android client says (O828; server data/scripts/chaos/playintegrity.lua).

  python3 -I server/deploy/play_integrity_verify.py one TOKEN_FILE
        TOKEN_FILE is the JSON the game server wrote ({"token", "nonce", "package"}). Writes TOKEN_FILE.verdict: Google's
        decoded answer ({"tokenPayloadExternal": {...}}) or {"error": "..."}; the game server judges it
        (playintegrity_core.lua P.judge) and removes both files. Never prints the token or the key.
  python3 -I server/deploy/play_integrity_verify.py check
        is the service account key there and readable (no call to Google); exit 0 / 1

The service account key (the JSON Google Cloud gives, with private_key and client_email) is read from the file named by
CHAOS_PLAY_INTEGRITY_KEY, else /etc/chaos/play_integrity.json (mode 600, owner the game server's user). It never goes in
the repository. Setup: server/README.md "Raising the cost of a memory dump (O828)". Needs python3-cryptography (RS256).
"""
import base64
import json
import os
import sys
import time
import urllib.parse
import urllib.request

KEY_PATH = "/etc/chaos/play_integrity.json"
SCOPE = "https://www.googleapis.com/auth/playintegrity"
DECODE_URL = "https://playintegrity.googleapis.com/v1/%s:decodeIntegrityToken"
MAX_TOKEN = 6000


class VerifyError(Exception):
    pass


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def key_path():
    return os.environ.get("CHAOS_PLAY_INTEGRITY_KEY") or KEY_PATH


def load_account(path):
    try:
        with open(path, encoding="utf-8") as f:
            acc = json.load(f)
    except FileNotFoundError:
        raise VerifyError("no service account key (%s)" % path)
    except (OSError, ValueError):
        raise VerifyError("service account key unreadable")
    if not isinstance(acc, dict) or not acc.get("private_key") or not acc.get("client_email"):
        raise VerifyError("service account key without private_key / client_email")
    return acc


def rs256(pem, message):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    key = serialization.load_pem_private_key(pem.encode("ascii"), password=None)
    return key.sign(message, padding.PKCS1v15(), hashes.SHA256())


def assertion(acc, now, sign=rs256):
    """the signed JWT a service account trades for an access token (RFC 7523)"""
    aud = acc.get("token_uri") or "https://oauth2.googleapis.com/token"
    head = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = b64url(json.dumps({"iss": acc["client_email"], "scope": SCOPE, "aud": aud, "iat": int(now),
                              "exp": int(now) + 600}, separators=(",", ":")).encode())
    signing = (head + "." + body).encode("ascii")
    return head + "." + body + "." + b64url(sign(acc["private_key"], signing)), aud


def http_post(url, data, headers, timeout=10):
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def access_token(acc, now, post=http_post, sign=rs256):
    jwt, aud = assertion(acc, now, sign)
    form = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                                   "assertion": jwt}).encode("ascii")
    status, body = post(aud, form, {"Content-Type": "application/x-www-form-urlencoded"})
    if status != 200:
        raise VerifyError("token endpoint answered %d" % status)
    try:
        tok = json.loads(body)["access_token"]
    except (ValueError, KeyError, TypeError):
        raise VerifyError("token endpoint answer without access_token")
    return tok


def decode(acc, package, token, now, post=http_post, sign=rs256):
    bearer = access_token(acc, now, post, sign)
    status, body = post(DECODE_URL % urllib.parse.quote(package, safe=""),
                        json.dumps({"integrity_token": token}).encode("ascii"),
                        {"Content-Type": "application/json", "Authorization": "Bearer " + bearer})
    if status != 200:
        raise VerifyError("decodeIntegrityToken answered %d" % status)
    try:
        out = json.loads(body)
    except ValueError:
        raise VerifyError("decodeIntegrityToken answer is not JSON")
    if not isinstance(out, dict) or not isinstance(out.get("tokenPayloadExternal"), dict):
        raise VerifyError("decodeIntegrityToken answer without tokenPayloadExternal")
    return {"tokenPayloadExternal": out["tokenPayloadExternal"]}


def read_request(path):
    try:
        with open(path, encoding="utf-8") as f:
            req = json.load(f)
    except (OSError, ValueError):
        raise VerifyError("token file unreadable")
    token, package = req.get("token") if isinstance(req, dict) else None, req.get("package") if isinstance(req, dict) else None
    if not isinstance(token, str) or not 20 <= len(token) <= MAX_TOKEN or not isinstance(package, str) or not package:
        raise VerifyError("token file without token / package")
    return token, package


def write_verdict(path, verdict):
    out = path + ".verdict"
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(verdict, f)
    os.replace(tmp, out)  # the game server polls for the file: it appears whole
    return out


def one(path, post=http_post, sign=rs256, now=None):
    try:
        token, package = read_request(path)
        verdict = decode(load_account(key_path()), package, token, time.time() if now is None else now, post, sign)
    except VerifyError as e:
        verdict = {"error": str(e)}
    except Exception as e:  # never leave the game server waiting on a crash; no token in the text
        verdict = {"error": "verifier failed: %s" % type(e).__name__}
    return write_verdict(path, verdict)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "one":
        one(argv[1])
        return 0
    if argv == ["check"]:
        try:
            acc = load_account(key_path())
        except VerifyError as e:
            print("play integrity: %s" % e)
            return 1
        print("play integrity: service account %s" % acc["client_email"])
        return 0
    print(__doc__.strip().split("\n\n")[0], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
