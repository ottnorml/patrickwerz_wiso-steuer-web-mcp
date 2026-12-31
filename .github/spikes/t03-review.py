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



# Additional checks on exactly the earlier selected 29 wheel bytes:
# no extraction, package imports, installations, execution or TUF verification.
import ast
import struct
import tomllib
from collections import Counter

def unique_json(raw):
    def pairs(xs):
        obj={}
        for k,v in xs:
            require(k not in obj,"duplicate_json")
            obj[k]=v
        return obj
    return json.loads(raw,object_pairs_hook=pairs)

def source_archive(repo,commit):
    require(re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+",repo)
            and re.fullmatch(r"[a-f0-9]{40}",commit),"source_identity")
    raw=get("https://codeload.github.com/"+repo+"/zip/"+commit,"codeload.github.com",80_000_000)
    z=zipfile.ZipFile(io.BytesIO(raw))
    infos=z.infolist()
    require(len(infos)<=60000 and sum(i.file_size for i in infos)<=350_000_000,"source_bound")
    names={}; skipped=[]
    seen=set()
    for i in infos:
        # Source ZIPs can contain legitimate repository symlinks. Never extract
        # or dereference them. Validate the path and exclude the member.
        p=i.filename.split("/",1)
        require(i.filename not in seen,"source_duplicate")
        seen.add(i.filename)
        if stat.S_IFMT(i.external_attr >> 16)==stat.S_IFLNK:
            require(i.orig_filename==i.filename and len(i.filename)<=512
                    and not i.filename.startswith("/") and "\\" not in i.filename
                    and ":" not in i.filename and all(x not in ("",".","..") for x in i.filename.split("/"))
                    and all(32<=ord(c)<127 for c in i.filename),"source_symlink_path")
            require(len(p)==2,"source_symlink_shape")
            skipped.append(p[1]);continue
        safe_member(i)
        if i.is_dir():
            continue
        require(len(p)==2 and p[1] not in names,"source_member")
        names[p[1]]=i.filename
    return z,names,sha(raw),skipped

def text_license(b):
    # Heuristic label, never a license clearance; keep exact digests.
    s=b[:200000].decode("utf-8","replace").lower()
    if "creative commons legal code" in s and "cc0 1.0" in s: return "CC0-1.0 text"
    if "this is free and unencumbered software" in s: return "Unlicense text"
    if "apache license" in s and "terms and conditions for use" in s: return "Apache-2.0 full-text candidate"
    if "licensed under the apache license" in s: return "Apache-2.0 notice"
    if "mozilla public license" in s: return "MPL text or notice"
    if "permission is hereby granted, free of charge" in s: return "MIT-style text"
    if "isc license" in s: return "ISC text"
    if "redistribution and use in source and binary forms" in s: return "BSD-style text"
    if "python software foundation" in s: return "PSF text or notice"
    return "unclassified"

CAPS={
    "network":("socket","ssl","urllib","http","requests","httpx","dns","aiohttp","ftplib"),
    "process":("subprocess","multiprocessing","pty","pexpect"),
    "dynamic":("importlib","ctypes","cffi","pickle","marshal","runpy"),
    "credential":("keyring","getpass","boto3","botocore","azure","google.auth","id"),
}
def classify(name):
    for category,prefixes in CAPS.items():
        if any(name==x or name.startswith(x+".") for x in prefixes): yield category

def capability(path,data):
    if not path.endswith(".py"): return {},False
    require(len(data)<=5_000_000,"python_source_bound")
    try:
        tree=ast.parse(data,filename="<wheel-member>")
    except (SyntaxError,ValueError,RecursionError):
        return {},True
    imports={}
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            for a in node.names: imports[a.asname or a.name.split(".")[0]]=a.name
        elif isinstance(node,ast.ImportFrom) and node.level==0 and node.module:
            for a in node.names: imports[a.asname or a.name]=node.module+"."+a.name
    counts=Counter()
    for name in imports.values():
        for cat in classify(name): counts[cat+"_import"]+=1
    def dotted(x):
        if isinstance(x,ast.Name): return imports.get(x.id,x.id)
        if isinstance(x,ast.Attribute):
            base=dotted(x.value)
            return base+"."+x.attr if base else ""
        return ""
    for node in ast.walk(tree):
        if isinstance(node,ast.Call):
            name=dotted(node.func)
            for cat in classify(name): counts[cat+"_call"]+=1
            if name in {"eval","exec","compile","__import__","os.system","os.popen","os.fork","os.execv","os.execve","os.spawnv","os.spawnve"}:
                counts["explicit_dynamic_or_process_call"]+=1
            if name.startswith(("os.environ.","os.getenv","os.open","pathlib.Path.")) or name in {"open","os.environ"}:
                counts["environment_or_file_call"]+=1
    return dict(counts),False

