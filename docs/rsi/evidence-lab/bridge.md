# Desktop Codex for a private Linux notebook

Use the bridge when the local-mode web app runs on Linux and Codex is signed in on your workstation. Each requested notebook step uses one SSH connection initiated by the workstation. No additional network port or server-side Codex credential is needed. The online free-model route is separate.

## Prepare the Linux instance

Use a trusted private instance bound to loopback, with a dedicated OS account and an SSH host key already verified on the workstation. The Linux checkout and workstation checkout need matching notebook code and publication metadata. Python 3.10 or later is required on both computers.

From the Linux checkout, set these variables in the environment of the development server before starting it.

```sh
export WEBUI_V2_MODE=local
export VENUS_EVIDENCE_DESKTOP=1
export VENUS_EVIDENCE_QUEUE="$HOME/.venus-evidence-queue"
```

Choose a dedicated absolute path outside any web-served directory. The queue is created on first use. An existing queue must be a real directory owned by the current user with mode `0700`. Its parent must already exist. Use the same account for the web application and remote SSH process. Do not share a queue between users or instances. The web app still requires a direct loopback connection, matching origin and the session access token. Keep public deployments disabled.

## Run the workstation worker

Run from the matching checkout. The existing desktop adapter reads the local `CODEX_APP_RUNTIME_CLI_PATH`. Confirm it points to the installed Codex CLI. The worker uses the adapter's fixed evidence profile. The requested model and reasoning effort are `gpt-6.3-astra` and `ultra`. Provider availability determines whether a call succeeds.

In PowerShell, adjust the SSH alias and the three absolute Linux paths to the private installation.

```powershell
$env:PYTHONPATH = "$PWD/src"
python -B -m agent.scientist.evidence_lab.bridge `
  --host hl_gpu --repo /home/user/VenusFactory2 `
  --python /home/user/envs/agent/bin/python `
  --queue /home/user/.venus-evidence-queue `
  --count 5 --wait 300
```

Use an SSH config alias with noninteractive authentication. Paths support letters, digits, dots, underscores and hyphens in each component. Omit `--python` to use remote `python3`. Open the notebook, run Agent, then chain three Scientist steps and one Researcher step on the same topic. Each step waits for its response. The worker accepts up to `--count` jobs across the private queue and exits early after `--wait` seconds without a job. One step is the default. An unclaimed web request expires after about 210 seconds, and total server wait per request is bounded at 600 seconds. Start the worker before submitting the first request.

By default the worker remembers prior generated questions and hypotheses only within its process. To resume across worker launches, include the same `--receipts` argument from the first step onward. Choose a file in a private, writable workstation directory. The worker appends a SHA-256 digest per Agent question or Scientist hypothesis and policy, bound to the topic. Protect the file against other writers. Without those receipts the worker rejects prior prose it cannot verify. Start a fresh chain if the receipts are lost.

## Delivery and failure handling

The worker reconstructs the requested prompt from its local snapshot, re-evaluates earlier policies and checks prior prose against its receipts. A changed template, unsupported step, unrecognized question or altered evidence fails before model invocation. The structured answer and allowed counters or failure flags return over SSH. The bridge sends neither CLI output logs nor login credentials. Model-generated policy values are validated as data.

Queue files use mode `0600`. A worker claims a job by atomic rename. A normal completion or timeout removes the temporary exchange. The notebook retains the run and its usage record. If a process is killed abruptly, the private queue may retain stale files. Workers ignore expired jobs. Inspect the notebook before manually retrying an interrupted step because the provider may have charged an earlier invocation. There is no automatic retry or switch to another provider.

`delivered` confirms storage of the reply. Check the notebook for the scientific outcome. A failed run records its failure without replacing the parent. `idle` indicates that no job arrived in time. To disable remote processing, stop the worker and remove `VENUS_EVIDENCE_QUEUE` from the server environment before restarting. Also remove `VENUS_EVIDENCE_DESKTOP` to disable all desktop evidence calls.
