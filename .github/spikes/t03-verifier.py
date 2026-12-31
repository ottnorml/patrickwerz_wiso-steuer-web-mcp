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



# No wheel is extracted, installed, imported or put on sys.path.
# Only the pre-existing OS packaging parser is used to interpret PEP 440/508/425.
import datetime
import importlib
import os
from collections import defaultdict

def parse_unique(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate_json_key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)

def emit(data):
    print("evidence "+json.dumps(data, ensure_ascii=True, sort_keys=True), flush=True)

def git_blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def system_parser():
    require(sys.flags.isolated and sys.flags.no_site, "python_flags")
    locations = [Path("/usr/lib/python3/dist-packages"),
                 Path("/usr/local/lib/python3.12/dist-packages")]
    for directory in locations:
        # Never use the checkout, home, downloaded archive or a user site.
        if (directory / "packaging/__init__.py").is_file():
            sys.path.append(str(directory))
            module = importlib.import_module("packaging")
            prefix = "packaging"
            break
        if (directory / "pip/_vendor/packaging/__init__.py").is_file():
            sys.path.append(str(directory))
            module = importlib.import_module("pip._vendor.packaging")
            prefix = "pip._vendor.packaging"
            break
    else:
        raise CheckError("preexisting_system_parser_missing")
    require(Path(module.__file__).resolve().is_relative_to(directory.resolve()), "parser_origin")
    submodules = {name: importlib.import_module(prefix+"."+name)
                  for name in ("version", "requirements", "tags", "utils", "specifiers", "markers")}
    hashes = {}
    for name, mod in {"base": module, **submodules}.items():
        p = Path(mod.__file__).resolve()
        require(p.is_relative_to(directory.resolve()), "parser_origin")
        hashes[name] = sha(p.read_bytes())
    emit({"parser": prefix, "version": module.__version__, "location": str(directory),
          "module_sha256": hashes, "preexisting_runner_tool": True})
    return submodules

