#!/usr/bin/env python3
"""Hash-verified single-file transfer over LAN SCP (push and pull)."""
import argparse, hashlib, pathlib, subprocess, shlex
def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()
def run(cmd):
    p=subprocess.run(cmd,capture_output=True,text=True,shell=False)
    if p.returncode: raise SystemExit((p.stderr or p.stdout).strip())
    return p.stdout.strip()
def main():
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest="direction",required=True)
    pu=sub.add_parser("push"); pu.add_argument("--server",required=True); pu.add_argument("--local",required=True); pu.add_argument("--remote",required=True)
    pl=sub.add_parser("pull"); pl.add_argument("--server",required=True); pl.add_argument("--remote",required=True); pl.add_argument("--local",required=True)
    a=ap.parse_args()
    if any(c.isspace() for c in a.remote) or a.remote.startswith("-"): ap.error("remote path must not contain whitespace or start with '-'")
    opts=["-o","BatchMode=yes","-o","StrictHostKeyChecking=yes"]
    if a.direction=="push":
        src=pathlib.Path(a.local).resolve()
        if not src.is_file(): ap.error("local source must be a file")
        run(["ssh",*opts,a.server,"test ! -e "+shlex.quote(a.remote)])
        digest=sha(src); run(["scp",*opts,str(src),a.server+":"+a.remote])
        remote_hash=run(["ssh",*opts,a.server,"sha256sum "+shlex.quote(a.remote)]).split()[0]
        if digest!=remote_hash: raise SystemExit("SHA-256 mismatch after push")
        print("PUSH VERIFIED",digest,a.remote)
    else:
        dst=pathlib.Path(a.local).resolve()
        if dst.exists(): ap.error("refusing to overwrite existing local file")
        dst.parent.mkdir(parents=True,exist_ok=True)
        remote_hash=run(["ssh",*opts,a.server,"sha256sum "+shlex.quote(a.remote)]).split()[0]
        run(["scp",*opts,a.server+":"+a.remote,str(dst)])
        local_hash=sha(dst)
        if local_hash!=remote_hash:
            dst.unlink(); raise SystemExit("SHA-256 mismatch after pull; local copy removed")
        print("PULL VERIFIED",local_hash,a.remote)
if __name__=="__main__": main()
