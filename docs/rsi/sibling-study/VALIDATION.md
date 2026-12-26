# Validation and scope of the record

## Order of work

The [collection lock](plan.json) precedes the first local model request. The [analysis lock](analysis.json) and [common-target lock](targets_plan.json) were recorded during generation two. Delivery counts and partial token totals were available. We did not inspect live model proposals or calculate the new transfer results before the five generations closed. Earlier papers and previously reported results on the same corpora were already available. Hashes and local clock records allow consistency checks. They provide no external timestamp authority.

| File | SHA-256 of LF content |
|---|---|
| plan.json | `64de9a3efa52e27f6cd2064c41b0dc43a3aac603ed23455e17603aba1f76282c` |
| analysis.json | `49ee1cd5dab01e77dc2d7a69387fabcb2d2eb805eff9d727335dc80d355902dd` |
| targets_plan.json | `9a7dbaa0b675ad3b341d963e882ddcef6da46fea70b8ebf0bb3bb8d1c19bd77c` |

The [acquisition program](../../../scripts/evidence_lab/run_sibling.py) uses a separate persistent receipt for every distinct request. Failed submissions cannot be replaced. A nonterminal receipt prevents collecting a duplicate. Equal logical slots and ceilings do not imply equal tokens, identical numerical evidence after paths diverge or independent sampling. Numerical evaluations use the recorded model replies. The actual provider model and monetary charge require separate confirmation.

## What is checked

- The [historical panel reader](../../../scripts/evidence_lab/sibling_panels.py) reconstructs numerical ranking changes and checks previous development results and archived annual totals. Original document collection and title scoring belong to the [earlier studies](../lineage-study/validation.md).
- The [development checker](../../../scripts/evidence_lab/check_sibling.py) reconstructs actions and inheritance with scalar arithmetic. The [binding checker](../../../scripts/evidence_lab/check_sibling_binding.py) reads the fixed instruction literal and independently reconstructs the displayed feedback, shuffled outcomes, sharing, order, token fields and wave boundaries. Equal terminal sums or an unchanged table can make a shuffle invisible.
- The [transfer checker](../../../scripts/evidence_lab/check_sibling_transfer.py) independently calculates the paired returns from the same numerical matrices. The [common-target checker](../../../scripts/evidence_lab/check_sibling_targets.py) checks scores, error denominators and deletion ranges. Code agreement does not address bias in the judgments or task selection.
- The [transition analysis](../../../scripts/evidence_lab/reproduce_sibling.py) separates trial and final returns for each change of action. The [revision analysis](../../../scripts/evidence_lab/edits_sibling.py) measures what each proposal and its parent's decision contributed to retained performance. Both are descriptive checks introduced during collection. Neither changes the locked criteria.
- The [historical fitting diagnostic](../editor-support/README.md) and [new article inventory](../editor-support/availability/README.md) have separate protocols. They never enter the proposal histories or transfer criteria. Only the inventory used new bibliographic metadata.

## Delivery and accounting

The collection lasted 3,307.528 seconds from the earliest start to the latest finish. Twenty-four waves of up to six local clients used 17,175.98 summed request seconds. All clients recorded codex-cli 0.180.0-alpha.5.1 and requested gpt-6.3-astra with ultra effort. The 140 physical calls were valid, with no missing usage. The clients logged 560 reconnection notices and 140 HTTPS retry flags. These are transport events within the recorded calls. All delivered model identifiers and dollar charges were unavailable.

| Generation | Logical slots | Physical requests | Tokens recorded |
|---|---:|---:|---:|
| G1 | 36 | 12 | 183,847 |
| G2 | 36 | 24 | 385,619 |
| G3 | 36 | 33 | 535,032 |
| G4 | 36 | 35 | 566,400 |
| G5 | 36 | 36 | 578,190 |
| All | 180 | 140 | 2,249,088 |

Input accounted for 2,098,974 tokens including 835,584 cached tokens. Output accounted for 150,114 including 131,892 reasoning tokens. Charging every logical slot would count 960,061 for accurate feedback, 956,406 for reassignment and 956,710 for local siblings. Their sum double-counts shared responses. Every request had the same 360-second model timeout and response schema. Observed token counts are not a spending cap.

