#!/usr/bin/env python3
"""Sequential OFFICIAL -> T05 full-budget runner with paired seeds and strict audits."""
from __future__ import annotations
import argparse, concurrent.futures, hashlib, json, os, pathlib, subprocess, sys, traceback

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
DEFAULT_PYTHON = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
DEFAULT_LD = "/home/hxz/miniconda3/envs/jittor_env/lib"
DEFAULT_DATA = "/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100"
DEFAULT_OUTPUT = "/data/hxz/official_repro/full_budget_repro_v1"
UPSTREAM_COMMIT = "73c9717621cfdb9d47d2a07b74809b1c2156a046"
PINNED_SRC_TREE = "1cd31939d51b4733f4c7b15c71537ae6e3eabd86"

# (expected MD5, expected Git blob SHA) for the exact prepared branch files.
CORE = {
 "src/approach/bicyc.py": ("354a3180412069941b483826cae3a0dc", "b6b82e4308066d209fd40670d145b8052a4cec49"),
 "src/main_incremental.py": ("002b273c3a9e917b221bf5a8ae6f2421", "7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2"),
 "src/datasets/data_loader.py": ("f3d5806b0d85af8a58d0c6efc842d4d4", "9e189e571028d0711ded9e7fc6a48e5f109273b1"),
 "src/datasets/dataset_config.py": (None, "93982ecf518d202f07b480012c4626b53b213ba7"),
 "src/approach/models/resnet18.py": ("63743c728ce58d5ec52e69e0119c340b", "0be05d150fca538f79a13246f970e67c6971af6c"),
 "src/utils.py": ("452bbeea9818253888f336e4b5cfbdc2", "a1ce737a39d7417bf76be05928c1fb529f38ddad"),
 "src/approach/__init__.py": (None, "bfc334c7f2c34407c4a70b208ac0f483a1786619"),
}
T05 = {
 "src/approach/bicyc_lebt.py": "2ba7810ea1113e7a4fc586004013ddead0ec94ed",
 "src/approach/lebt_controller.py": "528f6a5ab562bf9b3b2cf891cdd8d906155419a9",
 "src/approach/apg_geometry.py": "bfd573f504b0c72d8f864bcaa633525a9c66ac1f",
 "src/approach/bicyc_apg.py": "26d34aec58e99abd6606bce4698b99dc206b70fa",
 "src/approach/bicyc_lebt_apg.py": "6d02066403837f1da335220bd422c41ed53e6e04",
 "src/approach/glial_mask.py": "4364f357b162512cdc41db2591063a0d0a0ab6cb",
}
DATA = {
 "cifar-100-python/train": "16019d7e3df5f24257cddd939b257f8d",
 "cifar-100-python/test": "f0ef6b0ae62326f3e7ffdfab6717acfc",
}
COMMON = [
 "--datasets", "cifar100_icarl", "--num-tasks", "10", "--nc-first-task", "10",
 "--nepochs", "200", "--batch-size", "256", "--criterion", "ce",
 "--classifier", "bayes", "--S", "64", "--lr", "0.1",
 "--weight-decay", "0.0005", "--normalize", "--rotation",
 "--distillation", "projected_bi", "--lambda-cycle", "2.0",
 "--lr-backbone", "0.01", "--lr-adapter", "0.01", "--momentum", "0.9", "--clipping", "1",
 "--pair-preserve", "--lambda-pair", "0.05", "--alpha", "1.0",
 "--beta", "1.0", "--num-workers", "4", "--log", "disk",
]

