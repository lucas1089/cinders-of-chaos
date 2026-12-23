#!/usr/bin/env python3
"""Tests of play_integrity_verify.py (O828) with a fake Google: the JWT assertion (signed with a throwaway RSA key when
python cryptography is there), the token exchange, the decode call, every refusal written as {"error"} so the game
server never waits, no token or key in the verdict. No network.

python3 -I server/deploy/play_integrity_verify_test.py
"""
import base64
import json
import os
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import play_integrity_verify as V  # noqa: E402

FAILS = []
TOKEN = "eyJhbGciOiJBMjU2S1ciLCJlbmMiOiJBMjU2R0NNIn0." + "x" * 200


def eq(got, want, what):
    if got != want:
        FAILS.append("%s: got %r, want %r" % (what, got, want))


def fake_sign(pem, msg):
    return b"sig:" + msg[:8]


class FakeGoogle:
    def __init__(self, token_status=200, decode_status=200, payload=None):
        self.calls = []
        self.token_status, self.decode_status = token_status, decode_status
        self.payload = payload if payload is not None else {"tokenPayloadExternal": {
            "requestDetails": {"nonce": "n" * 43, "requestPackageName": "com.cindersofchaos.client"},
            "deviceIntegrity": {"deviceRecognitionVerdict": ["MEETS_DEVICE_INTEGRITY"]}}}

    def __call__(self, url, data, headers):
        self.calls.append((url, data, headers))
        if url.endswith("/token"):
            return self.token_status, json.dumps({"access_token": "ya29.fake"}).encode()
        return self.decode_status, json.dumps(self.payload).encode()


def unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        key = os.path.join(tmp, "sa.json")
        json.dump({"client_email": "verifier@example.iam.gserviceaccount.com", "private_key": "PEM",
                   "token_uri": "https://oauth2.googleapis.com/token"}, open(key, "w"))
        os.environ["CHAOS_PLAY_INTEGRITY_KEY"] = key
        req = os.path.join(tmp, "7-abc.json")
        json.dump({"token": TOKEN, "nonce": "n" * 43, "package": "com.cindersofchaos.client"}, open(req, "w"))

        # the assertion: header, claims, signature over header.claims
        jwt, aud = V.assertion(json.load(open(key)), 1000, fake_sign)
        head, body, sig = jwt.split(".")
        eq(json.loads(unb64(head)), {"alg": "RS256", "typ": "JWT"}, "jwt header")
        claims = json.loads(unb64(body))
        eq((claims["iss"], claims["scope"], claims["aud"], claims["exp"] - claims["iat"]),
           ("verifier@example.iam.gserviceaccount.com", V.SCOPE, aud, 600), "jwt claims")
        eq(unb64(sig), b"sig:" + (head + "." + body).encode()[:8], "signed over header.claims")

        # a good answer
        g = FakeGoogle()
        out = V.one(req, post=g, sign=fake_sign, now=1000)
        eq(out, req + ".verdict", "verdict path")
        v = json.load(open(out))
        eq(v["tokenPayloadExternal"]["deviceIntegrity"]["deviceRecognitionVerdict"], ["MEETS_DEVICE_INTEGRITY"], "payload")
        eq(len(g.calls), 2, "token exchange then decode")
        eq(g.calls[1][0], "https://playintegrity.googleapis.com/v1/com.cindersofchaos.client:decodeIntegrityToken", "decode url")
        eq(g.calls[1][2]["Authorization"], "Bearer ya29.fake", "bearer")
        eq(json.loads(g.calls[1][1]), {"integrity_token": TOKEN}, "the token goes to Google only")
        eq(os.path.exists(out + ".tmp"), False, "written atomically")

        # every failure is a verdict with an error, never the token or the key
        def err_of(**kw):
            g2 = FakeGoogle(**kw)
            text = open(V.one(req, post=g2, sign=fake_sign, now=1000)).read()
            eq(TOKEN in text or "PEM" in text, False, "no secret in the verdict")
            return json.loads(text).get("error")
        eq(err_of(token_status=401), "token endpoint answered 401", "token refused")
        eq(err_of(decode_status=403), "decodeIntegrityToken answered 403", "decode refused")
        eq(err_of(payload={"other": 1}), "decodeIntegrityToken answer without tokenPayloadExternal", "no payload")
        os.environ["CHAOS_PLAY_INTEGRITY_KEY"] = os.path.join(tmp, "none.json")
        eq(err_of().startswith("no service account key"), True, "no key file")
        eq(V.main(["check"]), 1, "check without a key")
        os.environ["CHAOS_PLAY_INTEGRITY_KEY"] = key
        eq(V.main(["check"]), 0, "check with a key")
        json.dump({"token": "short", "package": "p"}, open(req, "w"))
        eq(err_of(), "token file without token / package", "bad token file")
        open(req, "w").write("not json")
        eq(err_of(), "token file unreadable", "unreadable token file")

        def boom(url, data, headers):
            raise ConnectionError("down")
        json.dump({"token": TOKEN, "nonce": "n" * 43, "package": "com.cindersofchaos.client"}, open(req, "w"))
        eq(json.load(open(V.one(req, post=boom, sign=fake_sign, now=1000)))["error"], "verifier failed: ConnectionError",
           "a crash still writes a verdict")
        eq(V.main(["nothing"]), 2, "usage")

        # RS256 with a throwaway key, checked with its public half
        try:
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import padding, rsa
        except ImportError:
            testskip.skip('cryptography', 'cryptography missing: RS256 step')
        else:
            k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            pem = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()).decode()
            jwt, _ = V.assertion({"client_email": "a@b", "private_key": pem}, 1000)
            h, b, s = jwt.split(".")
            k.public_key().verify(unb64(s), (h + "." + b).encode(), padding.PKCS1v15(), hashes.SHA256())
    if FAILS:
        print("\n".join(FAILS))
        print("play_integrity_verify: %d failure(s)" % len(FAILS))
        return 1
    print("play_integrity_verify: all tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
