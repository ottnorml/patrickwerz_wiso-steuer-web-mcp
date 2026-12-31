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
    "filename": "ast_serialize-0.13.1-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
    "sha256": "9f99786e0d62082a5b121b3437f3167562133711df22128de1e9886f57f0b226",
    "bytes": 1313260,
    "name": "ast-serialize",
    "version": "0.13.1",
    "release_requirements_sha256": "74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b"
  },
  {
    "filename": "charset_normalizer-3.5.3-cp312-cp312-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl",
    "sha256": "e5e4785d8a0adeadfbdf75f4efc357911842674651cbafd7e97f69b11ec3cbc6",
    "bytes": 257134,
    "name": "charset-normalizer",
    "version": "3.5.3",
    "release_requirements_sha256": "74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b"
  },
  {
    "filename": "coverage-7.18.1-cp312-cp312-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl",
    "sha256": "a7932ac79214a137152d1512cf39c428d84be0c9310bbef7a1f9e52a4a05d049",
    "bytes": 267487,
    "name": "coverage",
    "version": "7.18.1",
    "release_requirements_sha256": "74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b"
  },
  {
    "filename": "greenlet-3.5.6-cp312-cp312-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "975736b002ed080d124cf81a79cb7e05cb26d6b3f5c7a7b651c0fcce70353aa1",
    "bytes": 621404,
    "name": "greenlet",
    "version": "3.5.6",
    "release_requirements_sha256": "6aadce5678de206baa11722d036f52d4dbf0e048c1255bea7ee7926e1c8fc1f5"
  },
  {
    "filename": "librt-0.17.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "afa8a6a1916f155e6f35c48d6cb547849af79e07060e36b6aaec1d1c63dc3c7e",
    "bytes": 623563,
    "name": "librt",
    "version": "0.17.0",
    "release_requirements_sha256": "497ccf78f364af9bb99996842a0eb0b209bad26be6eff3bb1e8fa78943eedc54"
  },
  {
    "filename": "markupsafe-3.0.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "8e124f974786f831d6043728e38296969d3579db8896fe004682f5758e613581",
    "bytes": 22985,
    "name": "markupsafe",
    "version": "3.0.4",
    "release_requirements_sha256": "74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b"
  },
  {
    "filename": "msgpack-1.2.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "c4d5bbdbea8f5669b3a734d6c226772804fb120848f99cbe63a0ddee63b049c9",
    "bytes": 475652,
    "name": "msgpack",
    "version": "1.2.4",
    "release_requirements_sha256": "74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b"
  },
  {
    "filename": "mypy-2.5.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "sha256": "6fdf0e5acf0a639c394e3bed30cf3993ad9fe005f4a054038f338ec7f24e6754",
    "bytes": 15423171,
    "name": "mypy",
    "version": "2.5.0",
    "release_requirements_sha256": "13c5e6fd9ea73ef813e785cca30f221f7cd5fa00e2aa87c706975b250c71c323"
  },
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
        require(filename_tags == wheel_tags and bool(wheel_tags & set(tags.sys_tags())), "wheel_tag_mismatch")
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
                "wheel_tags":sorted(str(t) for t in wheel_tags),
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
        count+=out["record_rows"]
        total+=len(data)
    emit({"kind":"summary","files":len(TARGET),"bytes":total,"record_rows":count,"executed":False})
if __name__=="__main__":
    main()
