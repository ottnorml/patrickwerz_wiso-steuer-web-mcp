"""Temporary T03 evidence collector. Standard library only, no extraction/import."""
import base64
import csv
import hashlib
import io
import json
import platform
import re
import ssl
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from email.parser import BytesParser
from pathlib import Path

MANIFEST_SHA = "00737c780d331fee7a78b4f158f63c581b681442f6446fee56cfedcb0d153f7d"


class CheckError(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise CheckError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get(url, host, cap):
    p = urllib.parse.urlsplit(url)
    require(p.scheme == "https" and p.netloc == host and not p.query
            and not p.fragment, "unapproved_url")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()),
    )
    with opener.open(urllib.request.Request(url, headers={
        "User-Agent": "bounded-packaging-evidence/1",
        "Accept-Encoding": "identity",
    }), timeout=20) as response:
        require(response.status == 200 and response.geturl() == url, "response")
        require(response.headers.get("Content-Encoding", "identity") == "identity",
                "content_encoding")
        data = response.read(cap + 1)
        require(len(data) <= cap, "response_bound")
        return data


def safe_member(info):
    name = info.filename
    require(info.orig_filename == name and len(name) <= 512
            and not name.startswith("/") and "\\" not in name
            and ":" not in name
            and all(part not in ("", ".", "..") for part in name.rstrip("/").split("/"))
            and all(ord(c) >= 32 and ord(c) != 127 for c in name),
            "unsafe_member")
    mode = stat.S_IFMT(info.external_attr >> 16)
    require(mode in (0, stat.S_IFREG, stat.S_IFDIR)
            and (mode != stat.S_IFDIR or info.is_dir())
            and not info.flag_bits & 1, "unsafe_member_type")


def inspect(data, name, version):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        require(len(infos) <= 25000 and sum(i.file_size for i in infos) <= 400_000_000,
                "archive_bound")
        for info in infos:
            safe_member(info)
        require(len({i.filename for i in infos}) == len(infos), "duplicate_member")
        files = {i.filename: i for i in infos if not i.is_dir()}
        require(len({n.casefold() for n in files}) == len(files), "case_collision")
        records = [n for n in files if n.endswith(".dist-info/RECORD")]
        require(len(records) == 1, "record_count")
        record = records[0]
        prefix = record.rsplit("/", 1)[0]
        require(prefix == name.replace("-", "_") + "-" + version + ".dist-info",
                "dist_info_identity")
        rows = list(csv.reader(io.StringIO(archive.read(record).decode("utf-8"), newline="")))
        require(all(len(r) == 3 for r in rows), "record_shape")
        require(len({r[0] for r in rows}) == len(rows) and {r[0] for r in rows} == set(files),
                "record_coverage")
        notices, native, startup = [], [], []
        count = 0
        for path, digest, size in rows:
            if path == record:
                require(not digest and not size, "record_self")
                continue
            content = archive.read(path)
            require(size == str(len(content)), "record_size")
            algorithm, sep, expected = digest.partition("=")
            require(sep and algorithm in ("sha256", "sha384", "sha512"), "record_algorithm")
            calculated = base64.urlsafe_b64encode(
                hashlib.new(algorithm, content).digest()).decode().rstrip("=")
            require(expected == calculated, "record_digest")
            count += 1
            base = path.rsplit("/", 1)[-1].lower()
            parts = path.lower().split("/")
            entry = {"path": path, "sha256": sha(content), "size": len(content)}
            if (re.search(r"licen[cs]e|copying|notice|copyright|authors", base)
                    or "licenses" in parts):
                notices.append(entry)
            magic = content[:4]
            if (base.endswith((".so", ".dylib", ".dll", ".pyd", ".exe", ".node"))
                    or magic in (b"\x7fELF", b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe",
                                 b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe",
                                 b"\xbe\xba\xfe\xca", b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca")
                    or content[:2] == b"MZ" or files[path].external_attr >> 16 & 0o111):
                native.append(entry)
            if base.endswith(".pth") or base in ("sitecustomize.py", "usercustomize.py"):
                startup.append(entry)
        meta = archive.read(prefix + "/METADATA")
        parsed = BytesParser().parsebytes(meta)
        require(parsed.get_all("Name") and len(parsed.get_all("Name")) == 1
                and norm(parsed["Name"]) == name
                and parsed.get_all("Version") == [version], "metadata_identity")
        wheel = archive.read(prefix + "/WHEEL")
        expression = str(parsed.get("License-Expression", ""))
        if not re.fullmatch(r"[a-zA-Z0-9 .()+:-]{0,256}", expression):
            expression = None
        return {"record_rows": count, "metadata_sha256": sha(meta), "wheel_sha256": sha(wheel),
                "requires_dist_count": len(parsed.get_all("Requires-Dist", [])),
                "license_expression": expression, "notices": notices,
                "native_or_executable": native, "startup": startup}


def self_test():
    name, version = "sample", "1.0"
    prefix = "sample-1.0.dist-info/"
    def fixture(extra=None, corrupt=False):
        files = {"sample.py": b"synthetic only", prefix + "METADATA":
                 b"Name: sample\nVersion: 1.0\n", prefix + "WHEEL": b"Wheel-Version: 1.0\n"}
        if extra:
            files[extra] = b"x"
        rows = []
        for path, content in files.items():
            value = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).decode().rstrip("=")
            rows.append([path, "sha256=" + value, str(len(content))])
        if corrupt:
            rows[0][1] = "sha256=incorrect"
        rows.append([prefix + "RECORD", "", ""])
        output = io.StringIO(newline="")
        csv.writer(output).writerows(rows)
        files[prefix + "RECORD"] = output.getvalue().encode()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            for path, content in files.items():
                archive.writestr(path, content)
        return buf.getvalue()
    require(inspect(fixture(), name, version)["record_rows"] == 3, "positive_fixture")
    for data, reason in ((fixture("../escape"), "unsafe_member"),
                         (fixture(corrupt=True), "record_digest")):
        try:
            inspect(data, name, version)
        except CheckError as error:
            require(str(error) == reason, "unexpected_fixture_error")
        else:
            raise CheckError("negative_fixture_accepted")
    print("self_test: positive, unsafe path, corrupt RECORD passed", flush=True)


