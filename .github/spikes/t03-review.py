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

def version_data(z,path,version):
    data=z.read(path);require(len(data)<=20000,"version_bound")
    tree=ast.parse(data,filename="<generated-version>")
    # Report literal declarations and syntax only. Never evaluate module code.
    values={}
    for n in tree.body:
        if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,(str,int,type(None))):
            for target in n.targets:
                if isinstance(target,ast.Name):values[target.id]=n.value.value
        elif isinstance(n,ast.AnnAssign) and isinstance(n.target,ast.Name) and isinstance(n.value,ast.Constant):
            values[n.target.id]=n.value.value
    calls=sum(isinstance(n,ast.Call) for n in ast.walk(tree))
    imports=[a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names]
    imports.extend(n.module or "" for n in ast.walk(tree) if isinstance(n,ast.ImportFrom))
    require(any(k in ("version","__version__") and v==version for k,v in values.items()),"version_literal_mismatch")
    require(calls==0 and set(imports)<={"typing","__future__"},"version_generated_shape")
    return {"path":path,"sha256":sha(data),"size":len(data),"version_literal":version,
            "call_nodes":calls,"imports":imports,"top_level_types":[type(n).__name__ for n in tree.body]}

def osv(candidates):
    host="api.osv.dev"; url="https://"+host+"/v1/querybatch"
    require(0<len(candidates)<=250 and len({(c["name"],c["version"]) for c in candidates})==len(candidates),"rust_scope")
    body=json.dumps({"queries":[{"package":{"ecosystem":"crates.io","name":c["name"]},"version":c["version"]} for c in candidates]}).encode()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    with opener.open(urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","User-Agent":"bounded-packaging-evidence/4","Accept-Encoding":"identity"}),timeout=45) as resp:
        require(resp.status==200 and resp.geturl()==url and resp.headers.get("Content-Encoding","identity")=="identity","osv_response")
        raw=resp.read(4_000_001);require(len(raw)<=4_000_000,"osv_bound")
    rows=unique_json(raw)["results"]
    require(len(rows)==len(candidates) and all(not x.get("next_page_token") for x in rows),"osv_coverage")
    emit({"rust_osv":{"response_sha256":sha(raw),"count":len(rows),
         "results":[{"name":w["name"],"version":w["version"],"source_locks":w["source_locks"],
                     "ids":[v["id"] for v in x.get("vulns",[])]} for w,x in zip(candidates,rows)],
         "scope":"registry identities from source Cargo.lock; actual binary linkage not established"}})

def main():
    raw=Path(sys.argv[1]).read_bytes();require(len(raw)<=100000,"manifest_bound")
    cfg=unique_json(raw);require(len(cfg["wheels"])==3,"wheel_count")
    emit({"input_sha256":sha(raw),"python":platform.python_version(),"platform":platform.platform(),
          "python_sha256":sha(Path(sys.executable).read_bytes())})
    errors=[]
    for w in cfg["wheels"]:
        try:
            with exact_wheel(w) as z:
                if w["name"] in cfg["version_paths"]:
                    emit({"version_file":{"name":w["name"],**version_data(z,cfg["version_paths"][w["name"]],w["version"])}})
                else:
                    names=[p for p in z.namelist() if ".dist-info/" in p and
                           ("sbom" in p.lower() or p.lower().endswith((".cdx.json",".spdx.json")))]
                    emit({"rfc3161_sbom_candidates":[{"path":p,"sha256":sha(z.read(p))} for p in names]})
        except Exception as e:
            errors.append(w["name"]);emit({"error":w["name"],"code":str(e) if isinstance(e,CheckError) else type(e).__name__})
    try:osv(cfg["rust_candidates"])
    except Exception as e:
        errors.append("rust_osv");emit({"error":"rust_osv","code":str(e) if isinstance(e,CheckError) else type(e).__name__})
    emit({"summary":{"errors":errors,"resolution_gate":"open","verifier_execution":False}})
    return int(bool(errors))

if __name__=="__main__":
    try:sys.exit(main())
    except Exception as e:
        print("collector_failed: "+(str(e) if isinstance(e,CheckError) else type(e).__name__),flush=True)
        sys.exit(1)
