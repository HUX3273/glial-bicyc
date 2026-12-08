# Windows LAN Brain Bridge (offline GPU executor)

This replaces the obsolete direct self-hosted-runner design. The GPU server stays offline. Only the Windows host talks to GitHub; it relays approved tasks over LAN SSH to Linux.

## Topology and prerequisites

- Windows host: Python 3.10+, GitHub CLI (gh) authenticated as HUX3273, OpenSSH Client, LAN reachability to Linux.
- Linux GPU server: OpenSSH server, Python 3, a dedicated non-root account, existing offline FSCCL checkout and runtime.
- No GitHub Actions runner is installed on the GPU server. The server needs no DNS, internet, GitHub credentials, or outbound HTTPS.

## Security boundaries

- The Windows bridge polls open Issues authored by HUX3273 with title prefix [BRAIN-BRIDGE].
- The issue body must contain <!-- BRAIN-BRIDGE-TASK --> followed by JSON.
- Server scripts are restricted to existing .py/.sh files under runners/, scripts/, or tests/.
- Arguments are passed as argv, never evaluated as shell text. Environment keys are allowlisted.
- SSH and SCP use BatchMode and StrictHostKeyChecking. Add the Linux host key to Windows known_hosts first; never disable host-key checking.
- Use a dedicated Linux account with access only to the required checkout, datasets, and GPU devices. Never run the executor as root.
- Initial release serializes work to one active GPU job. The Windows agent keeps a local SQLite issue/job ledger.

## 1. Prepare Windows

Install Python 3.10+, Git for Windows, GitHub CLI, and Windows OpenSSH Client. Authenticate and verify SSH:

    gh auth login
    gh auth status
    ssh user@192.168.1.50

Replace the SSH target with your server LAN address. Verify host-key pinning succeeds.

## 2. Install the offline server executor (one-time)

From a Windows checkout of this repository, copy scripts/brain_bridge/server_agent.py:

    scp scripts/brain_bridge/server_agent.py user@192.168.1.50:/home/user/brain_bridge/server_agent.py

On Linux, create the state directory and run the read-only health probe:

    mkdir -p ~/brain_bridge/state
    python3 ~/brain_bridge/server_agent.py --repo /data/hxz/glial-bicyc --state ~/brain_bridge/state health

Replace the repo path with the actual offline checkout path.

## 3. Verify bidirectional file transfer

Push a small non-sensitive test file (the destination must not already exist):

    python scripts/brain_bridge/transfer.py push --server user@192.168.1.50 --local .\README.md --remote /home/user/brain_bridge/README.transfer-test

Pull it back to a new local destination:

    python scripts/brain_bridge/transfer.py pull --server user@192.168.1.50 --remote /home/user/brain_bridge/README.transfer-test --local .\README.roundtrip.md

Both directions compare SHA-256 hashes. Pull refuses to overwrite an existing local file. Remove the test copies after verifying.

## 4. Start the Windows bridge

In PowerShell from the Windows repository checkout:

    python scripts/brain_bridge/host_agent.py --server user@192.168.1.50 --remote-agent /home/user/brain_bridge/server_agent.py --remote-repo /data/hxz/glial-bicyc --remote-state /home/user/brain_bridge/state

The process polls every 30 seconds. On the deployed Ubuntu 18.04 host, explicitly set --remote-python to the jittor_env Python 3.10 executable; the default python3 may be too old. Keep the terminal alive for initial validation. Later, it can be launched by Windows Task Scheduler under the same account. Back up the local SQLite file.

## 5. Health-only test

Create a new GitHub Issue:

Title: [BRAIN-BRIDGE] health check

Body:

    <!-- BRAIN-BRIDGE-TASK -->
    {"version":1,"task":"health"}

The Windows bridge reads the issue, invokes read-only health over SSH, and posts the result as an issue comment.

## 6. Controlled execution (do not use until health and file transfer are verified)

Example issue body:

    <!-- BRAIN-BRIDGE-TASK -->
    {
      "version": 1,
      "task": "submit",
      "script": "runners/run_t05_autoresearch.py",
      "args": ["--help"],
      "python": "/path/to/jittor_env/bin/python",
      "env": {},
      "timeout_seconds": 600
    }

The script must already exist in the offline checkout. This initial release does not download source, change branches, install packages, overwrite files, or run arbitrary shell commands.

## Current limitations and rollout gates

- First release runs one job at a time and monitors it to completion.
- Job metadata and logs are stored in .brain_bridge/jobs/<job-id>/ under the state directory.
- Server protocol supports health, submit, status, logs, stop, and collect. `scripts/brain_bridge/aggregate61_entry.py` is a fixed-path allowlisted wrapper for the FSCCL stage aggregator; use it for the final post-SHUF aggregation. The first Windows issue poller exposes health and submit/status/log monitoring only.
- The host agent and server agent must be installed manually once. ChatGPT cannot directly enter your LAN or run commands on your Windows/Linux machines from this chat.
- Validate in order: static CI; SSH host-key pinning; server health-only probe; bidirectional small-file SHA-256 roundtrip; dry-run using --help; only then authorize a real FSCCL experiment.
