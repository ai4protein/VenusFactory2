# Search-window check before any development score

After 139 accepted range responses, a date assertion stopped
[collection](ranges.jsonl). The query for 13 to 17 September returned
539 records. [A separate check](date-check.json) received identical
response bytes. In one record the reported first publication date
exceeded the upper bound by 13 days. No reported indexing date lay
outside its requested range. The source of the disagreement is unknown.

Require the same complete page sizes, disjoint date filters, nested
counts and global count. Keep all mismatched records in the duplicate
inventory but exclude them from every analysis, including feature and
label extraction. Do not assign them to the reported date's group or
rewrite the date. Count disagreements in the final receipt. All earlier
range receipts remain valid since their original check required zero
disagreements. Resume only the previously stopped range and subsequent
ones. Keep both the failure and the independent check. This change was
made without fitting, viewing or summarizing the study outcomes.
