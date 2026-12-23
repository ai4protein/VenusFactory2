# Free routing and optional Codex fallback for literature screening

Use this research command to propose a rollback rule for a bibliographic
classifier. The [pilot](codex-fallback/README.md) includes two failed requests,
an unchanged first rule and an exploratory rule that increased average loss.
The command saves a proposal for separate evaluation. It has no registry,
training or deployment step. Production keeps the existing controller.

## Run a new proposal

From a repository checkout with Python 3.12 and the project dependencies,
set `OPENROUTER_API_KEY` in the free provider's environment or give
`--env-file` the path to a dotenv file. Use a fresh private output directory.

```sh
python scripts/rsi/run_autonomous_research.py literature-fallback --output runtime/verification/proposal-01
```

The only API target is the [OpenRouter free router](https://openrouter.ai/docs/guides/routing/routers/free-router).
Each of two stages uses a maximum of 4,096 output tokens. The first proposes
a rule and a failure case. The second encodes it as an arithmetic predicate.
The fixed prompt includes aggregate feedback from the pilot. The command
sends neither article records nor credentials from another provider.

Add `--desktop` to authorize a fresh proposal via the signed-in desktop CLI
if either stage fails. This can consume subscription quota. Codex runs only
after failure, including missing free credentials or invalid output.
A reported nonzero cost halts the entire run. A successful HTTP response
with unknown cost fails free-route validation. The CLI must be available
through `CODEX_APP_RUNTIME_CLI_PATH` and support ephemeral, read-only,
structured [non-interactive sessions](https://developers.openai.com/codex/noninteractive/).
Each stage starts from an empty temporary directory. The implementation stage
uses only the proposal from the same route. Unexpected tool events invalidate
the response.

## Keep the free provider key on a second machine

For a trusted POSIX machine with the same checkout, pass its SSH alias and
repository path. Run the command on the desktop. The remote Python interpreter
needs HTTPX and, when using a dotenv file, python-dotenv. The optional
`--remote-python` selects that interpreter. The following example assumes
the SSH alias is `research` and the remote checkout is `/srv/VenusFactory2`.

```sh
python scripts/rsi/run_autonomous_research.py literature-fallback \
  --output runtime/verification/proposal-02 --desktop \
  --free-ssh research --remote-root /srv/VenusFactory2 --env-file .env
```

The worker reads the file relative to the remote checkout. Only the prompt
travels over SSH to the worker. It returns the answer and selected metadata.
The desktop client receives no remote credential file.

## Audit a run

Each route and stage has a prompt, a start marker, a receipt and, upon
success, a parsed answer. The interpreter accepts a bounded subset of
arithmetic, comparisons and Boolean operators. Passing syntax checks alone
provides no evidence of scientific value.

- `tokens.csv` retains successful and failed attempts. Blank fields mean
  unreported values. Input counts include cached tokens and output counts
  include reasoning tokens. Neither breakdown is added again.
- `usage.json` reports sums and counts of missing values per route and
  overall. The current chat and any separate offline evaluation are outside
  these counters. Elapsed times are summed across requests.
- `status.json` records the source or a null selection and always sets
  `deployed` to false. A valid proposal returns exit code 0. Failure returns 1.

Run the offline tests from the repository root with `PYTHONPATH=src`.

```sh
python -m pytest -q tests/rsi/test_literature_fallback_*.py
```

They replay archived usage and decisions, check prompt digests, compare
candidate outcomes, and exercise both transports without credentials.
The archived experiment used separate invocations. The automatic fallback
runner was added after those calls.