def emit(result):
    print("evidence " + json.dumps(result, ensure_ascii=True, sort_keys=True), flush=True)




# Exact owner-approved file identities from PR 11. No resolution, install or extraction.
import datetime
import importlib
import struct
from collections import Counter

TARGET = [
  {
    "filename": "playwright-1.66.1-py3-none-manylinux1_x86_64.whl",
    "sha256": "e7914239af3b60589b8f6c19ee6fb04a9d65ee094d1be30e7e839f5e71440aa7",
    "bytes": 54767847,
    "name": "playwright",
    "version": "1.66.1",
    "release_requirements_sha256": "d7a598243b6ebf60b053ce6eb8b72054f11915e2a141dcff68695aeb37e0fe5a"
  },
  {
    "filename": "rpds_py-2026.12.2-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
    "sha256": "766949b55603920e450a9f38025af80cedd35d0af0237162067d929efa82aa9f",
    "bytes": 370768,
    "name": "rpds-py",
    "version": "2026.12.2",
    "release_requirements_sha256": "74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b"
  },
  {
    "filename": "ruff-0.17.8-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
    "sha256": "c7bd5ecaa7d7546b337e0219be60a935b1bb9ef390fa337c7879b691bc022824",
    "bytes": 10681754,
    "name": "ruff",
    "version": "0.17.8",
    "release_requirements_sha256": "74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b"
  },
  {
    "filename": "tomli-2.5.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "6cf74416bdc94ae458b14e37286c1073081850ac8459a00d0c5efef5d44294c6",
    "bytes": 286435,
    "name": "tomli",
    "version": "2.5.0",
    "release_requirements_sha256": "74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b"
  }
]
def unique(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate_json")
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs)

def parser():
    require(sys.flags.isolated and sys.flags.no_site, "python_flags")
    p = Path("/usr/lib/python3/dist-packages")
    require((p / "packaging/__init__.py").is_file(), "system_parser_missing")
    sys.path.append(str(p))
    mods = {n: importlib.import_module("packaging."+n) for n in ("utils", "tags", "requirements", "specifiers")}
    require(all(Path(m.__file__).resolve().is_relative_to(p.resolve()) for m in mods.values()), "parser_origin")
    return mods

def details(data, item, release, mods):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        prefix = item["name"].replace("-", "_") + "-" + item["version"] + ".dist-info/"
        m = BytesParser().parsebytes(z.read(prefix+"METADATA"))
        w = BytesParser().parsebytes(z.read(prefix+"WHEEL"))
        req = mods["requirements"].Requirement
        a = sorted(str(req(x)) for x in m.get_all("Requires-Dist", []))
        b = sorted(str(req(x)) for x in (release.get("requires_dist") or []))
        require(len(a) <= 150 and all(len(x) <= 1024 and x.isascii() and all(ord(c)>=32 for c in x) and req(x).url is None for x in a), "requirement_bounds")
        tags = mods["tags"]
        _, _, _, filename_tags = mods["utils"].parse_wheel_filename(item["filename"])
        wheel_tags = set().union(*(tags.parse_tag(t) for t in w.get_all("Tag", [])))
        tag_match = filename_tags == wheel_tags
        tag_compatible = bool(filename_tags & set(tags.sys_tags()) & wheel_tags)
        # Report the exact mismatch, never mark the tag check as passed on a mismatch.
        if not tag_match or not tag_compatible:
            emit({"kind":"tag_discrepancy","name":item["name"],"filename_tags":sorted(str(t) for t in filename_tags),
                  "wheel_tags":sorted(str(t) for t in wheel_tags),"compatible_intersection":tag_compatible})
        rp = m.get("Requires-Python", "")
        require(not rp or mods["specifiers"].SpecifierSet(rp).contains(platform.python_version()), "python_incompatible")
        components, driver = [], {}
        for n in z.namelist():
            low = n.lower()
            if low.endswith(".json") and ("sbom" in low or "cyclonedx" in low) and z.getinfo(n).file_size <= 2_000_000:
                obj = unique(z.read(n))
                if obj.get("bomFormat") == "CycloneDX":
                    cs = obj.get("components", [])
                    require(len(cs) <= 2000, "sbom_bound")
                    components.append({"path":n,"sha256":sha(z.read(n)),"count":len(cs),
                        "components":[{"name":str(c.get("name",""))[:120],"version":str(c.get("version",""))[:80],
                        "purl":str(c.get("purl",""))[:240]} for c in cs if c.get("name") and c.get("version")]})
            if item["name"] == "playwright" and (n.endswith("/driver/package/browsers.json") or n.endswith("/driver/package/package.json")):
                obj = unique(z.read(n))
                if n.endswith("/browsers.json"):
                    driver["browsers"]=[{k:v for k,v in x.items() if k in ("name","revision","browserVersion","installByDefault")} for x in obj.get("browsers",[])]
                else:
                    driver["package_version"]=obj.get("version")
                driver[n.rsplit("/",1)[1]+"_sha256"]=sha(z.read(n))
        return {"requires_dist":a,"release_requires_dist_match":a==b,
                "requires_python":rp,"license_files":m.get_all("License-File",[]),
                "wheel_tags":sorted(str(t) for t in wheel_tags),"tag_match":tag_match,"tag_compatible":tag_compatible,
                "sbom":components,"driver":driver}

