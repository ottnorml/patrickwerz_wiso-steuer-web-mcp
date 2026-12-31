"""Bounded release-listing comparison; no candidate artifact retrieval or execution."""
import datetime
import hashlib
import importlib
import json
import platform
import re
import ssl
import sys
import urllib.parse
import urllib.request
from pathlib import Path

TARGET = {
    "ast-serialize": "0.13.1", "cffi": "2.1.1",
    "charset-normalizer": "3.5.3", "coverage": "7.18.1",
    "cryptography": "51.0.1", "greenlet": "3.5.6", "librt": "0.17.0",
    "markupsafe": "3.0.4", "msgpack": "1.2.4", "mypy": "2.5.0",
    "playwright": "1.66.1", "pydantic-core": "2.50.5",
    "rpds-py": "2026.12.2", "ruff": "0.17.8", "tomli": "2.5.0",
}
PRIOR = {
    "cffi": ("cffi-2.1.1-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
             "c1453022f490d2459a11819d83ad1d586e9ff65a12ac3e705ffebd46d3685dcf", 221822),
    "cryptography": ("cryptography-51.0.1-cp311-abi3-manylinux_2_34_x86_64.whl",
                     "17805e0fa1d90997b0841d4091e7f96b333af9ad5807f6dfee3ea2e630f5ed54", 4922676),
    "pydantic-core": ("pydantic_core-2.50.5-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
                      "470bbc2495367f60d3ca849a8039e4c164701d10637e7743f4427d92651bdb6d", 2264846),
}
def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def emit(value):
    print("evidence " + json.dumps(value, sort_keys=True, ensure_ascii=True), flush=True)

def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def listing(name, version):
    require(TARGET.get(name) == version, "unapproved identity")
    url = "https://pypi.org/pypi/" + name + "/" + version + "/json"
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()),
    )
    with opener.open(urllib.request.Request(url, headers={
        "User-Agent": "bounded-packaging-evidence/1", "Accept-Encoding": "identity",
    }), timeout=20) as res:
        require(res.status == 200 and res.geturl() == url, "unexpected response")
        require(res.headers.get("Content-Encoding", "identity") == "identity", "encoding")
        raw = res.read(4_000_001)
        require(len(raw) <= 4_000_000, "listing bound")
    return json.loads(raw, object_pairs_hook=pairs), sha(raw)

def main():
    require(sys.flags.isolated and sys.flags.no_site, "python flags")
    require(platform.system() == "Linux" and platform.machine() == "x86_64"
            and sys.version_info[:3] == (3, 12, 3), "unreviewed runner tuple")
    directory = Path("/usr/lib/python3/dist-packages")
    require((directory / "packaging/__init__.py").is_file(), "system parser unavailable")
    sys.path.append(str(directory))
    mods = {n: importlib.import_module(n) for n in (
        "packaging", "packaging.tags", "packaging.utils", "packaging.version",
        "packaging.specifiers", "packaging.requirements")}
    for m in mods.values():
        require(Path(m.__file__).resolve().is_relative_to(directory.resolve()), "parser origin")
    tags, utils, version, spec = (mods["packaging."+n] for n in ("tags","utils","version","specifiers"))
    ranks = {tag: i for i, tag in enumerate(tags.sys_tags())}
    emit({"kind":"runner", "python":platform.python_version(), "arch":platform.machine(),
          "libc":platform.libc_ver(), "python_sha256":sha(Path(sys.executable).resolve().read_bytes()),
          "parser_version":mods["packaging"].__version__,
          "parser_sha256":{n:sha(Path(m.__file__).read_bytes()) for n,m in mods.items()},
          "at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "scope":"15 exact public release JSON listings only; no wheel bytes"})
    require(not (utils.parse_wheel_filename("sample-1.0-cp314-cp314-macosx_11_0_arm64.whl")[3] & ranks.keys()), "foreign tag accepted")
    require(bool(utils.parse_wheel_filename("sample-1.0-py3-none-any.whl")[3] & ranks.keys()), "universal tag rejected")
    for name, ver in TARGET.items():
        doc, digest = listing(name, ver)
        info = doc["info"]
        require(utils.canonicalize_name(info["name"]) == name and version.Version(info["version"]) == version.Version(ver), "release identity")
        candidates = []
        for f in doc["urls"]:
            if f["packagetype"] != "bdist_wheel" or f.get("yanked", False):
                continue
            fn = f["filename"]
            wn, wv, _, wt = utils.parse_wheel_filename(fn)
            require(wn == name and wv == version.Version(ver), "wheel identity")
            supported = wt & ranks.keys()
            rp = f.get("requires_python") or info.get("requires_python")
            if not supported or (rp and not spec.SpecifierSet(rp).contains(platform.python_version())):
                continue
            require(re.fullmatch(r"[a-zA-Z0-9_.-]+[.]whl", fn) and re.fullmatch(r"[0-9a-f]{64}", f["digests"]["sha256"]) and isinstance(f["size"], int) and f["size"] > 0, "file metadata")
            require(urllib.parse.urlsplit(f["url"]).scheme == "https" and urllib.parse.urlsplit(f["url"]).netloc == "files.pythonhosted.org", "artifact origin")
            candidates.append((min(ranks[t] for t in supported), fn, f["digests"]["sha256"], f["size"], rp))
        require(bool(candidates), "no compatible listed wheel: "+name)
        candidates.sort()
        chosen = candidates[0]
        if name in PRIOR:
            exact = [c for c in candidates if c[1:4] == PRIOR[name]]
            require(len(exact) == 1, "prior Linux receipt changed: "+name)
            chosen = exact[0]
        emit({"kind":"wheel_candidate", "name":name, "version":ver, "filename":chosen[1],
              "sha256":chosen[2], "bytes":chosen[3], "requires_python":chosen[4],
              "release_json_sha256":digest, "compatible_count":len(candidates),
              "prior_static_receipt":name in PRIOR, "wheel_bytes_fetched":False,
              "release_license_expression":info.get("license_expression"),
              "release_requirements_sha256":sha(json.dumps(info.get("requires_dist"),sort_keys=True).encode()),
              "release_vulnerability_count":len(doc.get("vulnerabilities", []))})
    emit({"kind":"summary", "listings":len(TARGET), "prior_static_receipts":len(PRIOR),
          "new_candidate_files":len(TARGET)-len(PRIOR), "new_wheel_downloads":0,
          "gate_closed":False})

if __name__ == "__main__":
    main()
