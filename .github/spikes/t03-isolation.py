"""Synthetic confinement probe; no candidate code, no real data, no network requests."""
import errno, json, os, pathlib, socket, subprocess, sys
def check():
    assert os.environ.get("HOME")=="/home/synthetic"
    assert "SPIKE_OUTSIDE_ENV" not in os.environ
    assert not pathlib.Path("/outside-marker").exists()
    assert not pathlib.Path("/home/runner").exists()
    assert not pathlib.Path("/github").exists()
    assert not pathlib.Path("/run/docker.sock").exists()
    assert not pathlib.Path(sys.argv[1]).exists()
    status=dict(line.split(":",1) for line in pathlib.Path("/proc/self/status").read_text().splitlines() if ":" in line)
    assert all(int(status[k].strip(),16)==0 for k in ("CapEff","CapPrm","CapBnd","CapAmb"))
    assert status["NoNewPrivs"].strip()=="1"
    try:
        fd=os.open("/usr/bin/python3",os.O_WRONLY)
    except OSError as exc:
        assert exc.errno in (errno.EROFS,errno.EACCES,errno.EPERM)
    else:
        os.close(fd)
        raise AssertionError("system path writable")
    pathlib.Path("/home/synthetic/marker").write_text("synthetic")
    # Reserved documentation destination; connect only after verifying network namespace and no routes.
    assert os.readlink("/proc/self/ns/net")!=sys.argv[2]
    routes=pathlib.Path("/proc/net/route").read_text().splitlines()
    assert len(routes)==1, "unexpected IPv4 route"
    assert set(os.listdir("/sys/class/net")) <= {"lo"} if pathlib.Path("/sys/class/net").exists() else True
    for family, target in ((socket.AF_INET,("192.0.2.1",9)),(socket.AF_INET6,("2001:db8::1",9,0,0))):
        try:
            with socket.socket(family,socket.SOCK_STREAM) as s:
                s.settimeout(1)
                s.connect(target)
        except OSError as exc:
            assert exc.errno in (errno.ENETUNREACH,errno.EHOSTUNREACH,errno.EADDRNOTAVAIL,errno.EAFNOSUPPORT,errno.EPERM,errno.EACCES), exc.errno
        else:
            raise AssertionError("unexpected network connection")
    print("evidence "+json.dumps({"kind":"isolation_probe","mode":"child" if len(sys.argv)>3 else "parent","negative_checks":True,"network_namespace":True,"caps_zero":True,"no_new_privs":True}),flush=True)
check()
if len(sys.argv)==3:
    subprocess.run([sys.executable,"-I","-S",__file__,*sys.argv[1:],"child"],check=True,close_fds=True)
