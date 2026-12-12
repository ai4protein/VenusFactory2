"""Input contract shared by the Factory CLI and MCP prediction paths."""

import re


def tokenize_sequence(model_key: str, sequence: str, tokenizer):
    # Match training.data.collator.process_sequence, including the ambiguous codes.
    text = sequence
    if model_key in {"protbert", "prott5"}:
        text = " ".join(re.sub("[UZOB]", "X", sequence))
    batch = tokenizer([text], return_tensors="pt", padding=True, truncation=True)
    special = tokenizer.num_special_tokens_to_add(pair=False)
    if not sequence or len(batch["input_ids"][0]) != len(sequence) + special:
        raise ValueError(
            "The model did not encode the complete sequence. "
            "Check the sequence length and alphabet."
        )
    return batch