def main():
    require(platform.system()=="Linux" and platform.machine()=="x86_64" and sys.version_info[:3]==(3,12,3), "runner_tuple")
    self_test()
    mods=parser()
    emit({"kind":"runner","python":platform.python_version(),"arch":platform.machine(),
          "libc":platform.libc_ver(),"python_sha256":sha(Path(sys.executable).resolve().read_bytes()),
          "at":datetime.datetime.now(datetime.timezone.utc).isoformat()})
    count=0
    total=0
    collected=[]
    for item in TARGET:
        name, ver, fn = item["name"],item["version"],item["filename"]
        release=unique(get("https://pypi.org/pypi/"+name+"/"+ver+"/json","pypi.org",4_000_000))
        info=release["info"]
        require(norm(info["name"])==name and info["version"]==ver,"release_identity")
        require(sha(json.dumps(info.get("requires_dist"),sort_keys=True).encode())==item["release_requirements_sha256"],"release_requirements_changed")
        matches=[x for x in release["urls"] if x["filename"]==fn]
        require(len(matches)==1,"file_missing")
        f=matches[0]
        require(not f.get("yanked") and f["packagetype"]=="bdist_wheel" and f["size"]==item["bytes"] and f["digests"]["sha256"]==item["sha256"],"file_metadata_changed")
        u=urllib.parse.urlsplit(f["url"])
        require(u.path.endswith("/"+fn) and u.netloc=="files.pythonhosted.org" and not u.query and not u.fragment,"artifact_url")
        data=get(f["url"],"files.pythonhosted.org",item["bytes"])
        require(len(data)==item["bytes"] and sha(data)==item["sha256"],"artifact_integrity")
        out=inspect(data,name,ver)
        extra=details(data,item,info,mods)
        try:
            prov=get("https://pypi.org/integrity/"+name+"/"+ver+"/"+fn+"/provenance","pypi.org",4_000_000)
            provenance={"status":"retrieved_unverified","sha256":sha(prov)}
        except urllib.error.HTTPError as ex:
            require(ex.code==404,"provenance_retrieval_error")
            provenance={"status":"404"}
        emit({"kind":"wheel",**item,**out,**extra,"provenance":provenance})
        collected.append({"name":name,"sbom":extra["sbom"],"tag_match":extra["tag_match"],"tag_compatible":extra["tag_compatible"]})
        count+=out["record_rows"]
        total+=len(data)
    emit({"kind":"summary","files":len(TARGET),"bytes":total,"record_rows":count,"executed":False,"tag_discrepancies":[x["name"] for x in collected if not x["tag_match"] or not x["tag_compatible"]]})
    advisory(collected)
