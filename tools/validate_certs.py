#!/usr/bin/env python3
"""Check that a PEM bundle holds at least one parseable certificate.

Usage: validate_certs.py <roots.pem>
"""
import re
import subprocess
import sys

pem = open(sys.argv[1]).read()
certs = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", pem, re.S)
if not certs:
    sys.exit("no certificates found")
for c in certs:
    out = subprocess.run(["openssl", "x509", "-noout", "-subject", "-enddate", "-fingerprint", "-sha256"],
                         input=c, text=True, capture_output=True, check=True).stdout
    print(out.strip())
print(len(certs), "certificates OK")
