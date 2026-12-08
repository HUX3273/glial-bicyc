#!/usr/bin/env python3
"""Windows GitHub Issues to LAN SSH bridge; Python 3.10+."""
import argparse, base64, hashlib, json, pathlib, shlex, sqlite3, subprocess, sys, time
MARKER="<!-- BRAIN-BRIDGE-TASK -->"
OWNER="HUX3273"
REPO="HUX3273/glial-bicyc"
TERMINAL=("completed","failed","stopped","timeout","supervisor_lost")

def run(cmd,timeout=90):
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,shell=False)
    if p.returncode: raise RuntimeError((p.stderr or p.stdout).strip()[-2500:])
    return p.stdout.strip()
def gh(args): return run(["gh",*args])
def ssh(c,op,payload=None,timeout=90):
    b64=base64.b64encode(json.dumps(payload or {}).encode()).decode()
    remote=shlex.quote(c.remote_python)+" "+shlex.quote(c.remote_agent)+" --repo "+shlex.quote(c.remote_repo)+" --state "+shlex.quote(c.remote_state)+" "+op+" --payload "+b64
    out=run(["ssh","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",c.server,remote],timeout)
    try: return json.loads(out.splitlines()[-1])
    except Exception: raise RuntimeError("remote response was not JSON: "+out[-1500:])
def parse(body):
    if MARKER not in body: raise ValueError("task marker missing")
    raw=body.split(MARKER,1)[1].strip(); fence=chr(96)*3
    if raw.startswith(fence):
        lines=raw.splitlines()
        if len(lines)<3 or lines[-1].strip()!=fence: raise ValueError("invalid fenced JSON")
        raw="\n".join(lines[1:-1])
    d=json.loads(raw)
    if not isinstance(d,dict) or d.get("version")!=1: raise ValueError("unsupported task schema")
    task=d.get("task")
    schemas={
      "health":{"version","task"},
      "submit":{"version","task","script","args","python","env","timeout_seconds"},
      "status":{"version","task","job_id"},
      "logs":{"version","task","job_id","lines"},
      "stop":{"version","task","job_id"},
      "collect":{"version","task","job_id","files"},
    }
    if task not in schemas or set(d)!=schemas[task]: raise ValueError("task schema mismatch")
    if task=="submit":
        if not isinstance(d["args"],list) or not isinstance(d["env"],dict): raise ValueError("invalid submit args/env")
    if task in ("status","logs","stop","collect"):
        jid=d["job_id"]
        if not isinstance(jid,str) or len(jid)!=32 or any(x not in "0123456789abcdef" for x in jid): raise ValueError("invalid job_id")
    return d
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--server",required=True); ap.add_argument("--remote-agent",required=True)
    ap.add_argument("--remote-repo",required=True); ap.add_argument("--remote-state",required=True)
    ap.add_argument("--remote-python",default="python3"); ap.add_argument("--state",default="brain_bridge.sqlite3")
    ap.add_argument("--collect-dir",default="brain_bridge_collected"); ap.add_argument("--poll-seconds",type=int,default=30)
    ap.add_argument("--once",action="store_true"); c=ap.parse_args()
    db=sqlite3.connect(c.state)
    db.execute("create table if not exists seen(issue integer primary key,job_id text,state text not null)")
    db.commit()
    while True:
        try:
            active=db.execute("select issue,job_id from seen where state='running' limit 1").fetchone()
            if active:
                issue,jid=active; r=ssh(c,"status",{"job_id":jid})
                if r.get("status") in TERMINAL:
                    logs=ssh(c,"logs",{"job_id":jid,"lines":100})
                    body="LAN bridge job terminal state\n\n"+json.dumps(r,indent=2)+"\n\nLog tail:\n"+"\n".join(logs.get("lines",[]))[-10000:]
                    gh(["issue","comment",str(issue),"--repo",REPO,"--body",body])
                    db.execute("update seen set state=? where issue=?",(r.get("status","completed"),issue)); db.commit()
            items=json.loads(gh(["issue","list","--repo",REPO,"--state","open","--author",OWNER,"--search","in:title [BRAIN-BRIDGE]","--json","number,title,body,author"]))
            for it in items:
                num=it["number"]
                if it.get("author",{}).get("login")!=OWNER or db.execute("select 1 from seen where issue=?",(num,)).fetchone(): continue
                try:
                    task=parse(it.get("body") or ""); op=task["task"]
                    if op=="health":
                        r=ssh(c,"health")
                    elif op=="submit":
                        payload={k:task[k] for k in ("script","args","python","env","timeout_seconds")}
                        r=ssh(c,"submit",payload,timeout=120)
                        if not r.get("ok"): raise RuntimeError(r.get("error","remote submit failed"))
                    else:
                        payload={k:v for k,v in task.items() if k not in ("version","task")}
                        r=ssh(c,op,payload,timeout=180)
                        if not r.get("ok"): raise RuntimeError(r.get("error","remote command failed"))
                        if op=="stop":
                            # The terminal state is recorded by the supervisor; the next poll reports it.
                            pass
                        if op=="collect":
                            remote=r["archive"]; pathlib.Path(c.collect_dir).mkdir(parents=True,exist_ok=True)
                            local=pathlib.Path(c.collect_dir)/(str(num)+"-"+task["job_id"]+".tar.gz")
                            if local.exists(): raise RuntimeError("refusing to overwrite collected archive: "+str(local))
                            opts=["-o","BatchMode=yes","-o","StrictHostKeyChecking=yes"]
                            remote_hash=run(["ssh",*opts,c.server,"sha256sum "+shlex.quote(remote)]).split()[0]
                            run(["scp",*opts,c.server+":"+remote,str(local)])
                            h=hashlib.sha256(local.read_bytes()).hexdigest()
                            if h!=remote_hash: local.unlink(); raise RuntimeError("collect SHA-256 mismatch")
                            r["local_archive"]=str(local); r["sha256"]=h
                    db.execute("insert into seen values(?,?,?)",(num,r.get("job_id"),"running" if op=="submit" else "completed")); db.commit()
                    gh(["issue","comment",str(num),"--repo",REPO,"--body","Bridge result:\n"+json.dumps(r,indent=2)])
                except Exception as e:
                    gh(["issue","comment",str(num),"--repo",REPO,"--body","Bridge rejected task:\n"+str(e)[:2000]])
                    db.execute("insert or ignore into seen values(?,null,'rejected')",(num,)); db.commit()
                break
        except Exception as e: print("bridge error:",e,file=sys.stderr,flush=True)
        if c.once: break
        time.sleep(max(5,c.poll_seconds))
if __name__=="__main__": main()
