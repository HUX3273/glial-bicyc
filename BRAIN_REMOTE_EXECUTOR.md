# Brain Remote Executor (FSCCL)

This infrastructure uses GitHub Issues as a task queue, GitHub Actions as the control plane, and a Linux self-hosted runner on the GPU host as the executor. The host makes outbound HTTPS connections to GitHub; it does not need a public inbound port or a Tailscale URL.

## Trust and safety boundaries

- This repository is private. Only the repository owner account HUX3273 can enqueue tasks.
- A task must be a newly opened issue whose title starts with [BRAIN-EXEC] and whose body contains the marker shown below.
- Supported task types are status and run_script. Arbitrary command strings are not accepted.
- run_script only accepts an existing .py or .sh file under runners/, scripts/, or tests/. Arguments are passed as an argv array; no shell command interpolation is used.
- Source refs are allowlisted in dispatcher.py: main and fsccl65-contextual-functional-response.
- Only selected environment-variable names are accepted. GitHub/Actions token variables and variables whose names resemble credentials are stripped from the child process.
- The workflow is serialized: one job at a time on the runner label fsccl-gpu. The task timeout can be up to five days.
- Do not add pull_request, pull_request_target, or public issue-comment triggers to this privileged runner workflow.
- Keep the repo private and do not grant write access to untrusted users. Run the runner as a non-root account that has only the filesystem and GPU permissions required for experiments. Do not put personal access tokens or unrelated cloud credentials in its shell profile.

A self-hosted runner is a machine-level execution boundary. Scripts that you authorize can use the filesystem and GPU permissions of the account running the service. Review every submitted script and its arguments before execution.

## 1. Review and merge the infrastructure PR

The workflow must be on the repository's default branch before GitHub will process the issues.opened event. Review the PR changes and merge only when you approve them. No FSCCL model, training, benchmark, or existing experiment-result files are changed by this infrastructure branch.

## 2. Install the runner on the GPU host

Use an isolated control checkout. Do not switch the active FSCCL experiment checkout to the infrastructure branch.

~~~bash
git clone --branch infra/brain-remote-executor https://github.com/HUX3273/glial-bicyc.git "$HOME/brain-remote-executor-control"
cd "$HOME/brain-remote-executor-control"
~~~

In GitHub, open HUX3273/glial-bicyc → Settings → Actions → Runners → New self-hosted runner. Select Linux and the host architecture, then generate the temporary registration token.

Run the installer as the same unprivileged Linux account that can access the experiment data and GPU devices:

~~~bash
export RUNNER_TOKEN='PASTE_THE_TEMPORARY_TOKEN_LOCALLY'
bash scripts/brain_remote_executor/install_runner_linux.sh
unset RUNNER_TOKEN
~~~

The installer downloads the current official GitHub Actions runner release, registers a repo-scoped runner with the fsccl-gpu label, and installs its service. It refuses to overwrite an existing configured runner. The registration token is temporary: never paste it into ChatGPT, an issue, a repository file, or a committed shell script.

Confirm the runner is Online in repository Settings → Actions → Runners.

The runner host needs outbound HTTPS (TCP 443) to GitHub. No inbound public port is required. Tailscale is optional for your own administration (for example, Tailscale SSH from your laptop to the GPU host with restrictive ACLs); it is not the Brain-to-host transport in this topology.

## 3. Make the runner environment usable

The runner service executes as the Linux account that installed it. Ensure that account's login shell can access the intended Python/Conda environment, CUDA libraries, dataset path, and other runtime dependencies. The workflow uses a login Bash shell. Avoid storing secrets in shell startup files.

The initial status task reports host/OS, Git commit, Python executable, PyTorch/CUDA availability, Jittor, NVIDIA devices, and free disk space. Note that the status probe uses python3 from the runner environment; configure that interpreter or update the probe to match your environment.

## 4. Verify the remote path with a status task

After the PR is merged and the runner is Online, create a new issue:

Title:
[BRAIN-EXEC] host status

Body (paste the marker followed immediately by the JSON object; do not include explanatory text):
<!-- BRAIN-REMOTE-EXEC -->
{
  "version": 1,
  "task": "status",
  "ref": "fsccl65-contextual-functional-response"
}

The run should appear under Actions. When it completes, the issue receives a summary comment and the workflow uploads a short evidence artifact containing summary.md and logs. The full job log remains available on the Actions run page.

## 5. Execute an existing project script

Only use a script that already exists in the chosen ref. Example issue body:

<!-- BRAIN-REMOTE-EXEC -->
{
  "version": 1,
  "task": "run_script",
  "ref": "fsccl65-contextual-functional-response",
  "script": "runners/run_t05_autoresearch.py",
  "python_bin": "/absolute/path/to/jittor_env/bin/python",
  "args": ["--help"],
  "timeout_seconds": 3600,
  "collect": []
}

The script path above is an example only: check that it exists in the selected branch before submitting. The args field must be a JSON string array, not a command line string. The env field is optional and accepts only the allowlisted environment variables in dispatcher.py. collect is an optional array of repository-relative files to attach to the artifact.

For parallel research, let the trusted project orchestrator schedule independent arms. Avoid submitting several unrelated GPU tasks that compete for the same device or dataset cache.

## Tailscale's role

Tailscale remains useful for your laptop-to-server administration and for access to other private services. A self-hosted GitHub Actions runner already polls GitHub over outbound HTTPS, so this design does not expose an SSH endpoint or a custom command server to the public internet.

### Long-running task token note

GitHub's self-hosted job execution ceiling is five days, but the GITHUB_TOKEN used by the optional issue-comment step expires after at most 24 hours. A task that runs longer than 24 hours may therefore finish and upload its Actions artifact/logs while the final issue-comment step cannot authenticate. For multi-day experiments, treat the Actions run and evidence artifact as the authoritative result channel; do not rely only on the issue comment.
