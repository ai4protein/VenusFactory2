"""Search platform models without loading model weights or input schemas into prompts."""
from copy import deepcopy

from mcp_tools.models.platform_catalog import official_cards
from mcp_tools.tools.capability_policy import canonical, model_tools
from mcp_tools.tools.runtime_tool_policy import is_tool_allowed
from .matching import query_groups, relevance
from mcp_tools.models.catalog_snapshot import catalog_snapshot


@catalog_snapshot
def platform_models(query="", names=None):
    """Return bounded-search metadata; callers paginate. Availability is checked live."""
    mounted = None
    if names is not None:
        mounted = {}
        for name in names:
            mounted.setdefault(canonical(name), set()).add(name)
    groups = query_groups(query)
    results = []
    for card in official_cards():
        if not card.get("available"):
            continue
        tools = set()
        for name in model_tools(card):
            if not is_tool_allowed(name):
                continue
            if mounted is None:
                tools.add(name)
            else:
                exposed = mounted.get(canonical(name), set())
                # Return a callable name on this surface. Direct native and
                # public MCP handles may differ while sharing an admin switch.
                tools.update({name} if name in exposed else exposed)
        if not tools:
            continue
        title = card["name"]
        text = " ".join(str(card.get(k, "")) for k in
                        ("name", "description", "model", "task", "dataset", "category", "family"))
        score = relevance(groups, title, text)
        if score is None:
            continue
        # Selector hints are not an execution contract. Read the actual tool schema next.
        selection = {k: card[k] for k in ("model", "task", "dataset", "repository") if card.get(k)}
        results.append((score, card["id"], {
            "kind": "platform_model", "entry_id": card["id"], "name": title,
            "description": str(card.get("description", ""))[:180],
            "category": card["category"], "model_family": card.get("family", card.get("model_type", "platform")),
            "tools": sorted(tools), "selection": selection,
        }))
    return results


def describe_model_choices(tool_name, input_schema, requested=()):
    """Bind current catalog choices to one selected tool's declared interface.

    Only description calls use this function. Search does not load schemas, and
    these selector hints never replace invocation-time permission checks.
    """
    result = {"inputSchema": deepcopy(input_schema)}
    live_models = {
        card["entry_id"]: card for _, _, card in platform_models("", [tool_name])
    }
    wanted = requested or list(live_models.values())
    properties = result["inputSchema"].get("properties", {})
    options = []
    selector_fields = {
        "model": ("model_name", "model"),
        "dataset": ("dataset_name", "dataset"),
        "task": ("task",),
    }
    for candidate in wanted[:20]:
        live = live_models.get(candidate["entry_id"])
        if not live:
            continue
        selection = live["selection"]
        preset = {}
        for field, keys in selector_fields.items():
            if field not in selection:
                continue
            for key in keys:
                if key in properties and (
                    not properties[key].get("enum")
                    or selection[field] in properties[key]["enum"]
                ):
                    preset[key] = selection[field]
                    break
        options.append({"name": candidate["name"], "arguments": preset})
    factory_prediction = canonical(tool_name) == "predict_protein_function"
    if not options and not factory_prediction:
        return result, set()

    selector_keys = {
        key for option in options for key in option["arguments"]
        if key in {"model_name", "model", "dataset_name", "dataset"}
    }
    if factory_prediction:
        # A named catalog choice needs its dataset; a private adapter does not.
        selector_keys.discard("dataset")
        if "model_name" in properties:
            selector_keys.add("model_name")
        if requested and "dataset" in properties:
            selector_keys.add("dataset")
    for key in selector_keys:
        properties[key].pop("default", None)
        properties[key]["description"] = (
            "Explicit model/dataset selector. Use the selected matching_models arguments; "
            "there is no implicit model choice."
        )
        required = result["inputSchema"].setdefault("required", [])
        if key not in required:
            required.append(key)
    result.update(
        scientific_inputs=[
            key for key in result["inputSchema"].get("required", []) if key not in selector_keys
        ],
        model_count=len(wanted),
        matching_models=options,
        selection_rule=(
            "Use matching_models for model selectors. Ask only for missing scientific_inputs. "
            "Fields absent from inputSchema.required are optional and may be omitted."
        ),
    )
    if factory_prediction:
        result["selection_rule"] += (
            " This catalog selection cannot be replaced by adapter_path."
            if requested else
            " For an existing private adapter, specify model_name and adapter_path, and omit dataset."
        )
    if len(wanted) > len(options):
        result["more_models"] = "Search by the requested model name to narrow the catalog."
    return result, selector_keys
