# Connecting the word positions to the source annotations

The [study design](STUDY.md) fixes the article pairs, their order and all input features before labels are projected. The training projection includes both articles of the 75 training pairs. The remaining articles have no role in fitting or writing. The training command provides no option to open the assessment data.

- For ProGene, compare every token to Basedata.xml. Omit the first source sentence. Keep both initial and continuation tags for each of the five source classes, including the original spelling of the family class. A tag applies to the complete source token even when it contains several retained units.
- For DrugProt, select only the abstracts and entity annotations for the requested records. The offsets use the original title, one space and the abstract. Verify every selected gene span against that exact string, exclude title-only annotations and check the converted offsets again in the body. Offsets refer to Unicode characters. Relation files are excluded.
- For GENIA, restrict the extraction to sentences in the abstract. Keep each protein class in a semantic expression, including subclasses, and take the union across nested components. Check the result by independently propagating active annotations through the XML tree. Text after a nested tag belongs to its enclosing component.

The intersection test treats positions as half-open intervals. A word is positive when any of its characters belongs to a retained annotation. Compare this decision with a character mask for each sampled word, reproduce the entire text from the label-free loader and regenerate the position order and twelve numerical features. Mismatches stop the projection. A zero indicates no qualifying annotation under that source convention. Scores measure agreement with the annotation set.

The private training vectors use the frozen pair order and retain the distinction between support and target. Only file digests and counts of articles and sampled positions enter the commitment. The public unit tests use synthetic text. An assessment release additionally requires a separate decision record for the preceding phase.
