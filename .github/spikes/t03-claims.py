"""Static parsing of five previously retrieved public provenance documents.

No cryptographic verification. DER parser only extracts selected extension values.
No imports from downloaded distributions and no installation.
"""
import base64
import hashlib
import json
import re
import ssl
import sys
import urllib.parse
import urllib.request
from pathlib import Path

class CheckError(Exception):
    pass

def require(test, code):
    if not test:
        raise CheckError(code)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_json_key")
        result[key] = value
    return result

def parse_json(raw):
    return json.loads(raw, object_pairs_hook=unique_object)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def fetch(filename):
    require(re.fullmatch(r"[a-zA-Z0-9_.-]+\.whl", filename), "filename")
    name, version = filename.split("-")[:2]
    name = re.sub(r"[-_.]+", "-", name).lower()
    url = f"https://pypi.org/integrity/{name}/{version}/{filename}/provenance"
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    with opener.open(urllib.request.Request(url, headers={
        "User-Agent": "bounded-packaging-evidence/2", "Accept-Encoding": "identity"}),
        timeout=20) as response:
        require(response.status == 200 and response.geturl() == url, "response")
        require(response.headers.get("Content-Encoding", "identity") == "identity", "encoding")
        data = response.read(4_000_001)
        require(len(data) <= 4_000_000, "response_bound")
        return data

def der_items(data):
    """Bounded single-level DER TLV reader; does not validate X.509."""
    pos, count = 0, 0
    while pos < len(data):
        require(pos + 2 <= len(data), "der_header")
        tag, length = data[pos], data[pos + 1]
        pos += 2
        require(tag & 31 != 31, "der_tag")
        if length >= 128:
            n = length & 127
            require(1 <= n <= 4 and pos + n <= len(data), "der_length")
            require(data[pos] != 0, "der_length_minimal")
            length = int.from_bytes(data[pos:pos+n], "big")
            pos += n
            require(length >= 128, "der_length_minimal")
        require(pos + length <= len(data), "der_truncated")
        yield tag, data[pos:pos+length]
        pos += length
        count += 1
        require(count <= 512, "der_count")

def single(data, tag):
    items = list(der_items(data))
    require(len(items) == 1 and items[0][0] == tag, "der_shape")
    return items[0][1]

def oid_bytes(text):
    nums = [int(x) for x in text.split(".")]
    out = bytearray([40 * nums[0] + nums[1]])
    for n in nums[2:]:
        digits = [n & 127]
        while n > 127:
            n >>= 7
            digits.append(128 | (n & 127))
        out.extend(reversed(digits))
    return bytes(out)

OIDS = {oid_bytes(f"1.3.6.1.4.1.57264.1.{num}"): name for num, name in [
    (8, "issuer"), (9, "build_signer_uri"), (10, "build_signer_digest"),
    (12, "repository_uri"), (13, "source_digest"), (14, "source_ref"),
    (15, "repository_id"), (18, "config_uri"), (19, "config_digest")]}

def decode_claims(cert):
    require(0 < len(cert) <= 65536, "certificate_bound")
    certificate = list(der_items(single(cert, 0x30)))
    require(len(certificate) == 3 and certificate[0][0] == 0x30, "certificate_shape")
    tbs = list(der_items(certificate[0][1]))
    ext = [v for tag, v in tbs if tag == 0xa3]
    require(len(ext) == 1, "extension_container")
    claims, seen = {}, set()
    for tag, extension in der_items(single(ext[0], 0x30)):
        require(tag == 0x30, "extension_shape")
        fields = list(der_items(extension))
        require(len(fields) in (2, 3) and fields[0][0] == 6 and fields[-1][0] == 4,
                "extension_fields")
        if len(fields) == 3:
            require(fields[1][0] == 1 and fields[1][1] in (b"\x00", b"\xff"),
                    "critical_field")
        oid = fields[0][1]
        require(oid not in seen, "duplicate_extension")
        seen.add(oid)
        if oid in OIDS:
            val = single(fields[-1][1], 0x0c).decode("utf-8")
            require(0 < len(val) <= 1024 and all(32 <= ord(c) < 127 for c in val),
                    "extension_value")
            claims[OIDS[oid]] = val
    return claims

def check_subject(statement, expected):
    require(statement.get("_type") == "https://in-toto.io/Statement/v1", "statement_type")
    require(statement.get("predicateType") == "https://docs.pypi.org/attestations/publish/v1",
            "predicate")
    require(statement.get("subject") == [
        {"name": expected["file"], "digest": {"sha256": expected["sha256"]}}],
        "subject")