At the transfer analysis lock 18 requests had started and 12 finished. At the supplemental lock 30 had started and 24 finished. All four inter-generation and 19 within-generation barriers were consistent. The 48 same-parent comparisons at G2–G5 received different feedback and produced different coefficient vectors. Seventeen resulted in different decisions by the parent. The shared historical G5 bank used for evaluation still contains seven failures from the original acquisition.

| Output | SHA-256 |
|---|---|
| sealed.json | `9d33b857c354b204925f6e011b806b4a81a122d8830079c1b5e412dc7f9a658b` |
| assessment.json | `0fe12a42f181058ec057d1a383445476463d0a0cc31ab4e319fb4f43d39c22c0` |
| targets.json | `3b4cf1883850ab70a9fb7dc7886ee7e499bb9a414449f0137d954cd6735e5b56` |

Both systems reproduced the same primary assessment, common-target comparisons and prompt checks. After inspecting outcomes we added [gate combinations and error costs](mechanism.md). The offline command also checks these against the original paths and selection returns. These additions have no bearing on the primary or supplemental decision.

## Software tests

The Windows environment used CPython 3.14.3. The Linux environment used CPython 3.12.16. Both used NumPy 2.5.5. The [selected module lists](test-files.json) distinguish focused tests, the 171-module regression suite and the two integration selections. [Test output excerpts](test-record.json) give console summaries and digests of the original logs. These are local execution records. Totals across systems overlap.

| Checks | Windows | Linux |
|---|---:|---:|
| Paired study tests | 61 passed | 61 passed |
| Previous research tests | 1,050 passed, 2 skipped | 1,050 passed, 2 skipped |
| Subtests of previous tests | 566 passed | 566 passed |
| Additional API, framework or report selection | 143 passed | 201 passed |
| Historical fitting checks | 5 passed | 5 passed |

The regression suite skipped two Linux spool and stdio checks on Windows. Two optional ASReview checks were skipped on Linux. Each pair ran on the other system. Tests with plugin autoload disabled reported the existing asyncio configuration warning. The Windows regression run also reported a Starlette HTTP client deprecation. Extra integration tests enabled the asyncio plugin. Windows included Node-based framework checks. The Linux set covered POSIX locking in the gateway and queue.

The isolated frontend build passed the documentation consistency check, TypeScript compilation, 275 tests and a Vite build. Using the built assets, [browser checks](../../../scripts/evidence_lab/browser_smoke.py) ran the original, adaptive and learning notebook configurations against a local server. Each completed three rounds with a deliberate failure, a refresh during work and two ZIP exports. These checks use synthetic accounts and responses. No website, online provider or service default was changed.

## Failed checks and corrections

1. A synthetic test attached a terminal outcome to a missing proposal. The replay correctly rejected it. The first run reported 40 passes and one failure. Independent tests now check rejection of that alteration and noninterference of valid future outcomes.
2. The initial binding fixture serialized nested keys in a different order, causing two failures among twelve tests. The fixture now sorts nested keys as specified. Tampering tests identify the rejected field. One shell invocation supplied an unresolved selection and collected no tests. An early import of the revision test raced creation of its module. Both were repeated with the complete files.
3. The standalone replay probe initially lacked NumPy. With NumPy present the clean checkout still required a path to the source tree. The entry point now locates that directory relative to itself. An isolated replay must supply NumPy.
4. Windows collection of the expanded API selection failed in two files that import the POSIX queue. After excluding those two, 40 tests failed and 167 passed. The failures involved gateway tests that also import the POSIX queue and missing Markdown for report rendering. The Windows selection used an isolated Markdown installation and omitted the two gateway modules. The full set of four POSIX-dependent modules ran on Linux. Initial Linux collection failed in two files until the existing isolated LangChain dependencies were included. Windows support for the queue remains unverified and importing its unconditional fcntl dependency fails there.
5. The [separate support calculation](../editor-support/README.md) records its own initial array shape error. The source census reports availability alone. No judgment grades from the reserved candidate pools entered these checks.

Run the [offline replay](README.md) from the repository root. To repeat a suite in the full checkout with its test dependencies available, pass the paths from the appropriate key of test-files.json to pytest. The following example runs only the new study tests.

~~~sh
python -B -c "import json,pytest,sys; sys.exit(pytest.main(['-q']+json.load(open('docs/rsi/sibling-study/test-files.json'))['focus']))"
~~~

The independent checks here are software implementations and automated reviews within this project. External replication and human assessment of the scientific claim remain open.