def elf_info(data):
    require(data[:6]==b"\x7fELF\x02\x01" and len(data)>=64,"elf_format")
    h=struct.unpack_from("<16sHHIQQQIHHHHHH",data)
    require(h[2]==62,"elf_machine")
    phoff,phsize,phnum=h[5],h[9],h[10]
    require(phsize==56 and 0<phnum<=256 and phoff+phsize*phnum<=len(data),"elf_ph")
    segments=[struct.unpack_from("<IIQQQQQQ",data,phoff+i*phsize) for i in range(phnum)]
    dynamic=[p for p in segments if p[0]==2]
    require(len(dynamic)==1,"elf_dynamic")
    p=dynamic[0];off,n=p[2],p[5]
    require(n%16==0 and n<=1_000_000 and off+n<=len(data),"elf_dynamic_bound")
    items=[]
    for i in range(off,off+n,16):
        tag,val=struct.unpack_from("<qQ",data,i)
        if tag==0:break
        items.append((tag,val))
    ptr=[v for t,v in items if t==5];length=[v for t,v in items if t==10]
    require(len(ptr)==len(length)==1 and length[0]<=10_000_000,"elf_strtab")
    table=[]
    for p in segments:
        if p[0]==1 and p[3]<=ptr[0] and ptr[0]+length[0]<=p[3]+p[5]:
            start=p[2]+ptr[0]-p[3]
            require(start+length[0]<=len(data),"elf_strtab_bound")
            table.append(data[start:start+length[0]])
    require(len(table)==1,"elf_strtab_mapping")
    strings=table[0]
    def string(i):
        require(i<len(strings),"elf_string")
        v=strings[i:].split(b"\0",1)[0]
        require(len(v)<=1024,"elf_string_bound")
        return v.decode("ascii","backslashreplace")
    needed=[string(v) for t,v in items if t==1]
    paths=[string(v) for t,v in items if t in (15,29)]
    hints=sorted({m.decode("ascii") for m in re.findall(rb"OpenSSL [0-9]+\.[0-9]+\.[0-9]+[a-z]?(?:[-+][A-Za-z0-9.]+)?",data)})[:20]
    return {"dt_needed":needed,"rpath_runpath":paths,"openssl_string_hints":hints,
            "static_linkage_not_established":True}

def cargo_inventory(z,names):
    out=[]
    for p in ("Cargo.lock","pydantic-core/Cargo.lock","src/rust/Cargo.lock"):
        if p not in names:continue
        raw=z.read(names[p]);require(len(raw)<=4_000_000,"cargo_bound")
        obj=tomllib.loads(raw.decode("utf-8"));packages=obj.get("package",[])
        require(len(packages)<=2000,"cargo_count")
        entries=[{k:x[k] for k in ("name","version","source","checksum") if k in x} for x in packages]
        out.append({"path":p,"sha256":sha(raw),"package_count":len(entries),"packages":entries})
    return out

def compare(wheel,z,names,prefixes):
    count=0;matched=0;missing=[];different=[];ambiguous=[]
    for p in sorted(wheel):
        if ".dist-info/" in p or ".data/" in p or p.endswith((".so",".pyd",".dll",".dylib")):continue
        # Include package data, not just Python source. Exact paths only.
        count+=1
        candidates=list(dict.fromkeys((prefix+"/"+p if prefix else p) for prefix in prefixes))
        found=[c for c in candidates if c in names]
        if len(found)>1:
            ambiguous.append(p);continue
        if not found:missing.append(p);continue
        info=z.getinfo(names[found[0]])
        require(info.file_size<=25_000_000,"source_file_bound")
        if sha(z.read(info))==wheel[p]:matched+=1
        else:different.append(p)
    return {"package_members":count,"matched":matched,"missing":missing,"different":different,"ambiguous":ambiguous}

