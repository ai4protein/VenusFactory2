# Second sampling frame for the coverage experiment

The first frame failed the prespecified sample gate. Its public flow is in [open_flow.json](open_flow.json). The original sampling program is at 266b87e457718384db688db8b46e98e3ebbc7120. Its split digest was f011781732c053b22232b87ba1f48fce088793d38a85ff1ba5ff82556c957aa5. No writer was run on it. Its evaluation outcomes remain unopened. No pooling or replacement of individual outlets.

Apply [DESIGN.md](DESIGN.md) with only these changes to the sampling frame. Use the public Europe PMC MED lite index flag OPEN_ACCESS:N in the study years. Require isOpenAccess equal to N in every returned record. Use no full text. Leave the earlier open pilot, exclusions, controls and all thresholds unchanged. The different years avoid sharing publication dates with either the pilot or the rejected frame. The index flag defines a sample and does not establish rights or availability elsewhere. Earlier unrelated studies may include some of the same journals. This design cannot test a causal effect of open access.

| Revision | Training | Approval |
|---|---:|---:|
| G1 | 2011 | 2015 |
| G2 | 2016 | 2017 |
| G3 | 2022 | 2023 |

Reserve 2024 for final evaluation. As before, the split program checks all three training strata for eligibility before any requests. Publication dates order the blocks retrospectively. Use the pilot to fit controls even though this implies a change of sampling frame. Report results conditional on the three writers and this particular set of calibration samples.

Before this lock, counts.py checked the annual query totals and only the access flag of the first five results per year. Yearly totals in the above order were 72066, 71343, 68663, 65773, 53846, 53739 and 56784. All flags checked were N. The dated quarterly frame may differ. No title coverage summaries were computed for screening these years. If the capacity gate fails, do not run these writers or select another subset of these records.
