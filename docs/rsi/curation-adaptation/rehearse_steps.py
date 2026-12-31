"""Run the additional decompositions on the original 2,712 synthetic records."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import rehearse_tables as earlier
import revision_steps as changes
import source_tables as studies
from verify_usage import check, digest, encode


def apply(root, stack):
    frame = earlier.frame
    run = earlier.delta.run
    public = root / "public"

    def divided():
        groups, demo = frame()
        for row in groups:
            if row[0] == "same":
                row[2] = "ProGene" if row[1] < 7 else "DrugProt"
            elif row[0] == "other":
                row[2] = "Genia"
        return groups, demo

    steps = []
    results = {}

    def read_all(args):
        run(args)
        for module in (changes, studies):
            module.run(args)
        steps.append(args[0])
        if args[0] == "--check":
            # Leave the earlier check of the original twelve files intact.
            for name in ("source_groups.json", "source_means.csv", "source_contrasts.csv",
                         "revision_scope.csv", "revision_effects.csv"):
                path = public / name
                check(path.parent == public and path.resolve() == path and path.is_file())
                results[name] = digest(path.read_bytes())
                if name.endswith(".csv"):
                    path.rename(root / name)

    for module in (changes, studies):
        stack.enter_context(patch.object(module, "ROOT", public))
    stack.enter_context(patch.object(earlier, "frame", divided))
    stack.enter_context(patch.object(earlier.delta, "run", read_all))
    earlier.work(root, stack)
    check(steps == ["--record-scope", "--record", "--check-scope", "--check"] and len(results) == 5)
    check(digest(encode({p.name: digest(p.read_bytes()) for p in public.glob("*.csv")})) ==
          "ab60ec4d7ef2da18814251db3267a35f0875ce32e0d82059d76ab957aa475869")
    print("additional synthetic artifacts", len(results), digest(encode(results)))


if __name__ == "__main__":
    with TemporaryDirectory() as folder, ExitStack() as stack:
        apply(Path(folder).resolve(), stack)
