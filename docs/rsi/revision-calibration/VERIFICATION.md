# Verification record before release of calibration judgments

The first verification failed at the receipt-count check. The original
loader assigned the three files in request, feedback, attempt order.
The manifest lists them in request, attempt, feedback order. All hashes
matched the original [author lock](authorship.lock) and the observed
counts were 36 requests, 72 events and 36 feedback summaries. The local
copy helper also emitted resource warnings for implicit file closure.
After the helper exited, fresh reads of all four files matched the
original hashes. The failure and original lock are preserved at commit
3b1324d. No calibration judgments had been decoded.

The only change to the locked method is the unpacking order in
[evolve.py](evolve.py). The [independent signature check](reader_check.py)
reconstructs the old source bytes and verifies both method digests.
Before calibration, the corrected verifier checked every slot reservation
and response, reconstructed the prompt digests and the full development
paths, and required byte-identical programs. The [verification lock](frozen.lock)
records the corrected method, the time of this verification and the
original author-lock digest. The panel and all output digests are the
same. There were no new author calls or edits to the recorded decisions.
