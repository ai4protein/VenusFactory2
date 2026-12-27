"""Resolve the frozen catalog sources without modifying their files."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
CATALOG = HERE.parent/"catalog-review"
ENGINE = HERE.parents[2]/"src"/"agent"/"scientist"/"evidence_lab"
sys.path.insert(1,str(CATALOG))


def original(name):
    if name not in ("pilot","sample"):
        raise ValueError("Unsupported study module")
    spec = spec_from_file_location("catalog_"+name,CATALOG/(name+".py"))
    result = module_from_spec(spec)
    spec.loader.exec_module(result)
    return result
