#!/usr/bin/env python3
"""Windows-side GitHub Issues to LAN SSH bridge. Requires gh and OpenSSH."""
import argparse, base64, json, shlex, sqlite3, subprocess, sys, time
MARKER="<!-- BRAIN-BRIDGE-TASK -->"
OWNER="HUX3273"
REPO="HUX3273/glial-bicyc"
def run(cmd,timeout=90):
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,shell=False)
    if p.returncode:raise RuntimeError((p.stderr or p.stdout).strip()[-2500:])
    return p.stdout.strip()
def gh(args):return run(["gh",*args])
def ssh(c,op,payload=None,timeout=90):
    b64=base64.b64encode(json.dumps(payload or {}).encode()).decode()
    remote=shlex.quote(c.remote_python)+" "+shlex.quote(c.remote_agent)+" --repo "+shlex.quote(c.remote_repo)+" --state "+shlex.quote(c.remote_state)+" "+op+" --payload "+b64
    out=run(["ssh","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",c.server,remote],timeout)
    try:return json.loads(out.splitlines()[-1])
    except Exception:raise RuntimeError("remote response was not JSON: "+out[-1500:])
def parse(body):
    if MARKER not in body:raise ValueError("task marker missing")
    raw=body.split(MARKER,1)[1].strip()
    fence=chr(96)*3
    if raw.startswith(fence):
        lines=raw.splitlines()
        if len(lines)<3 or lines[-1].strip()!=fence:raise ValueError("invalid fenced JSON")
        raw="\n".join(lines[1:-1])
    d=json.loads(raw);allowed={"version","task","script","args","python","env","timeout_seconds"}
    if not isinstance(d,dict) or set(d)-allowed or d.get("version")!=1:raise ValueError("unsupported task schema")
    if d.get("task") not in ("health","submit"):raise ValueError("task must be health or submit")
    if d["task"]=="submit" and set(d)!={"version","task","script","args","python","env","timeout_seconds"}:raise ValueError("submit fields incomplete")
    return d
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--server",required=True);ap.add_argument("--remote-agent",required=True)
    ap.add_argument("--remote-repo",required=True);ap.add_argument("--remote-state",required=True)
    ap.add_argument("--remote-python",default="python3",help="Python executable on the Linux server")
    ap.add_argument("--state",default="brain_bridge.sqlite3");ap.add_argument("--poll-seconds",type=int,default=30);ap.add_argument("--once",action="store_true")
    c=ap.parse_args();db=sqlite3.connect(c.state)
    db.execute("create table if not exists seen(issue integer primary key,job_id text,state text not null)");db.commit()
    while True:
        try:
            active=db.execute("select issue,job_id from seen where state='running' limit 1").fetchone()
            if active:
                issue,jid=active;r=ssh(c,"status",{"job_id":jid})
                if r.get("status")!="running":
                    logs=ssh(c,"logs",{"job_id":jid,"lines":100})
                    body="LAN bridge job finished\n\n"+json.dumps(r,indent=2)+"\n\nLog tail:\n"+"\n".join(logs.get("lines",[]))[-10000:]
                    gh(["issue","comment",str(issue),"--repo",REPO,"--body",body])
                    db.execute("update seen set state='completed' where issue=?",(issue,));db.commit()
            else:
                items=json.loads(gh(["issue","list","--repo",REPO,"--state","open","--author",OWNER,"--search","in:title [BRAIN-BRIDGE]","--json","number,title,body,author"]))
                for it in items:
                    num=it["number"]
                    if it.get("author",{}).get("login")!=OWNER or db.execute("select 1 from seen where issue=?",(num,)).fetchone():continue
                    try:
                        task=parse(it.get("body") or "")
                        if task["task"]=="health":
                            r=ssh(c,"health")
                            db.execute("insert into seen values(?,null,'completed')",(num,));db.commit()
                            gh(["issue","comment",str(num),"--repo",REPO,"--body","Read-only server health:\n"+json.dumps(r,indent=2)])
                        else:
                            payload={k:task[k] for k in ("script","args","python","env","timeout_seconds")}
                            r=ssh(c,"submit",payload)
                            if not r.get("ok"):raise RuntimeError(r.get("error","remote submit failed"))
                            db.execute("insert into seen values(?,?, 'running')",(num,r["job_id"]));db.commit()
                            gh(["issue","comment",str(num),"--repo",REPO,"--body","Accepted by bridge. Job ID: "+r["job_id"]])
                        break
                    except Exception as e:
                        gh(["issue","comment",str(num),"--repo",REPO,"--body","Bridge rejected task:\n"+str(e)[:2000]])
                        db.execute("insert or ignore into seen values(?,null,'rejected')",(num,));db.commit()
                    break
        except Exception as e:print("bridge error:",e,file=sys.stderr,flush=True)
        if c.once:break
        time.sleep(max(5,c.poll_seconds))
if __name__=="__main__":main()