def file_md5(p):
 h=hashlib.md5()
 with open(p,"rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
 return h.hexdigest()

def blob_sha(p):
 return subprocess.check_output(["git","hash-object",str(p)],cwd=ROOT,text=True).strip()

def check_code(include_t05=True):
 actual_src_tree=subprocess.check_output(["git","rev-parse","HEAD:src"],cwd=ROOT,text=True).strip()
 if actual_src_tree!=PINNED_SRC_TREE: raise RuntimeError(f"Source tree mismatch: {actual_src_tree} != {PINNED_SRC_TREE}")
 files=dict(CORE)
 if include_t05: files.update({k:(None,v) for k,v in T05.items()})
 out={}
 for rel,(md5_expected,blob_expected) in files.items():
  p=ROOT/rel
  if not p.is_file(): raise RuntimeError("Missing source file: "+rel)
  md5_actual=file_md5(p); blob_actual=blob_sha(p)
  if blob_actual!=blob_expected or (md5_expected and md5_actual!=md5_expected):
   raise RuntimeError(f"Source lock mismatch {rel}: md5={md5_actual}, blob={blob_actual}")
  out[rel]={"md5":md5_actual,"git_blob_sha":blob_actual}
 out["_src_tree"]={"git_tree_sha":actual_src_tree}
 return out

def check_data(root):
 out={}
 for rel,expected in DATA.items():
  p=root/rel
  if not p.is_file(): raise RuntimeError("Missing CIFAR file: "+str(p))
  actual=file_md5(p)
  if actual!=expected: raise RuntimeError(f"CIFAR hash mismatch {p}: {actual} != {expected}")
  out[rel]={"path":str(p),"md5":actual}
 return out

def method_args(method,seed,outroot):
 name=("FULL200_OFFICIAL" if method=="official" else "FULL200_T05")+f"_s{seed}"
 argv=["--gpu","0","--approach",("bicyc" if method=="official" else "bicyc_lebt_apg"),
       *COMMON,"--seed",str(seed),"--exp-name",name,
       "--results-path",str(outroot/method)]
 env={}
 if method=="official":
  # Exact upstream loss weights: both lamb and lambda-bi are explicitly 5.
  argv += ["--lamb","5.0","--lambda-bi","5.0"]
 elif method=="t05":
  argv += ["--lamb","1.0","--lambda-bi","2.95",
           "--apg-mode","lebt_apg_transport_aware","--apg-beta","1.0",
           "--apg-seed",str(seed),"--apg-horizon-tasks","1.0",
           "--apg-stage","FULL200",
           "--apg-diag-path",str(outroot/method/"apg_diag"/f"s{seed}.jsonl")]
  env={
   "GLIA_VAR":"lebt","GLIA_GLIAL":"off","GLIA_LEBT_SHARED":"1",
   "GLIA_LAMBDA_BI":"1","GLIA_LEBT_START_TASK":"5","GLIA_LEBT_R1":"off",
   "GLIA_LEBT_SHADOW":"1",
   "GLIA_LEBT_LAMBDA_TASK_SCALES":"0.339,0.339,0.339,0.339,0.339,1.0339,1.0339,1.0339,1.0339,1.0339",
   "GLIA_LEBT_K":"8","GLIA_LEBT_N":"512","GLIA_LEBT_TAU":"0.5",
   "GLIA_LEBT_FLOOR_A":"0.15","GLIA_LEBT_FLOOR_D":"0.15",
   "GLIA_LEBT_BRIDGE_D":"0.55","GLIA_LEBT_CA_WIDTH":"0.7",
   "GLIA_LEBT_OV_WIDTH":"1.0","GLIA_LEBT_SHUFFLE":"0","GLIA_LEBT_SEED":"1993",
   "GLIA_LEBT_LAA":"off","GLIA_TCTC_GEOM":"0",
   "GLIA_APG_START_TASK":"5","GLIA_APG_BLEND":"0.25",
   "GLIA_APG_OLD_PROJ":"0.75","GLIA_APG_OLD_MIX":"0.75",
   "GLIA_APG_OLD_K":"16","GLIA_APG_TOPK":"0",
   "GLIA_APG_FREE_GAIN":"0.5","GLIA_APG_REFRESH":"10",
   "GLIA_APG_DIAG_PATH":str(outroot/method/"apg_diag"/f"s{seed}.jsonl"),
   "GLIA_DIAG_PATH":str(outroot/method/"lebt_diag"/f"s{seed}.jsonl"),
  }
 else: raise ValueError(method)
 return argv,env,name

def worker(method,seed,gpu,data_root,outroot,ld):
 os.environ["CUDA_VISIBLE_DEVICES"]=str(gpu)
 os.environ["LD_LIBRARY_PATH"]=ld
 os.environ["PYTHONUNBUFFERED"]="1"; os.environ["PYTHONHASHSEED"]=str(seed)
 os.environ["OMP_NUM_THREADS"]="4"; os.environ["MKL_NUM_THREADS"]="4"
 for k in list(os.environ):
  if k.startswith("GLIA_"): os.environ.pop(k,None)
 argv,method_env,run_name=method_args(method,seed,outroot)
 os.environ.update(method_env)
 sys.path.insert(0,str(SRC)); os.chdir(SRC)
 from datasets.dataset_config import dataset_config
 dataset_config["cifar100_icarl"]["path"]=str(data_root)
 import main_incremental
 meta={"method":method,"seed":seed,"physical_gpu":gpu,"argv":argv,
       "glia_env":method_env,"data_root":str(data_root),
       "code":check_code(include_t05=(method=="t05"))}
 (outroot/method/"apg_diag").mkdir(parents=True,exist_ok=True)
 (outroot/method/"lebt_diag").mkdir(parents=True,exist_ok=True)
 md=outroot/method/"_metadata"; md.mkdir(parents=True,exist_ok=True)
 (md/f"seed{seed}.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
 print("[R1_FULL]",json.dumps(meta,ensure_ascii=False),flush=True)
 main_incremental.main(argv)
 return 0

def parse_metrics(method,seed,outroot):
 approach="bicyc" if method=="official" else "bicyc_lebt_apg"
 run_name=("FULL200_OFFICIAL" if method=="official" else "FULL200_T05")+f"_s{seed}"
 exp=outroot/method/f"cifar100_icarl_{approach}_{run_name}"
 rawlogs=list(exp.rglob("raw_log-*.txt"))
 if not rawlogs: raise RuntimeError(f"Missing raw log: {exp}")
 raw=max(rawlogs,key=lambda p:p.stat().st_size)
 matrix={}
 with raw.open("r",errors="replace") as f:
  for line in f:
   try: r=json.loads(line)
   except Exception: continue
   if r.get("group")=="test" and r.get("name")=="acc_tag":
    key=(int(r["task"]),int(r["iter"]))
    if key in matrix: raise RuntimeError(f"Duplicate test point {key}")
    matrix[key]=float(r["value"])
 expected={(t,u) for t in range(10) for u in range(t+1)}
 if set(matrix)!=expected:
  raise RuntimeError(f"Incomplete {method} s{seed}: {len(matrix)}/55 points")
 rows=[sum(matrix[t,u] for u in range(t+1))/(t+1) for t in range(10)]
 forget=[max(matrix[t,u] for t in range(u,10))-matrix[9,u] for u in range(9)]
 metrics={"method":method,"seed":seed,"raw_log":str(raw),
  "A_inc":round(sum(rows)/10,6),"A_last":round(rows[-1],6),
  "Forget":round(sum(forget)/9,6),"cur9":matrix[9,9],"task0":matrix[9,0],
  "per_task_A":[round(x,6) for x in rows],
  "matrix":{f"{t},{u}":matrix[t,u] for t,u in sorted(matrix)},"points":55}
 argsfiles=list(exp.rglob("args-*.txt"))
 if not argsfiles: raise RuntimeError(f"Missing args file: {exp}")
 saved=json.loads(max(argsfiles,key=lambda p:p.stat().st_mtime).read_text())
 expected_approach=approach
 checks={
  "approach":saved.get("approach")==expected_approach,
  "seed":int(saved.get("seed",-1))==seed,
  "nepochs":int(saved.get("nepochs",-1))==200,
  "num_tasks":int(saved.get("num_tasks",-1))==10,
  "batch_size":int(saved.get("batch_size",-1))==256,
  "lambda_cycle":abs(float(saved.get("lambda_cycle",-999))-2.0)<1e-8,
  "pair_preserve":saved.get("pair_preserve") is True,
  "lambda_pair":abs(float(saved.get("lambda_pair",-999))-0.05)<1e-8,
  "use_test_as_val":saved.get("use_test_as_val") is False,
  "criterion":saved.get("criterion")=="ce",
  "classifier":saved.get("classifier")=="bayes",
  "S":int(saved.get("S",-1))==64,
  "distillation":saved.get("distillation")=="projected_bi",
  "lr":abs(float(saved.get("lr",-999))-0.1)<1e-8,
  "weight_decay":abs(float(saved.get("weight_decay",-999))-0.0005)<1e-8,
  "lr_backbone":abs(float(saved.get("lr_backbone",-999))-0.01)<1e-8,
  "lr_adapter":abs(float(saved.get("lr_adapter",-999))-0.01)<1e-8,
  "momentum":abs(float(saved.get("momentum",-999))-0.9)<1e-8,
  "clipping":abs(float(saved.get("clipping",-999))-1.0)<1e-8,
  "alpha":abs(float(saved.get("alpha",-999))-1.0)<1e-8,
  "beta":abs(float(saved.get("beta",-999))-1.0)<1e-8,
  "normalize":saved.get("normalize") is True,
  "rotation":saved.get("rotation") is True,
 }
 if method=="official":
  checks["lamb"]=abs(float(saved.get("lamb",-999))-5.0)<1e-8
  checks["lambda_bi"]=abs(float(saved.get("lambda_bi",-999))-5.0)<1e-8
 else:
  checks["lamb"]=abs(float(saved.get("lamb",-999))-1.0)<1e-8
  checks["lambda_bi"]=abs(float(saved.get("lambda_bi",-999))-2.95)<1e-8
  checks["apg_mode"]=saved.get("apg_mode")=="lebt_apg_transport_aware"
  checks["apg_beta"]=abs(float(saved.get("apg_beta",-999))-1.0)<1e-8
  checks["apg_horizon_tasks"]=abs(float(saved.get("apg_horizon_tasks",-999))-1.0)<1e-8
  checks["apg_stage"]=saved.get("apg_stage")=="FULL200"
 if not all(checks.values()): raise RuntimeError(f"Args mismatch {method} s{seed}: {checks}")
 metrics["saved_args_checks"]=checks
 if method=="t05":
  meta=json.loads((outroot/method/"_metadata"/f"seed{seed}.json").read_text())
  expected_env={
   "GLIA_LEBT_START_TASK":"5","GLIA_APG_START_TASK":"5",
   "GLIA_APG_BLEND":"0.25","GLIA_APG_OLD_PROJ":"0.75",
   "GLIA_APG_OLD_MIX":"0.75","GLIA_APG_OLD_K":"16",
   "GLIA_GLIAL":"off","GLIA_VAR":"lebt",
   "GLIA_LEBT_LAMBDA_TASK_SCALES":"0.339,0.339,0.339,0.339,0.339,1.0339,1.0339,1.0339,1.0339,1.0339",
  }
  for k,v in expected_env.items():
   if meta["glia_env"].get(k)!=v: raise RuntimeError(f"T05 config mismatch {k}: {meta['glia_env'].get(k)} != {v}")
  apg=pathlib.Path(meta["glia_env"]["GLIA_APG_DIAG_PATH"])
  if not apg.is_file(): raise RuntimeError("Missing T05 APG diagnostics "+str(apg))
  recs=[json.loads(x) for x in apg.read_text().splitlines() if x.strip()]
  init=next((r for r in recs if r.get("event")=="init"),None)
  if not init: raise RuntimeError("Missing APG init record")
  # Upstream split: 4500 training images/task -> floor(4500/256)=17 steps/epoch.
  for k,v in {"nepochs":200,"batches_per_epoch":17,"batches_per_task":3400,"top_k":43}.items():
   if init.get(k)!=v: raise RuntimeError(f"APG diagnostic {k}: {init.get(k)} != {v}")
  if abs(float(init.get("beta",-999))-1.0)>1e-8: raise RuntimeError("APG beta is not 1.0")
  lebt=pathlib.Path(meta["glia_env"]["GLIA_DIAG_PATH"])
  if not lebt.is_file(): raise RuntimeError("Missing T05 LEBT diagnostics "+str(lebt))
  metrics["apg_init"]=init
  metrics["lebt_diag_records"]=sum(1 for _ in lebt.open())
  if metrics["lebt_diag_records"]<1: raise RuntimeError("T05 LEBT diagnostics file is empty.")
 return metrics

def repo_state():
 branch=subprocess.check_output(["git","rev-parse","--abbrev-ref","HEAD"],cwd=ROOT,text=True).strip()
 commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
 dirty=subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip()
 if branch!="full-budget-repro-v1": raise RuntimeError(f"Expected branch full-budget-repro-v1, got {branch!r}.")
 if dirty: raise RuntimeError("Working tree is dirty; commit or discard changes before launching.")
 return {"branch":branch,"commit":commit,"dirty":False}

def runtime_probe(python_bin,ld):
 code=("import json,sys,platform,torch,torchvision,numpy; "
       "print(json.dumps({'python':sys.version,'platform':platform.platform(),"
       "'torch':torch.__version__,'torchvision':torchvision.__version__,"
       "'numpy':numpy.__version__,'cuda':torch.version.cuda,"
       "'cuda_available':torch.cuda.is_available(),"
       "'gpu_count':torch.cuda.device_count(),"
       "'gpu_names':[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]}))")
 env=os.environ.copy(); env.pop("CUDA_VISIBLE_DEVICES",None); env["LD_LIBRARY_PATH"]=ld+(":"+env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else ""); env["PYTHONPATH"]=str(SRC)
 p=subprocess.run([python_bin,"-c",code],cwd=ROOT,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 if p.returncode: raise RuntimeError("Runtime probe failed:\n"+p.stdout)
 return json.loads(p.stdout.strip().splitlines()[-1])

def writej(path,obj):
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding="utf-8")

def orchestrate(a):
 data_root=pathlib.Path(a.data_root).expanduser().resolve()
 outroot=pathlib.Path(a.results_root).expanduser().resolve()
 seeds=[int(x) for x in a.seeds.split()]
 gpus=[int(x) for x in a.gpus.split()]
 if seeds!=[0,1,2,3,4]: raise RuntimeError("Seeds are preregistered as 0 1 2 3 4.")
 if not gpus: raise RuntimeError("GPU list is empty.")
 if len(set(gpus))!=len(gpus): raise RuntimeError("GPU_IDS must not contain duplicates.")
 runtime=runtime_probe(a.python_bin,a.ld_library_path)
 if not runtime.get("cuda_available"): raise RuntimeError("CUDA is unavailable in the selected Python environment.")
 gpu_count=int(runtime.get("gpu_count",0))
 if any(g<0 or g>=gpu_count for g in gpus): raise RuntimeError(f"GPU_IDS {gpus} are outside visible physical GPU range 0..{gpu_count-1}.")
 preflight={"upstream_commit":UPSTREAM_COMMIT,"repository":repo_state(),"code":check_code(True),
  "data":check_data(data_root),"runtime":runtime,
  "data_root":str(data_root),"python_bin":str(pathlib.Path(a.python_bin).expanduser().resolve()),"ld_library_path":a.ld_library_path,"seeds":seeds,"gpu_ids":gpus,
  "budget":{"backbone_epochs_per_task":200,"adapter_epochs_per_old_task":100,
            "tasks":10,"batch_size":256,"train_images_per_task_after_val":4500,
            "batches_per_epoch":17}}
 preflight_path=outroot/"preflight.json"
 if a.phase=="t05":
  if not preflight_path.is_file(): raise RuntimeError("T05-only phase requires the original OFFICIAL preflight.json.")
  original=json.loads(preflight_path.read_text(encoding="utf-8"))
  if original!=preflight: raise RuntimeError("T05 preflight differs from OFFICIAL (code/data/runtime/GPU manifest); refusing an incomparable run.")
 else:
  if (outroot/"official").exists(): raise RuntimeError("OFFICIAL phase directory already exists; use PHASE=t05 to continue or choose a fresh RESULTS_ROOT.")
  if a.phase=="all" and (outroot/"t05").exists(): raise RuntimeError("T05 phase directory already exists; choose a fresh RESULTS_ROOT.")
  writej(preflight_path,preflight)
 if a.preflight_only:
  preview=[]
  for method in (["official","t05"] if a.phase=="all" else [a.phase]):
   for i,seed in enumerate(seeds):
    gpu=gpus[i%len(gpus)]
    argv,method_env,name=method_args(method,seed,outroot)
    preview.append({"method":method,"seed":seed,"physical_gpu":gpu,
                    "approach":"bicyc" if method=="official" else "bicyc_lebt_apg",
                    "argv":argv,"method_environment":method_env})
  writej(preflight_path,preflight)
  writej(outroot/"launch_preview.json",{"preflight":preflight,"jobs":preview})
  print("[PREFLIGHT_ONLY] code/data/runtime/device checks passed; no training launched.")
  print(json.dumps({"preflight":str(preflight_path),"preview":str(outroot/"launch_preview.json"),
                    "jobs":preview},indent=2,ensure_ascii=False))
  return 0
 phases=["official","t05"] if a.phase=="all" else [a.phase]
 summary={"preflight":str(outroot/"preflight.json"),"phases":{}}
 for method in phases:
  if method=="t05":
   summary["phases"]["official"]=[parse_metrics("official",s,outroot) for s in seeds]
  phase=outroot/method
  if phase.exists(): raise RuntimeError(f"Phase directory already exists: {phase}; use a fresh RESULTS_ROOT to prevent log contamination.")
  phase.mkdir(parents=True,exist_ok=True)
  assignments={gpu:[] for gpu in gpus}
  for i,seed in enumerate(seeds): assignments[gpus[i%len(gpus)]].append(seed)
  outcomes=[]
  def run_one(seed,gpu):
   log=phase/"_metadata"/f"worker_s{seed}.stdout.log"; log.parent.mkdir(parents=True,exist_ok=True)
   cmd=[a.python_bin,str(pathlib.Path(__file__).resolve()),"--worker",
    "--method",method,"--seed",str(seed),"--gpu",str(gpu),
    "--data-root",str(data_root),"--results-root",str(outroot),
    "--ld-library-path",a.ld_library_path]
   env=os.environ.copy(); env.pop("CUDA_VISIBLE_DEVICES",None)
   env["LD_LIBRARY_PATH"]=a.ld_library_path+(":"+env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
   env["PYTHONPATH"]=str(SRC)
   env["PYTHONHASHSEED"]=str(seed)
   with log.open("w",encoding="utf-8") as fh:
    proc=subprocess.run(cmd,cwd=ROOT,env=env,stdout=fh,stderr=subprocess.STDOUT)
   row={"seed":seed,"gpu":gpu,"returncode":proc.returncode,"stdout":str(log)}
   if proc.returncode==0:
    try: row["metrics"]=parse_metrics(method,seed,outroot)
    except Exception as exc: row["error"]=str(exc)
   else: row["error"]=f"worker exited {proc.returncode}"
   return row
  def run_gpu_queue(gpu,assigned_seeds):
   rows=[]
   for seed in assigned_seeds:
    row=run_one(seed,gpu); rows.append(row)
    if row["returncode"]!=0 or "metrics" not in row: break
   return rows
  with concurrent.futures.ThreadPoolExecutor(max_workers=len(gpus)) as pool:
   futs=[pool.submit(run_gpu_queue,gpu,assigned) for gpu,assigned in assignments.items() if assigned]
   for fut in concurrent.futures.as_completed(futs):
    for row in fut.result():
     outcomes.append(row)
     print(json.dumps(row,ensure_ascii=False),flush=True)
  outcomes.sort(key=lambda x:x["seed"])
  failed=[x for x in outcomes if x["returncode"]!=0 or "metrics" not in x]
  writej(phase/"phase_summary.json",{"method":method,"runs":outcomes,"failed":failed})
  if failed:
   writej(outroot/"summary.json",summary)
   print("[STOP] phase failed; later phase will not start.",file=sys.stderr)
   return 1
  summary["phases"][method]=[x["metrics"] for x in outcomes]
  writej(outroot/"summary.json",summary)
 if "official" in summary["phases"] and "t05" in summary["phases"]:
  off={x["seed"]:x for x in summary["phases"]["official"]}
  new={x["seed"]:x for x in summary["phases"]["t05"]}
  keys=("A_inc","A_last","Forget","cur9","task0")
  paired={str(s):{k:round(new[s][k]-off[s][k],6) for k in keys} for s in seeds}
  means={m:{k:round(sum(x[k] for x in summary["phases"][m])/len(seeds),6) for k in keys}
         for m in ("official","t05")}
  summary["means"]=means; summary["paired_t05_minus_official"]=paired
  summary["mean_delta_t05_minus_official"]={k:round(sum(paired[str(s)][k] for s in seeds)/len(seeds),6) for k in keys}
  writej(outroot/"summary.json",summary)
 print("[COMPLETE] "+str(outroot/"summary.json"))
 return 0

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--worker",action="store_true")
 ap.add_argument("--method",choices=["official","t05"],default="official")
 ap.add_argument("--seed",type=int,default=0); ap.add_argument("--gpu",type=int,default=0)
 ap.add_argument("--data-root",default=os.environ.get("CIFAR100_ROOT",DEFAULT_DATA))
 ap.add_argument("--results-root",default=os.environ.get("RESULTS_ROOT",DEFAULT_OUTPUT))
 ap.add_argument("--python-bin",default=os.environ.get("PYTHON_BIN",DEFAULT_PYTHON))
 ap.add_argument("--ld-library-path",default=os.environ.get("LD_LIBRARY_PATH",DEFAULT_LD))
 ap.add_argument("--gpus",default=os.environ.get("GPU_IDS","2 3 4 5"))
 ap.add_argument("--seeds",default="0 1 2 3 4")
 ap.add_argument("--phase",choices=["all","official","t05"],default=os.environ.get("PHASE","all"))
 ap.add_argument("--preflight-only",action="store_true",default=os.environ.get("PREFLIGHT_ONLY","0")=="1")
 a=ap.parse_args()
 try:
  if a.worker:
   return worker(a.method,a.seed,a.gpu,pathlib.Path(a.data_root).resolve(),
                 pathlib.Path(a.results_root).resolve(),a.ld_library_path)
  return orchestrate(a)
 except Exception:
  traceback.print_exc(); return 1

if __name__=="__main__": raise SystemExit(main())