# Previous eight complete receipts are reused, not downloaded again.
PRIOR = [
  {
    "name": "ast-serialize",
    "version": "0.13.1",
    "filename": "ast_serialize-0.13.1-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
    "sha256": "9f99786e0d62082a5b121b3437f3167562133711df22128de1e9886f57f0b226",
    "bytes": 1313260,
    "record_rows": 9,
    "sbom": [
      {
        "components": [
          {
            "name": "ruff_cache",
            "purl": "pkg:cargo/ruff_cache@0.0.9-ast-serialize.0.13.1?download_url=file://crates/ruff_cache",
            "version": "0.0.9-ast-serialize.0.13.1"
          },
          {
            "name": "ruff_python_ast",
            "purl": "pkg:cargo/ruff_python_ast@0.0.9-ast-serialize.0.13.1?download_url=file://crates/ruff_python_ast",
            "version": "0.0.9-ast-serialize.0.13.1"
          },
          {
            "name": "ruff_python_parser",
            "purl": "pkg:cargo/ruff_python_parser@0.0.9-ast-serialize.0.13.1?download_url=file://crates/ruff_python_parser",
            "version": "0.0.9-ast-serialize.0.13.1"
          },
          {
            "name": "ruff_python_trivia",
            "purl": "pkg:cargo/ruff_python_trivia@0.0.9-ast-serialize.0.13.1?download_url=file://crates/ruff_python_trivia",
            "version": "0.0.9-ast-serialize.0.13.1"
          },
          {
            "name": "ruff_source_file",
            "purl": "pkg:cargo/ruff_source_file@0.0.9-ast-serialize.0.13.1?download_url=file://crates/ruff_source_file",
            "version": "0.0.9-ast-serialize.0.13.1"
          },
          {
            "name": "ruff_text_size",
            "purl": "pkg:cargo/ruff_text_size@0.0.9-ast-serialize.0.13.1?download_url=file://crates/ruff_text_size",
            "version": "0.0.9-ast-serialize.0.13.1"
          },
          {
            "name": "aho-corasick",
            "purl": "pkg:cargo/aho-corasick@1.1.4",
            "version": "1.1.4"
          },
          {
            "name": "anyhow",
            "purl": "pkg:cargo/anyhow@1.0.100",
            "version": "1.0.100"
          },
          {
            "name": "arrayvec",
            "purl": "pkg:cargo/arrayvec@0.7.8",
            "version": "0.7.8"
          },
          {
            "name": "attribute-derive-macro",
            "purl": "pkg:cargo/attribute-derive-macro@0.10.5",
            "version": "0.10.5"
          },
          {
            "name": "attribute-derive",
            "purl": "pkg:cargo/attribute-derive@0.10.5",
            "version": "0.10.5"
          },
          {
            "name": "bitflags",
            "purl": "pkg:cargo/bitflags@2.10.0",
            "version": "2.10.0"
          },
          {
            "name": "block-buffer",
            "purl": "pkg:cargo/block-buffer@0.10.4",
            "version": "0.10.4"
          },
          {
            "name": "bstr",
            "purl": "pkg:cargo/bstr@1.12.1",
            "version": "1.12.1"
          },
          {
            "name": "castaway",
            "purl": "pkg:cargo/castaway@0.2.4",
            "version": "0.2.4"
          },
          {
            "name": "cfg-if",
            "purl": "pkg:cargo/cfg-if@1.0.4",
            "version": "1.0.4"
          },
          {
            "name": "char_str",
            "purl": "pkg:cargo/char_str@0.0.2",
            "version": "0.0.2"
          },
          {
            "name": "collection_literals",
            "purl": "pkg:cargo/collection_literals@1.0.3",
            "version": "1.0.3"
          },
          {
            "name": "compact_str",
            "purl": "pkg:cargo/compact_str@0.10.0",
            "version": "0.10.0"
          },
          {
            "name": "cpufeatures",
            "purl": "pkg:cargo/cpufeatures@0.2.17",
            "version": "0.2.17"
          },
          {
            "name": "crypto-common",
            "purl": "pkg:cargo/crypto-common@0.1.7",
            "version": "0.1.7"
          },
          {
            "name": "derive-where",
            "purl": "pkg:cargo/derive-where@1.6.0",
            "version": "1.6.0"
          },
          {
            "name": "digest",
            "purl": "pkg:cargo/digest@0.10.7",
            "version": "0.10.7"
          },
          {
            "name": "drop_bomb",
            "purl": "pkg:cargo/drop_bomb@0.1.5",
            "version": "0.1.5"
          },
          {
            "name": "either",
            "purl": "pkg:cargo/either@1.15.0",
            "version": "1.15.0"
          },
          {
            "name": "equivalent",
            "purl": "pkg:cargo/equivalent@1.0.2",
            "version": "1.0.2"
          },
          {
            "name": "filetime",
            "purl": "pkg:cargo/filetime@0.2.29",
            "version": "0.2.29"
          },
          {
            "name": "generic-array",
            "purl": "pkg:cargo/generic-array@0.14.7",
            "version": "0.14.7"
          },
          {
            "name": "get-size-derive2",
            "purl": "pkg:cargo/get-size-derive2@0.10.3",
            "version": "0.10.3"
          },
          {
            "name": "get-size2",
            "purl": "pkg:cargo/get-size2@0.10.3",
            "version": "0.10.3"
          },
          {
            "name": "getopts",
            "purl": "pkg:cargo/getopts@0.2.24",
            "version": "0.2.24"
          },
          {
            "name": "getrandom",
            "purl": "pkg:cargo/getrandom@0.2.17",
            "version": "0.2.17"
          },
          {
            "name": "glob",
            "purl": "pkg:cargo/glob@0.3.4",
            "version": "0.3.4"
          },
          {
            "name": "globset",
            "purl": "pkg:cargo/globset@0.4.20",
            "version": "0.4.20"
          },
          {
            "name": "hashbrown",
            "purl": "pkg:cargo/hashbrown@0.17.1",
            "version": "0.17.1"
          },
          {
            "name": "heck",
            "purl": "pkg:cargo/heck@0.5.0",
            "version": "0.5.0"
          },
          {
            "name": "indexmap",
            "purl": "pkg:cargo/indexmap@2.14.0",
            "version": "2.14.0"
          },
          {
            "name": "interpolator",
            "purl": "pkg:cargo/interpolator@0.5.0",
            "version": "0.5.0"
          },
          {
            "name": "is-macro",
            "purl": "pkg:cargo/is-macro@0.3.7",
            "version": "0.3.7"
          },
          {
            "name": "itertools",
            "purl": "pkg:cargo/itertools@0.15.0",
            "version": "0.15.0"
          },
          {
            "name": "itoa",
            "purl": "pkg:cargo/itoa@1.0.17",
            "version": "1.0.17"
          },
          {
            "name": "libc",
            "purl": "pkg:cargo/libc@0.2.189",
            "version": "0.2.189"
          },
          {
            "name": "log",
            "purl": "pkg:cargo/log@0.4.29",
            "version": "0.4.29"
          },
          {
            "name": "manyhow-macros",
            "purl": "pkg:cargo/manyhow-macros@0.11.4",
            "version": "0.11.4"
          },
          {
            "name": "manyhow",
            "purl": "pkg:cargo/manyhow@0.11.4",
            "version": "0.11.4"
          },
          {
            "name": "memchr",
            "purl": "pkg:cargo/memchr@2.7.6",
            "version": "2.7.6"
          },
          {
            "name": "once_cell",
            "purl": "pkg:cargo/once_cell@1.21.3",
            "version": "1.21.3"
          },
          {
            "name": "ordermap",
            "purl": "pkg:cargo/ordermap@1.2.0",
            "version": "1.2.0"
          },
          {
            "name": "phf",
            "purl": "pkg:cargo/phf@0.11.3",
            "version": "0.11.3"
          },
          {
            "name": "phf_codegen",
            "purl": "pkg:cargo/phf_codegen@0.11.3",
            "version": "0.11.3"
          },
          {
            "name": "phf_generator",
            "purl": "pkg:cargo/phf_generator@0.11.3",
            "version": "0.11.3"
          },
          {
            "name": "phf_shared",
            "purl": "pkg:cargo/phf_shared@0.11.3",
            "version": "0.11.3"
          },
          {
            "name": "ppv-lite86",
            "purl": "pkg:cargo/ppv-lite86@0.2.21",
            "version": "0.2.21"
          },
          {
            "name": "proc-macro-utils",
            "purl": "pkg:cargo/proc-macro-utils@0.10.0",
            "version": "0.10.0"
          },
          {
            "name": "proc-macro2",
            "purl": "pkg:cargo/proc-macro2@1.0.106",
            "version": "1.0.106"
          },
          {
            "name": "pyo3-build-config",
            "purl": "pkg:cargo/pyo3-build-config@0.29.2",
            "version": "0.29.2"
          },
          {
            "name": "pyo3-ffi",
            "purl": "pkg:cargo/pyo3-ffi@0.29.2",
            "version": "0.29.2"
          },
          {
            "name": "pyo3-macros-backend",
            "purl": "pkg:cargo/pyo3-macros-backend@0.29.2",
            "version": "0.29.2"
          },
          {
            "name": "pyo3-macros",
            "purl": "pkg:cargo/pyo3-macros@0.29.2",
            "version": "0.29.2"
          },
          {
            "name": "pyo3",
            "purl": "pkg:cargo/pyo3@0.29.2",
            "version": "0.29.2"
          },
          {
            "name": "quote-use-macros",
            "purl": "pkg:cargo/quote-use-macros@0.8.4",
            "version": "0.8.4"
          },
          {
            "name": "quote-use",
            "purl": "pkg:cargo/quote-use@0.8.4",
            "version": "0.8.4"
          },
          {
            "name": "quote",
            "purl": "pkg:cargo/quote@1.0.44",
            "version": "1.0.44"
          },
          {
            "name": "rand",
            "purl": "pkg:cargo/rand@0.8.5",
            "version": "0.8.5"
          },
          {
            "name": "rand_chacha",
            "purl": "pkg:cargo/rand_chacha@0.3.1",
            "version": "0.3.1"
          },
          {
            "name": "rand_core",
            "purl": "pkg:cargo/rand_core@0.6.4",
            "version": "0.6.4"
          },
          {
            "name": "regex-automata",
            "purl": "pkg:cargo/regex-automata@0.4.18",
            "version": "0.4.18"
          },
          {
            "name": "regex-syntax",
            "purl": "pkg:cargo/regex-syntax@0.8.11",
            "version": "0.8.11"
          },
          {
            "name": "regex",
            "purl": "pkg:cargo/regex@1.13.1",
            "version": "1.13.1"
          },
          {
            "name": "rustc-hash",
            "purl": "pkg:cargo/rustc-hash@2.1.1",
            "version": "2.1.1"
          },
          {
            "name": "rustversion",
            "purl": "pkg:cargo/rustversion@1.0.22",
            "version": "1.0.22"
          },
          {
            "name": "ryu",
            "purl": "pkg:cargo/ryu@1.0.22",
            "version": "1.0.22"
          },
          {
            "name": "seahash",
            "purl": "pkg:cargo/seahash@4.1.0",
            "version": "4.1.0"
          },
          {
            "name": "serde",
            "purl": "pkg:cargo/serde@1.0.228",
            "version": "1.0.228"
          },
          {
            "name": "serde_core",
            "purl": "pkg:cargo/serde_core@1.0.228",
            "version": "1.0.228"
          },
          {
            "name": "serde_derive",
            "purl": "pkg:cargo/serde_derive@1.0.228",
            "version": "1.0.228"
          },
          {
            "name": "sha1",
            "purl": "pkg:cargo/sha1@0.10.6",
            "version": "0.10.6"
          },
          {
            "name": "siphasher",
            "purl": "pkg:cargo/siphasher@1.0.1",
            "version": "1.0.1"
          },
          {
            "name": "smallvec",
            "purl": "pkg:cargo/smallvec@1.15.1",
            "version": "1.15.1"
          },
          {
            "name": "static_assertions",
            "purl": "pkg:cargo/static_assertions@1.1.0",
            "version": "1.1.0"
          },
          {
            "name": "syn",
            "purl": "pkg:cargo/syn@2.0.114",
            "version": "2.0.114"
          },
          {
            "name": "target-lexicon",
            "purl": "pkg:cargo/target-lexicon@0.13.5",
            "version": "0.13.5"
          },
          {
            "name": "thin-vec",
            "purl": "pkg:cargo/thin-vec@0.2.19",
            "version": "0.2.19"
          },
          {
            "name": "thiserror-impl",
            "purl": "pkg:cargo/thiserror-impl@2.0.18",
            "version": "2.0.18"
          },
          {
            "name": "thiserror",
            "purl": "pkg:cargo/thiserror@2.0.18",
            "version": "2.0.18"
          },
          {
            "name": "tinyvec",
            "purl": "pkg:cargo/tinyvec@1.10.0",
            "version": "1.10.0"
          },
          {
            "name": "tinyvec_macros",
            "purl": "pkg:cargo/tinyvec_macros@0.1.1",
            "version": "0.1.1"
          },
          {
            "name": "typenum",
            "purl": "pkg:cargo/typenum@1.19.0",
            "version": "1.19.0"
          },
          {
            "name": "unicode-ident",
            "purl": "pkg:cargo/unicode-ident@1.0.22",
            "version": "1.0.22"
          },
          {
            "name": "unicode-normalization",
            "purl": "pkg:cargo/unicode-normalization@0.1.25",
            "version": "0.1.25"
          },
          {
            "name": "unicode-width",
            "purl": "pkg:cargo/unicode-width@0.2.2",
            "version": "0.2.2"
          },
          {
            "name": "unicode_names2",
            "purl": "pkg:cargo/unicode_names2@1.3.0",
            "version": "1.3.0"
          },
          {
            "name": "unicode_names2_generator",
            "purl": "pkg:cargo/unicode_names2_generator@1.3.0",
            "version": "1.3.0"
          },
          {
            "name": "version_check",
            "purl": "pkg:cargo/version_check@0.9.5",
            "version": "0.9.5"
          },
          {
            "name": "zerocopy",
            "purl": "pkg:cargo/zerocopy@0.8.33",
            "version": "0.8.33"
          },
          {
            "name": "zmij",
            "purl": "pkg:cargo/zmij@1.0.23",
            "version": "1.0.23"
          }
        ],
        "count": 96,
        "path": "ast_serialize-0.13.1.dist-info/sboms/mypy_parser.cyclonedx.json",
        "sha256": "333cafefd36e41593b4db01d312ccd1d9d6d13840c89fce98f7b3d1bf385ce9c"
      }
    ],
    "release_requires_dist_match": true
  },
  {
    "name": "charset-normalizer",
    "version": "3.5.3",
    "filename": "charset_normalizer-3.5.3-cp312-cp312-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl",
    "sha256": "e5e4785d8a0adeadfbdf75f4efc357911842674651cbafd7e97f69b11ec3cbc6",
    "bytes": 257134,
    "record_rows": 20,
    "sbom": [],
    "release_requires_dist_match": true
  },
  {
    "name": "coverage",
    "version": "7.18.1",
    "filename": "coverage-7.18.1-cp312-cp312-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl",
    "sha256": "a7932ac79214a137152d1512cf39c428d84be0c9310bbef7a1f9e52a4a05d049",
    "bytes": 267487,
    "record_rows": 61,
    "sbom": [],
    "release_requires_dist_match": true
  },
  {
    "name": "greenlet",
    "version": "3.5.6",
    "filename": "greenlet-3.5.6-cp312-cp312-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "975736b002ed080d124cf81a79cb7e05cb26d6b3f5c7a7b651c0fcce70353aa1",
    "bytes": 621404,
    "record_rows": 98,
    "sbom": [],
    "release_requires_dist_match": true
  },
  {
    "name": "librt",
    "version": "0.17.0",
    "filename": "librt-0.17.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "afa8a6a1916f155e6f35c48d6cb547849af79e07060e36b6aaec1d1c63dc3c7e",
    "bytes": 623563,
    "record_rows": 20,
    "sbom": [],
    "release_requires_dist_match": true
  },
  {
    "name": "markupsafe",
    "version": "3.0.4",
    "filename": "markupsafe-3.0.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "8e124f974786f831d6043728e38296969d3579db8896fe004682f5758e613581",
    "bytes": 22985,
    "record_rows": 10,
    "sbom": [],
    "release_requires_dist_match": true
  },
  {
    "name": "msgpack",
    "version": "1.2.4",
    "filename": "msgpack-1.2.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "c4d5bbdbea8f5669b3a734d6c226772804fb120848f99cbe63a0ddee63b049c9",
    "bytes": 475652,
    "record_rows": 9,
    "sbom": [],
    "release_requires_dist_match": true
  },
  {
    "name": "mypy",
    "version": "2.5.0",
    "filename": "mypy-2.5.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "6fdf0e5acf0a639c394e3bed30cf3993ad9fe005f4a054038f338ec7f24e6754",
    "bytes": 15423171,
    "record_rows": 1481,
    "sbom": [],
    "release_requires_dist_match": true
  }
]
PYPI = [
  {
    "name": "annotated-doc",
    "version": "0.0.7",
    "ecosystem": "PyPI"
  },
  {
    "name": "annotated-types",
    "version": "0.9.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "anyio",
    "version": "4.17.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "ast-serialize",
    "version": "0.13.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "attrs",
    "version": "26.1.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "boolean-py",
    "version": "5.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "cachecontrol",
    "version": "0.15.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "certifi",
    "version": "2026.11.20",
    "ecosystem": "PyPI"
  },
  {
    "name": "cffi",
    "version": "2.1.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "charset-normalizer",
    "version": "3.5.3",
    "ecosystem": "PyPI"
  },
  {
    "name": "click",
    "version": "8.5.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "coverage",
    "version": "7.18.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "cryptography",
    "version": "51.0.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "cyclonedx-python-lib",
    "version": "11.14.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "defusedxml",
    "version": "0.7.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "filelock",
    "version": "4.7.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "greenlet",
    "version": "3.5.6",
    "ecosystem": "PyPI"
  },
  {
    "name": "h11",
    "version": "0.16.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "hatchling",
    "version": "1.33.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "httpcore",
    "version": "1.0.9",
    "ecosystem": "PyPI"
  },
  {
    "name": "httpcore2",
    "version": "2.18.4",
    "ecosystem": "PyPI"
  },
  {
    "name": "httpx",
    "version": "0.29.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "httpx2",
    "version": "2.18.4",
    "ecosystem": "PyPI"
  },
  {
    "name": "idna",
    "version": "3.22",
    "ecosystem": "PyPI"
  },
  {
    "name": "iniconfig",
    "version": "2.3.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "jinja2",
    "version": "3.1.6",
    "ecosystem": "PyPI"
  },
  {
    "name": "jsonschema",
    "version": "4.26.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "jsonschema-specifications",
    "version": "2025.9.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "librt",
    "version": "0.17.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "license-expression",
    "version": "30.4.4",
    "ecosystem": "PyPI"
  },
  {
    "name": "markdown-it-py",
    "version": "4.4.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "markupsafe",
    "version": "3.0.4",
    "ecosystem": "PyPI"
  },
  {
    "name": "mcp",
    "version": "2.4.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "mcp-types",
    "version": "2.4.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "mdurl",
    "version": "0.1.2",
    "ecosystem": "PyPI"
  },
  {
    "name": "msgpack",
    "version": "1.2.4",
    "ecosystem": "PyPI"
  },
  {
    "name": "mypy",
    "version": "2.5.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "mypy-extensions",
    "version": "1.2.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "opentelemetry-api",
    "version": "1.46.2",
    "ecosystem": "PyPI"
  },
  {
    "name": "packageurl-python",
    "version": "0.17.6",
    "ecosystem": "PyPI"
  },
  {
    "name": "packaging",
    "version": "26.4",
    "ecosystem": "PyPI"
  },
  {
    "name": "pathspec",
    "version": "1.1.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "pip",
    "version": "26.3.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "pip-api",
    "version": "0.0.35",
    "ecosystem": "PyPI"
  },
  {
    "name": "pip-audit",
    "version": "2.10.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "pip-requirements-parser",
    "version": "32.0.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "platformdirs",
    "version": "4.16.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "playwright",
    "version": "1.66.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "pluggy",
    "version": "1.7.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "py-serializable",
    "version": "2.2.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "pycparser",
    "version": "3.12",
    "ecosystem": "PyPI"
  },
  {
    "name": "pydantic",
    "version": "2.14.4",
    "ecosystem": "PyPI"
  },
  {
    "name": "pydantic-core",
    "version": "2.50.5",
    "ecosystem": "PyPI"
  },
  {
    "name": "pygments",
    "version": "2.21.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "pyjwt",
    "version": "2.15.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "pyparsing",
    "version": "3.3.4",
    "ecosystem": "PyPI"
  },
  {
    "name": "pytest",
    "version": "9.2.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "pytest-socket",
    "version": "0.8.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "python-debian",
    "version": "1.2.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "python-magic",
    "version": "0.4.27",
    "ecosystem": "PyPI"
  },
  {
    "name": "python-multipart",
    "version": "0.0.37",
    "ecosystem": "PyPI"
  },
  {
    "name": "referencing",
    "version": "0.37.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "requests",
    "version": "2.34.2",
    "ecosystem": "PyPI"
  },
  {
    "name": "reuse",
    "version": "6.3.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "rich",
    "version": "15.0.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "rpds-py",
    "version": "2026.12.2",
    "ecosystem": "PyPI"
  },
  {
    "name": "ruamel-yaml",
    "version": "0.19.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "ruff",
    "version": "0.17.8",
    "ecosystem": "PyPI"
  },
  {
    "name": "shellingham",
    "version": "1.5.4",
    "ecosystem": "PyPI"
  },
  {
    "name": "sortedcontainers",
    "version": "2.4.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "sse-starlette",
    "version": "5.0.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "starlette",
    "version": "1.11.2",
    "ecosystem": "PyPI"
  },
  {
    "name": "tomli",
    "version": "2.5.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "tomli-w",
    "version": "1.2.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "tomlkit",
    "version": "0.15.3",
    "ecosystem": "PyPI"
  },
  {
    "name": "trove-classifiers",
    "version": "2026.9.21.13",
    "ecosystem": "PyPI"
  },
  {
    "name": "truststore",
    "version": "0.10.5",
    "ecosystem": "PyPI"
  },
  {
    "name": "typer",
    "version": "0.35.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "typing-extensions",
    "version": "4.16.0",
    "ecosystem": "PyPI"
  },
  {
    "name": "typing-inspection",
    "version": "0.4.5",
    "ecosystem": "PyPI"
  },
  {
    "name": "urllib3",
    "version": "2.8.1",
    "ecosystem": "PyPI"
  },
  {
    "name": "uvicorn",
    "version": "0.58.0",
    "ecosystem": "PyPI"
  }
]
def advisory(collected):
    # Only public registry package identities; exclude private/local workspace purls.
    registry = {}
    for w in PRIOR + collected:
        for sbom in w["sbom"]:
            for c in sbom["components"]:
                name, ver = c["name"], c["version"]
                if c["purl"] != "pkg:cargo/"+name+"@"+ver:
                    continue
                require(re.fullmatch(r"[a-zA-Z0-9_-]{1,120}",name) and re.fullmatch(r"[a-zA-Z0-9.+-]{1,80}",ver),"registry_identity")
                registry.setdefault((name,ver),set()).add(w["name"])
    # Known component pairs are from exact prior pydantic-core Linux SBOM.
    registry.setdefault(("serde_json","1.0.151"),set()).add("pydantic-core")
    registry.setdefault(("url","2.5.8"),set()).add("pydantic-core")
    require(len(registry)<=600,"component_query_bound")
    targets=[(x["ecosystem"],x["name"],x["version"]) for x in PYPI]+[("crates.io",n,v) for n,v in sorted(registry)]
    for start in range(0,len(targets),100):
        batch=targets[start:start+100]
        query={"queries":[{"package":{"ecosystem":eco,"name":n},"version":v} for eco,n,v in batch]}
        payload=json.dumps(query,separators=(",",":")).encode()
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        url="https://api.osv.dev/v1/querybatch"
        with opener.open(urllib.request.Request(url,data=payload,headers={"Content-Type":"application/json","Accept-Encoding":"identity","User-Agent":"bounded-packaging-evidence/1"}),timeout=30) as resp:
            require(resp.status==200 and resp.geturl()==url and resp.headers.get("Content-Encoding","identity")=="identity","advisory_response")
            raw=resp.read(4_000_001)
            require(len(raw)<=4_000_000,"advisory_bound")
        result=unique(raw)["results"]
        require(len(result)==len(batch),"advisory_count")
        findings=[]
        for (eco,n,v),res in zip(batch,result):
            if res.get("next_page_token"):
                raise CheckError("incomplete_advisory_page")
            if res.get("vulns"):
                ids=[x["id"] for x in res["vulns"]]
                require(all(re.fullmatch(r"[A-Za-z0-9_.-]{1,128}",i) for i in ids),"advisory_id")
                findings.append({"ecosystem":eco,"name":n,"version":v,"ids":ids,"parents":sorted(registry.get((n,v),[])) if eco=="crates.io" else []})
        emit({"kind":"advisory_batch","start":start,"identities":len(batch),"request_sha256":sha(payload),"response_sha256":sha(raw),"findings":findings})
    emit({"kind":"advisory_summary","pypi":len(PYPI),"cargo":len(registry),"total":len(targets),"scope":"current OSV name/version query only, not pip-audit or native clearance"})
if __name__=="__main__":
    main()