def check_identity(claims, expected):
    repo_uri = "https://github.com/" + expected["repository"]
    prefix = repo_uri + "/.github/workflows/" + expected["workflow"] + "@"
    require(claims.get("issuer") == "https://token.actions.githubusercontent.com", "issuer")
    require(claims.get("repository_uri") == repo_uri, "repository")
    require(claims.get("source_digest") == expected["commit"], "source_commit")
    suffixes = [expected["commit"]]
    if "source_ref" in claims:
        require(claims["source_ref"].startswith("refs/"), "source_ref")
        suffixes.append(claims["source_ref"])
    require(claims.get("config_uri") in [prefix + x for x in suffixes], "workflow")
    # Build signer and build config digests may represent a distinct reusable
    # workflow. They are reported, not assumed equal to the source commit.

def self_test():
    require(single(b"\x0c\x03abc", 0x0c) == b"abc", "der_fixture")
    require(oid_bytes("1.3.6.1.4.1.57264.1.13").hex() == "2b0601040183bf30010d",
            "oid_fixture")
    expected = {"file": "synthetic.whl", "sha256": "0"*64,
                "repository": "example/project", "workflow": "release.yml", "commit": "1"*40}
    statement = {"_type": "https://in-toto.io/Statement/v1",
                 "predicateType": "https://docs.pypi.org/attestations/publish/v1",
                 "subject": [{"name": expected["file"], "digest": {"sha256": expected["sha256"]}}]}
    claims = {"issuer": "https://token.actions.githubusercontent.com",
              "repository_uri": "https://github.com/example/project",
              "source_digest": expected["commit"],
              "config_uri": "https://github.com/example/project/.github/workflows/release.yml@"+expected["commit"]}
    check_subject(statement, expected)
    check_identity(claims, expected)
    for probe, reason in [
        (lambda: single(b"\x0c\x05abc", 0x0c), "der_truncated"),
        (lambda: parse_json(b'{"x":1,"x":2}'), "duplicate_json_key"),
        (lambda: check_subject(statement, dict(expected, sha256="2"*64)), "subject"),
        (lambda: check_identity(claims, dict(expected, commit="2"*40)), "source_commit"),
        (lambda: check_identity(claims, dict(expected, workflow="wrong.yml")), "workflow")]:
        try:
            probe()
        except CheckError as error:
            require(str(error) == reason, "unexpected_fixture_error")
        else:
            raise CheckError("negative_fixture_accepted")
    print("self_test: positive and five negative cases passed", flush=True)

def inspect(raw, expected):
    require(sha(raw) == expected["provenance_sha256"], "provenance_changed")
    obj = parse_json(raw)
    require(obj.get("version") == 1, "provenance_version")
    bundles = obj["attestation_bundles"]
    require(isinstance(bundles, list) and len(bundles) == 1, "bundle_count")
    bundle = bundles[0]
    publisher = bundle["publisher"]
    require(publisher.get("kind") == "GitHub" and publisher.get("repository") == expected["repository"]
            and publisher.get("workflow") == expected["workflow"], "publisher_claim")
    attestations = bundle["attestations"]
    require(isinstance(attestations, list) and len(attestations) == 1, "attestation_count")
    attestation = attestations[0]
    require(attestation.get("version") == 1, "attestation_version")
    envelope = attestation["envelope"]
    raw_statement = base64.b64decode(envelope["statement"], validate=True)
    require(len(raw_statement) <= 65536, "statement_bound")
    check_subject(parse_json(raw_statement), expected)
    material = attestation["verification_material"]
    cert = base64.b64decode(material["certificate"], validate=True)
    claims = decode_claims(cert)
    check_identity(claims, expected)
    entries = material["transparency_entries"]
    require(isinstance(entries, list) and 0 < len(entries) <= 10, "log_entries")
    return {"file": expected["file"], "provenance_sha256": sha(raw),
            "statement_sha256": sha(raw_statement), "certificate_sha256": sha(cert),
            "expected_source_commit": expected["commit"], "claims": claims,
            "transparency_entries": len(entries),
            "status": "claims_match_unverified"}

def main():
    self_test()
    raw = Path(sys.argv[1]).read_bytes()
    require(len(raw) <= 10000, "manifest_bound")
    manifest = parse_json(raw)
    require(len(manifest) == 5 and len({x["file"] for x in manifest}) == 5, "manifest_scope")
    print("input_sha256="+sha(raw), flush=True)
    failures = 0
    for expected in manifest:
        try:
            result = inspect(fetch(expected["file"]), expected)
        except Exception as error:
            failures += 1
            result = {"file": expected["file"], "status": "not_matched",
                      "error": str(error) if isinstance(error, CheckError) else type(error).__name__}
        print("evidence "+json.dumps(result, sort_keys=True, ensure_ascii=True), flush=True)
    print("evidence "+json.dumps({"summary":{"claim_matches":5-failures,"failed":failures,
          "cryptographically_verified":0,"resolution_gate":"open"}}, sort_keys=True), flush=True)
    return 0 if failures == 0 else 1

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print("collector_failed: "+(str(error) if isinstance(error, CheckError) else type(error).__name__))
        sys.exit(1)
