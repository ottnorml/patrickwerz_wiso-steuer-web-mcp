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




import ast

def unique_json(raw):
    def pairs(xs):
        obj={}
        for k,v in xs:
            require(k not in obj,"duplicate_json")
            obj[k]=v
        return obj
    return json.loads(raw,object_pairs_hook=pairs)

def exact_wheel(w):
    name,v,f=w["name"],w["version"],w["file"]
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]*",name) and re.fullmatch(r"[0-9][a-zA-Z0-9.]*",v)
            and re.fullmatch(r"[a-zA-Z0-9_.-]+\.whl",f),"manifest_identity")
    release=unique_json(get(f"https://pypi.org/pypi/{name}/{v}/json","pypi.org",8_000_000))
    matches=[x for x in release["urls"] if x["filename"]==f]
    require(len(matches)==1,"release_file")
    sel=matches[0]
    require(sel["digests"]["sha256"]==w["sha256"] and sel["size"]==w["size"] and sel["yanked"] is False,"selected_changed")
    url=sel["url"]
    require(urllib.parse.urlsplit(url).path.startswith("/packages/") and
            urllib.parse.urlsplit(url).path.rsplit("/",1)[-1]==f,"wheel_path")
    data=get(url,"files.pythonhosted.org",w["size"])
    require(len(data)==w["size"] and sha(data)==w["sha256"],"wheel_hash")
    return zipfile.ZipFile(io.BytesIO(data))

def main():
    raw=Path(sys.argv[1]).read_bytes();require(len(raw)<=100000,"manifest_bound")
    cfg=unique_json(raw);w=cfg["wheel"];require(w["name"]=="rfc3161-client","scope")
    with exact_wheel(w) as z:
        path=cfg["sbom"]["path"]
        require(path=="rfc3161_client-1.0.9.dist-info/sboms/rfc3161-client.cyclonedx.json","sbom_path")
        data=z.read(path);require(len(data)<=2000000 and sha(data)==cfg["sbom"]["sha256"],"sbom_digest")
        obj=unique_json(data);require(obj.get("bomFormat")=="CycloneDX","sbom_format")
        comps=obj.get("components",[]);require(0<len(comps)<=2000,"sbom_count")
        lock={(x["name"],x["version"]) for x in cfg["source_lock"]["packages"]}
        comp={(x["name"],x["version"]) for x in comps if x.get("purl","").startswith("pkg:cargo/")}
        other=[{k:x[k] for k in ("name","version","purl","licenses") if k in x} for x in comps if not x.get("purl","").startswith("pkg:cargo/")]
        affected=[{"name":x["name"],"version":x["version"],"ids":x["ids"],"present_in_sbom":(x["name"],x["version"]) in comp} for x in cfg["expected_affected"]]
        emit({"input_sha256":sha(raw),"python":platform.python_version(),"python_sha256":sha(Path(sys.executable).read_bytes())})
        emit({"rfc3161_sbom":{"sha256":sha(data),"components":len(comps),"cargo_components":len(comp),
              "metadata_component":{k:obj.get("metadata",{}).get("component",{}).get(k) for k in ("name","version","purl")},
              "lock_only":[list(x) for x in sorted(lock-comp)],"sbom_only":[list(x) for x in sorted(comp-lock)],
              "other_components":other,"missing_license_fields":[x["name"] for x in comps if not x.get("licenses")],
              "affected":affected,"native_build_authenticated":False}})
    emit({"summary":{"resolution_gate":"open","verifier_execution":False}})
    return 0
if __name__=="__main__":
    try:sys.exit(main())
    except Exception as e:
        print("collector_failed: "+(str(e) if isinstance(e,CheckError) else type(e).__name__),flush=True)
        sys.exit(1)
