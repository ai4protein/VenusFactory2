"""Static cross-layer contracts. These checks require no service or model packages."""

import ast
import unittest
from pathlib import Path


TOOLS = Path(__file__).resolve().parents[2] / "mcp_tools" / "tools"
AGENT_ONLY = {
    "download_hpa_protein_by_gene",
    "download_hpa_subcellular_location_by_gene",
    "download_hpa_tissue_expression_by_gene",
    "download_hpa_single_cell_type_by_gene",
    "download_hpa_blood_expression_by_gene",
}


def registrations(group, layer):
    """Read decorators without importing providers or mounting a server."""
    file = TOOLS / group / ("tools_" + layer + ".py")
    functions = ast.parse(file.read_text(encoding="utf-8"), filename=str(file)).body
    entries = {}
    routes = set()
    for fn in functions:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not fn.decorator_list:
            continue
        first, *others = fn.decorator_list
        binding = ast.unparse(first.func)
        if layer == "api":
            if binding not in ("router.get", "router.post"):
                raise AssertionError(f"Unknown binding {binding} on {fn.name}")
            route = (binding, ast.literal_eval(first.args[0]))
            if route in routes:
                raise AssertionError(f"Duplicate route {route}")
            routes.add(route)
            # FastAPI must register the already guarded handler.
            guard, = [d for d in others if ast.unparse(d.func) == "guard_operation"]
            name = ast.literal_eval(guard.args[0])
        elif layer == "mcp" and binding == "mcp.tool":
            name = ast.literal_eval(next(k.value for k in first.keywords if k.arg == "name"))
        elif layer == "agent" and binding == "tool":
            name = ast.literal_eval(first.args[0])
        else:
            raise AssertionError(f"Unexpected decorator on {fn.name}")
        if name in entries:
            raise AssertionError(f"Duplicate {layer} name {name}")
        entries[name] = fn
    return entries


class AdapterContracts(unittest.TestCase):
    def test_each_database_binding_delegates_to_one_known_operation(self):
        agent = registrations("database", "agent")
        http = registrations("database", "api")
        mcp = registrations("database", "mcp")
        self.assertTrue(http)
        self.assertEqual(set(agent) - AGENT_ONLY, set(http))
        self.assertEqual(set(agent) - set(http), AGENT_ONLY)
        targets = []
        for layer, bindings in (("agent", agent), ("api", http), ("mcp", mcp)):
            for name, fn in bindings.items():
                with self.subTest(layer=layer, name=name):
                    calls = [node.func.id for line in fn.body for node in ast.walk(line)
                             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                             and node.func.id in agent]
                    if layer == "mcp":
                        # External MCP names may intentionally be shorter.
                        self.assertEqual(len(calls), 1)
                        targets.append(calls[0])
                    else:
                        self.assertEqual(calls, [name])
        self.assertCountEqual(targets, http.keys())

    def test_search_operations_are_consistent_across_entrypoints(self):
        http = registrations("search", "api")
        self.assertTrue(http)
        for layer in ("agent", "mcp"):
            self.assertEqual(set(http), set(registrations("search", layer)))

    def test_research_tool_factories_match_mcp_names(self):
        # Most Agent tools here are constructed by factory calls, not decorators.
        entries = list(registrations("research", "agent"))
        file = TOOLS / "research" / "tools_agent.py"
        for assignment in ast.parse(file.read_text(encoding="utf-8"), filename=str(file)).body:
            if not isinstance(assignment, ast.Assign) or not isinstance(assignment.value, ast.Call):
                continue
            call = assignment.value
            factory = ast.unparse(call.func)
            if factory == "shared_tool":
                entries.append(ast.literal_eval(call.args[0]))
            elif factory == "StructuredTool.from_function":
                entries.append(ast.literal_eval(next(k.value for k in call.keywords if k.arg == "name")))
        self.assertTrue(entries)
        self.assertCountEqual(entries, registrations("research", "mcp").keys())


if __name__ == "__main__":
    unittest.main()