def inspect_wheel(w):
    name,v,f=w["name"],w["version"],w["file"]
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]*",name) and re.fullmatch(r"[0-9][a-zA-Z0-9.]*",v)
            and re.fullmatch(r"[a-zA-Z0-9_.-]+\.whl",f),"manifest_identity")
    release=unique_json(get(f"https://pypi.org/pypi/{name}/{v}/json","pypi.org",8_000_000))
    matches=[x for x in release["urls"] if x["filename"]==f]
    require(len(matches)==1,"release_file")
    sel=matches[0]
    require(sel["digests"]["sha256"]==w["sha256"] and sel["size"]==w["size"] and sel["yanked"] is False,"selected_changed")
    url=sel["url"]
    require(urllib.parse.urlsplit(url).path.startswith("/packages/")
            and urllib.parse.urlsplit(url).path.rsplit("/",1)[-1]==f,"wheel_path")
    data=get(url,"files.pythonhosted.org",w["size"])
    require(len(data)==w["size"] and sha(data)==w["sha256"],"wheel_hash")
    caps=Counter();flagged=[];parse_errors=[];notices=[];native=[];hashes={};pycount=0;sboms=[]
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos=archive.infolist()
        require(len(infos)<=25000 and sum(i.file_size for i in infos)<=400_000_000,"archive_bound")
        for i in infos:safe_member(i)
        require(len({i.filename for i in infos})==len(infos),"duplicate_member")
        for i in infos:
            if i.is_dir():continue
            p=i.filename; b=archive.read(i); hashes[p]=sha(b)
            if p.endswith(".py"):
                pycount+=1
                c,error=capability(p,b)
                caps.update(c)
                if c:flagged.append({"path":p,"counts":c})
                if error:parse_errors.append(p)
            base=p.rsplit("/",1)[-1].lower()
            if re.search(r"licen[cs]e|copying|notice|copyright|authors",base) or "licenses" in p.lower().split("/"):
                notices.append({"path":p,"sha256":sha(b),"label":text_license(b)})
            if ".dist-info/" in p and ("sbom" in p.lower() or p.lower().endswith((".cdx.json",".spdx.json"))):
                record={"path":p,"sha256":sha(b),"size":len(b)}
                if p.endswith(".json") and len(b)<=2_000_000:
                    obj=unique_json(b)
                    record["format"]=obj.get("bomFormat",obj.get("spdxVersion"))
                    components=obj.get("components",obj.get("packages",[]))
                    require(len(components)<=2000,"sbom_component_bound")
                    record["components"]=[{k:c[k] for k in ("name","version","versionInfo","purl","licenses","licenseDeclared") if k in c} for c in components]
                sboms.append(record)
            if b.startswith(b"\x7fELF"):
                native.append({"path":p,"sha256":sha(b),"elf":elf_info(b)})
            elif base.endswith((".so",".dll",".dylib",".pyd",".exe")) or i.external_attr>>16&0o111:
                native.append({"path":p,"sha256":sha(b),"kind":"other executable candidate"})
        m=[p for p in hashes if p.endswith(".dist-info/METADATA")]
        require(len(m)==1 and hashes[m[0]]==w["metadata_sha256"],"metadata_changed")
        parsed=BytesParser().parsebytes(archive.read(m[0]))
        license_meta={"expression":parsed.get("License-Expression"),"license":parsed.get("License"),
                      "classifiers":[x for x in parsed.get_all("Classifier",[]) if x.startswith("License ::")]}
        if license_meta["license"] and len(license_meta["license"])>240:
            license_meta["license"]="long value (not emitted)"
    out={"name":name,"file":f,"sha256":w["sha256"],"python_files":pycount,
         "capability_counts":dict(caps),"flagged_modules":flagged,"parse_errors":parse_errors,
         "license_metadata":license_meta,"notices":notices,"native":native,"sbom_candidates":sboms}
    if w["source"]:
        repo,commit,prefixes,do_compare=w["source"]
        out["source"]={"repo":repo,"commit":commit,"comparison":"not_requested_in_this_run"}
        if do_compare:
            try:
                z,names,digest,skipped=source_archive(repo,commit)
                try:
                    source_notices={}
                    for p in names:
                        if "/" not in p or p.startswith("pydantic-core/") and p.count("/")==1:
                            if re.search(r"licen[cs]e|copying|notice|copyright|authors",p.rsplit("/",1)[-1],re.I):
                                info=z.getinfo(names[p])
                                if info.file_size<=200000:
                                    source_notices[p]=sha(z.read(info))
                    license_matches=[{"wheel_path":n["path"],"source_paths":[p for p,d in source_notices.items() if d==n["sha256"]]} for n in notices]
                    out["source"].update({"archive_sha256":digest,"comparison":compare(hashes,z,names,prefixes),
                                           "skipped_source_symlinks":skipped,"license_matches":license_matches,
                                           "cargo_locks":cargo_inventory(z,names)})
                finally:z.close()
            except Exception as e:
                out["source"]["comparison"]="blocked:"+ (str(e) if isinstance(e,CheckError) else type(e).__name__)
    else:out["source"]={"comparison":"source_revision_unresolved"}
    return out

def trust_check(cfg):
    root=cfg["root_signing"]
    out=[]
    for path,digest in root["paths"].items():
        require(path in ("metadata/root.json","targets/trusted_root.json","targets/signing_config.v0.2.json"),"root_path")
        raw=get("https://raw.githubusercontent.com/"+root["repo"]+"/"+root["commit"]+"/"+path,
                "raw.githubusercontent.com",200000)
        require(sha(raw)==digest,"root_signing_bytes")
        obj=unique_json(raw)
        out.append({"path":path,"sha256":sha(raw),"bytes":len(raw),"version":obj.get("signed",{}).get("version")})
    emit({"root_signing":{"commit":root["commit"],"matches":out,"authenticated":False}})