def wheel_meta(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        paths = [p for p in archive.namelist() if p.endswith(".dist-info/METADATA")]
        require(len(paths) == 1, "metadata_count")
        return BytesParser().parsebytes(archive.read(paths[0]))

def resolve(config):
    parser = system_parser()
    Version = parser["version"].Version
    Requirement = parser["requirements"].Requirement
    SpecifierSet = parser["specifiers"].SpecifierSet
    parse_wheel = parser["utils"].parse_wheel_filename
    env = parser["markers"].default_environment()
    ranks = {tag: i for i, tag in enumerate(parser["tags"].sys_tags())}
    pyver = platform.python_version()
    require(platform.system() == "Linux" and platform.machine() == "x86_64"
            and sys.version_info[:2] == (3, 12), "unexpected_runner")
    allowed = set(config["allowed_names"])
    roots = config["roots"]
    prefs = config["preferred_versions"]
    chosen, constraints, extras, seen = {}, defaultdict(list), defaultdict(set), set()
    queue = []
    total = 0
    reused = 0
    retained = {w["name"]: w for w in config["retained_wheels"]}
    require(len(retained)==22, "retained_count")

    def add(text, parent, active_extras):
        require(isinstance(text, str) and len(text) <= 2048, "requirement_bound")
        req = Requirement(text)
        if req.marker and not any(req.marker.evaluate(dict(env, extra=e)) for e in active_extras):
            return
        name = norm(req.name)
        require(not req.url and name in allowed, "unapproved_dependency_identity")
        require(all(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", e) for e in req.extras), "extra_shape")
        key = (name, str(req.specifier), tuple(sorted(req.extras)), parent)
        if key in seen:
            return
        seen.add(key)
        constraints[name].append((req.specifier, parent))
        extras[name].update(req.extras)
        queue.append(name)
        require(len(seen) <= 400 and len(queue) <= 400, "graph_bound")

    for name, (version, digest) in roots.items():
        add(name+"=="+version, "root", [""])
        require(re.fullmatch(r"[a-f0-9]{64}", digest), "root_digest")

    def satisfies(name, version):
        return all(s.contains(version, prereleases=False) for s, _ in constraints[name])

    def compatible(name, version, files):
        result = []
        for f in files:
            if f.get("packagetype") != "bdist_wheel" or f.get("yanked") is not False:
                continue
            filename = f.get("filename", "")
            if not re.fullmatch(r"[a-zA-Z0-9_.-]+\.whl", filename):
                continue
            try:
                wn, wv, _, tags = parse_wheel(filename)
                if norm(wn) != name or wv != Version(version):
                    continue
                rank = min((ranks[t] for t in tags if t in ranks), default=None)
                if rank is None:
                    continue
                if f.get("requires_python") and not SpecifierSet(f["requires_python"]).contains(pyver):
                    continue
            except (ValueError, TypeError):
                continue
            result.append((rank, filename, f))
        return sorted(result, key=lambda x: (x[0], x[1]))

    def release(name):
        require(name in allowed and len(chosen) < 60, "graph_scope")
        nonlocal reused
        if name in retained:
            w = retained[name]
            v = Version(w["version"])
            require(satisfies(name,v), "retained_constraint_"+name)
            wn,wv,_,tags = parse_wheel(w["file"])
            require(norm(wn)==name and wv==v and any(t in ranks for t in tags), "retained_wheel_tag")
            require(re.fullmatch(r"[a-f0-9]{64}", w["sha256"]) and re.fullmatch(r"[a-f0-9]{64}", w["metadata_sha256"]), "retained_digest")
            if name in roots:
                require(str(v)==roots[name][0] and w["sha256"]==roots[name][1], "retained_root_digest")
            if w.get("requires_python"):
                require(SpecifierSet(w["requires_python"]).contains(pyver), "retained_python")
            chosen[name] = (v,w["requires_dist"],set(w["declared_extras"]),w)
            reused += 1
            emit({"retained": {"name":name, "version":str(v),"file":w["file"],"sha256":w["sha256"],"metadata_sha256":w["metadata_sha256"]}})
            return
        # Prefer reviewed target versions when compatible; otherwise highest
        # stable wheel candidate compatible with constraints currently known.
        # This is intentionally a bounded greedy resolver: later conflict blocks.
        project = parse_unique(get(f"https://pypi.org/pypi/{name}/json", "pypi.org", 32_000_000))
        require(norm(project["info"]["name"]) == name, "project_identity")
        versions = []
        for v, fs in project["releases"].items():
            try:
                parsed = Version(v)
                if not parsed.is_prerelease and not parsed.is_devrelease and satisfies(name, parsed):
                    if compatible(name, v, fs):
                        versions.append((parsed, v))
            except ValueError:
                continue
        require(versions, "no_compatible_wheel")
        preferred = roots[name][0] if name in roots else prefs.get(name)
        v = preferred if any(x[1] == preferred for x in versions) else max(versions)[1]
        exact = parse_unique(get(f"https://pypi.org/pypi/{name}/{v}/json", "pypi.org", 8_000_000))
        require(norm(exact["info"]["name"]) == name and Version(exact["info"]["version"]) == Version(v),
                "release_identity")
        options = compatible(name, v, exact["urls"])
        require(options, "exact_release_wheel")
        _, filename, selected = options[0]
        earlier = [f for f in project["releases"][v] if f["filename"] == filename]
        require(len(earlier) == 1 and earlier[0]["digests"]["sha256"] == selected["digests"]["sha256"]
                and earlier[0]["size"] == selected["size"], "listing_mismatch")
        digest, size, url = selected["digests"]["sha256"], selected["size"], selected["url"]
        require(re.fullmatch(r"[a-f0-9]{64}", digest) and isinstance(size, int)
                and 0 < size <= 50_000_000, "artifact_identity")
        if name in roots:
            require(v == roots[name][0] and digest == roots[name][1], "reviewed_root_mismatch")
        require(urllib.parse.urlsplit(url).path.startswith("/packages/")
                and urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1] == filename, "artifact_path")
        nonlocal total
        total += size
        require(total <= 150_000_000, "total_bytes_bound")
        data = get(url, "files.pythonhosted.org", size)
        require(len(data) == size and sha(data) == digest, "wheel_digest")
        result = inspect(data, name, v)
        meta = wheel_meta(data)
        requires = meta.get_all("Requires-Dist", [])
        require(len(requires) <= 100 and all(len(x) <= 2048 for x in requires), "metadata_requirement_bound")
        declared_extras = set(meta.get_all("Provides-Extra", []))
        if meta.get("Requires-Python"):
            require(SpecifierSet(meta["Requires-Python"]).contains(pyver), "wheel_python")
        result.update({"name": name, "version": v, "file": filename, "sha256": digest, "size": size,
                       "requires_dist": requires, "requires_python": meta.get("Requires-Python"),
                       "declared_extras": sorted(declared_extras),
                       "origin_urls": [x for x in meta.get_all("Project-URL", [])
                                       if len(x) <= 512 and all(32 <= ord(c) < 127 for c in x)][:12],
                       "pypi_vulnerabilities": [{"id": x.get("id"), "withdrawn": x.get("withdrawn")}
                                                for x in exact.get("vulnerabilities", [])][:100]})
        try:
            p = get(f"https://pypi.org/integrity/{name}/{v}/{filename}/provenance", "pypi.org", 4_000_000)
            obj = parse_unique(p)
            bs = obj["attestation_bundles"]
            require(isinstance(bs, list) and 0 < len(bs) <= 100, "provenance_shape")
            result["provenance"] = {"status":"retrieved_unverified", "sha256":sha(p),
                                    "publishers":[{k:b["publisher"].get(k) for k in ("kind","repository","workflow")}
                                                  for b in bs]}
        except urllib.error.HTTPError as error:
            require(error.code == 404, "provenance_http_error")
            result["provenance"] = {"status":"not_found_404"}
        if name == "sigstore":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                embedded = {}
                for basename, expected in config["tuf_embedded_blobs"].items():
                    candidates = [p for p in z.namelist()
                                  if p.endswith("/"+basename) and "tuf-repo-cdn.sigstore.dev" in p]
                    require(len(candidates)==1, "embedded_root_path")
                    blob = z.read(candidates[0])
                    require(git_blob(blob)==expected, "embedded_root_source_mismatch")
                    embedded[basename] = {"sha256":sha(blob), "git_blob":git_blob(blob), "path":candidates[0]}
                result["embedded_production_tuf"] = embedded
        chosen[name] = (Version(v), requires, declared_extras, result)
        emit({"wheel":result})

    evaluated = {}
    while queue:
        name = queue.pop(0)
        if name not in chosen:
            release(name)
        v, requires, declared, result = chosen[name]
        require(satisfies(name, v), "late_constraint_conflict_"+name)
        require(extras[name].issubset(declared), "unknown_requested_extra_"+name)
        active = frozenset({""}|extras[name])
        if evaluated.get(name) == active:
            continue
        evaluated[name] = active
        for req in requires:
            add(req, name, sorted(active))
    for name, (v, requires, declared, result) in chosen.items():
        require(satisfies(name, v), "closure_constraint")
    edges = [{"name":n,"version":str(v),"extras":sorted(extras[n]),
              "constraints":[{"specifier":str(s),"from":p} for s,p in constraints[n]]}
             for n,(v,_,_,_) in sorted(chosen.items())]
    require(reused==len(retained), "retained_closure_mismatch")
    emit({"closure":edges, "summary":{"identities":len(chosen),"bytes":sum(x[3]["size"] for x in chosen.values()),"new_bytes":total,"retained":reused,"new":len(chosen)-reused,
            "record_rows":sum(x[3]["record_rows"] for x in chosen.values()),
            "provenance_documents":sum(x[3]["provenance"]["status"]=="retrieved_unverified" for x in chosen.values()),
            "provenance_404":sum(x[3]["provenance"]["status"]=="not_found_404" for x in chosen.values()),
            "startup_paths":sum(len(x[3]["startup"]) for x in chosen.values()),
            "pypi_vulnerability_records":sum(len(x[3]["pypi_vulnerabilities"]) for x in chosen.values()),
            "resolution":"bounded_greedy_complete", "cryptographically_verified":0}})
    return chosen

def trust_data(config):
    host = "tuf-repo-cdn.sigstore.dev"
    url = "https://"+host+"/"
    now = datetime.datetime.now(datetime.timezone.utc)
    def fetch(path):
        require(re.fullmatch(r"[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)?", path), "tuf_path")
        raw = get(url+path,host,8_000_000)
        return raw, parse_unique(raw)
    def link(raw, info):
        if "length" in info:
            require(info["length"] == len(raw), "tuf_length")
        for alg, expected in info.get("hashes", {}).items():
            require(alg in ("sha256","sha512") and hashlib.new(alg,raw).hexdigest()==expected,
                    "tuf_hash")
    def record(path, raw, obj, role, expected_version=None):
        s=obj["signed"]
        require(s["_type"] == role and isinstance(s["version"],int), "tuf_role")
        require(expected_version is None or s["version"] == expected_version, "tuf_version")
        expiration=datetime.datetime.fromisoformat(s["expires"].replace("Z","+00:00"))
        sigs=obj["signatures"]
        require(isinstance(sigs,list) and 0 < len(sigs) <= 100, "tuf_signature_shape")
        ids=[x["keyid"] for x in sigs]
        require(len(set(ids))==len(ids), "tuf_duplicate_keyid")
        out={"path":path,"sha256":sha(raw),"bytes":len(raw),"version":s["version"],
             "expires":s["expires"],"expired_at_observation":expiration<=now,
             "signature_keyids":ids,"signature_status":"unverified"}
        if role=="root":
            out["roles"]=s["roles"]
            out["git_blob"]=git_blob(raw)
        emit({"tuf":out})
        return s, expiration
    raw,obj=fetch("16.root.json")
    root,expiry=record("16.root.json",raw,obj,"root",16)
    require(git_blob(raw)==config["tuf_embedded_blobs"]["root.json"], "public_bootstrap_root_bytes")
    version=16
    for v in range(17,25):
        try:
            path=f"{v}.root.json"
            raw,obj=fetch(path)
        except urllib.error.HTTPError as err:
            require(err.code==404,"tuf_root_http")
            emit({"tuf_root_next":{"version":v,"http":404}})
            break
        root,expiry=record(path,raw,obj,"root",v)
        version=v
    else:
        raise CheckError("root_rotation_bound")
    require(expiry>now,"expired_current_root")
    raw,obj=fetch("timestamp.json")
    timestamp,expiry=record("timestamp.json",raw,obj,"timestamp")
    require(expiry>now,"expired_timestamp")
    snapshot_ref=timestamp["meta"]["snapshot.json"]
    sp=f'{snapshot_ref["version"]}.snapshot.json' if root.get("consistent_snapshot") else "snapshot.json"
    raw,obj=fetch(sp)
    link(raw,snapshot_ref)
    snapshot,expiry=record(sp,raw,obj,"snapshot",snapshot_ref["version"])
    require(expiry>now,"expired_snapshot")
    targets_ref=snapshot["meta"]["targets.json"]
    tp=f'{targets_ref["version"]}.targets.json' if root.get("consistent_snapshot") else "targets.json"
    raw,obj=fetch(tp)
    link(raw,targets_ref)
    targets,expiry=record(tp,raw,obj,"targets",targets_ref["version"])
    require(expiry>now,"expired_targets")
    for name in ("trusted_root.json","signing_config.v0.2.json"):
        info=targets["targets"][name]
        digest=info["hashes"]["sha256"]
        require(re.fullmatch("[a-f0-9]{64}",digest),"tuf_target_digest")
        # Consistent snapshots address targets by a signed hash prefix.
        path="targets/"+(digest+"." if root.get("consistent_snapshot") else "")+name
        raw,obj=fetch(path)
        link(raw,info)
        require(sha(raw)==digest,"tuf_target_hash")
        emit({"tuf_target":{"path":path,"sha256":sha(raw),"bytes":len(raw),
                            "git_blob":git_blob(raw),
                            "embedded_equal":git_blob(raw)==config["tuf_embedded_blobs"][name],
                            "media_type":obj.get("mediaType"),"authenticated":False}})
    emit({"tuf_summary":{"observed_utc":now.isoformat(),"current_root":version,
                         "structure_and_hash_links":"matched","cryptographically_verified":False}})

def main():
    self_test()
    raw=Path(sys.argv[1]).read_bytes()
    require(len(raw)<=400000,"manifest_bound")
    config=parse_unique(raw)
    emit({"input_sha256":sha(raw),"platform":platform.platform(),"python":platform.python_version(),
          "python_sha256":sha(Path(sys.executable).read_bytes())})
    errors=[]
    for phase, fn in (("closure",resolve),):
        try:
            fn(config)
        except Exception as error:
            code=str(error) if isinstance(error,CheckError) else type(error).__name__
            emit({"phase":phase,"status":"blocked","error":code})
            errors.append(phase)
    emit({"final":{"blocked_phases":errors,"resolution_gate":"open","verifier_execution":False}})
    return int(bool(errors))

if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print("collector_failed: "+(str(error) if isinstance(error,CheckError) else type(error).__name__),flush=True)
        sys.exit(1)