def osv(wheels):
    host="api.osv.dev"; url="https://"+host+"/v1/querybatch"
    body=json.dumps({"queries":[{"package":{"ecosystem":"PyPI","name":w["name"]},"version":w["version"]} for w in wheels]}).encode()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    with opener.open(urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","User-Agent":"bounded-packaging-evidence/3","Accept-Encoding":"identity"}),timeout=30) as resp:
        require(resp.status==200 and resp.geturl()==url and resp.headers.get("Content-Encoding","identity")=="identity","osv_response")
        raw=resp.read(4_000_001)
        require(len(raw)<=4_000_000,"osv_bound")
    rows=unique_json(raw)["results"]
    require(len(rows)==len(wheels) and all(not x.get("next_page_token") for x in rows),"osv_coverage")
    emit({"osv":{"response_sha256":sha(raw),"results":[{"name":w["name"],"version":w["version"],
        "ids":[v["id"] for v in x.get("vulns",[])]} for w,x in zip(wheels,rows)],
        "query_scope":"29 verifier PyPI identities only"}})


def history_check(cfg):
    root=cfg["root_signing"]
    prev=None; records=[]
    for v in range(1,17):
        path="metadata/root.json" if v==16 else f"metadata/root_history/{v}.root.json"
        raw=get("https://raw.githubusercontent.com/"+root["repo"]+"/"+root["commit"]+"/"+path,
                "raw.githubusercontent.com",200000)
        obj=unique_json(raw); s=obj["signed"]; require(s["_type"]=="root" and s["version"]==v,"root_version")
        ids=[x["keyid"] for x in obj["signatures"]]
        require(len(set(ids))==len(ids),"root_duplicate_signature")
        role=s["roles"]["root"]
        keyids=role["keyids"]; threshold=role["threshold"]
        require(isinstance(threshold,int) and 0<threshold<=len(set(keyids)) and
                all(k in s["keys"] for k in keyids),"root_threshold")
        require(len(set(ids)&set(keyids))>=threshold,"new_root_signature_presence")
        prev_count=None
        if prev is not None:
            prev_count=len(set(ids)&set(prev["keyids"]))
            require(prev_count>=prev["threshold"],"previous_root_signature_presence")
        if v==1:
            blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            require(blob==root["root1_git_blob"],"root1_blob")
        if v==10:require(sha(raw)==root["bootstrap_v10_sha256"],"external_root10_pin")
        if v==16:require(sha(raw)==root["paths"]["metadata/root.json"],"root16_pin")
        records.append({"version":v,"sha256":sha(raw),"bytes":len(raw),"expires":s["expires"],
                        "threshold":threshold,"keyids":keyids,"signature_keyids":ids,
                        "previous_role_signature_count":prev_count,
                        "key_schemes":sorted({k["scheme"] for k in s["keys"].values()}),
                        "cryptographically_verified":False})
        prev=role
    emit({"root_history":{"roots":records,"external_root10_pin_matched":True,"authenticated":False}})

def main():
    self_test()
    raw=Path(sys.argv[1]).read_bytes()
    require(len(raw)<100000,"manifest_bound")
    cfg=unique_json(raw);wheels=cfg["wheels"]
    require(len(wheels)==15 and len({w["name"] for w in wheels})==15 and
            sum(w["size"] for w in wheels)<=14_167_606,"manifest_scope")
    emit({"input_sha256":sha(raw),"platform":platform.platform(),"python":platform.python_version(),
          "python_sha256":sha(Path(sys.executable).read_bytes())})
    failed=[]
    try:history_check(cfg)
    except Exception as e:
        failed.append("root_signing");emit({"error":"root_signing","code":str(e) if isinstance(e,CheckError) else type(e).__name__})
    # No repeated advisory queries. New input is the historical root chain.
    good=0
    for w in wheels:
        try:
            result=inspect_wheel(w)
            emit({"review":result});good+=1
        except Exception as e:
            failed.append(w["name"])
            emit({"error":w["name"],"code":str(e) if isinstance(e,CheckError) else type(e).__name__})
    emit({"summary":{"wheel_reviews":good,"failed":failed,"cryptographically_verified":0,"resolution_gate":"open"}})
    return int(bool(failed))

if __name__=="__main__":
    try:sys.exit(main())
    except Exception as e:
        print("collector_failed: "+(str(e) if isinstance(e,CheckError) else type(e).__name__),flush=True)
        sys.exit(1)
