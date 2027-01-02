"""Recompute the public assessment results from monthly totals. No model or XML needed."""
import argparse
from pathlib import Path
import sys

FOLDER = Path(__file__).resolve().parents[3] / "docs" / "rsi" / "assessment-changes"
STATISTICS = "d2ccebc6db5558f890155427d71a5e8d5b57443dcc22ac92b77f9478947b93f7"
RESOURCES = "66670a348e22d3512a31e3e12289a22f6deeaba055fb3dddb235a22da48d75b8"
BOUNDS = "312368a5c667f53b2fede97d95180be12df770f28c71168552c7f5c913b59057"
LAST_ERROR = "fe8cb18413c577217d8cb5f45442cb095adb118f7b655a4460d3aa5c392c0a8c"
BUDGET = "64894e6f2792b2fc239e2e3b85a2d435af4ee228d2ca59f069dcd8857374d3ee"
CONDITIONAL = "809401aa80260f65de0dac97f203da36433ceae5484c52aa855fe2aa2f990a66"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resample", action="store_true", help="Recompute all intervals using NumPy.")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Use ordinary Python with assertions enabled.")
    sys.path.insert(0, str(FOLDER))
    import editions as e
    import readback
    import observation_response as response

    e.need(e.HERE == FOLDER)
    sys.addaudithook(e.offline)
    changed, attempts, snapshots, criteria = readback.audit(STATISTICS, RESOURCES, BOUNDS, LAST_ERROR)
    costs = e.document(FOLDER / "budget.lock", BUDGET)
    e.need(costs["statistics"] == STATISTICS and costs["usage"] == RESOURCES and costs["draws"] == 50000)
    files = ("TOKEN_BUDGETS.md", "budget_paths.py", "budget_report.py", "test_budgets.py")
    e.need(costs["scripts"] == e.ledger(FOLDER/f for f in files))
    for f in ("budget_curve.csv", "budget_gains.csv"):
        e.read(FOLDER/f, costs["files"][f])
    summary = e.document(FOLDER / "conditional.lock", CONDITIONAL)
    e.need(summary["statistics"] == STATISTICS and summary["draws"] == 50000)
    base = e.document(response.PROOF, summary["response"])
    e.need(base["scripts"] == response.methods() and base["vectors"] == 662400)
    e.need(base["cases"] == 180 and base["manuscripts"] == 230)
    limits = e.document(FOLDER / "separation.lock", BOUNDS)
    e.need(base["replay"] == limits["replay"] and base["predictions"] == limits["predictions"])
    response.validate(base["counts"], 230)
    for f in ("response_cells.csv", "response_means.csv", "response_gains.csv"):
        e.read(FOLDER/f, summary["files"][f])
    if args.resample:
        try:
            import report_scores
            import budget_report
            import conditional_gain
        except ModuleNotFoundError as err:
            if err.name != "numpy":
                raise
            parser.error("Run --resample without -S in a Python environment with NumPy.")
        e.need(report_scores.check_public(STATISTICS) == STATISTICS)
        e.need(conditional_gain.publish(STATISTICS, summary["response"], "--public") == CONDITIONAL)
        e.need(budget_report.release(STATISTICS, RESOURCES, False) == BUDGET)
    print("Later manuscripts, changed, stable", 230, changed, 230-changed)
    print("Writing requests, valid, invalid, measured tokens", attempts["n"],
          attempts["status"].get("valid", 0), attempts["status"].get("invalid_expression", 0),
          attempts["tokens"]["total_tokens"]["total"])
    print("Provider confirmations of model, effort and cost", attempts["confirmed_model"],
          attempts["confirmed_effort"], attempts["n"]-attempts["missing_cost"])
    print("Paired feedback, adaptation gain, adjusted forecast loss, decision loss, procedure loss")
    for g in range(1, 6):
        values = snapshots[f"paired.G{g}"]["scores"]
        print(f"G{g}", *(f"{values[k]:.6f}" for k in ("A", "D", "J", "E")))
    for name in ("learning", "decisions", "procedure", "credit", "order"):
        result = criteria[name]
        verdict = "supported" if result["supported"] else "criteria unmet"
        print(name, f"{result['met']}/{result['required']}", verdict)
    print("Checked the main estimates, pre-outcome bounds and signatures of the supplementary tables.")
    if args.resample:
        print("Reproduced intervals and sensitivity checks, including feedback and token budget comparisons, with 50,000 draws.")
    else:
        print("To reproduce intervals, run the same script without -S and with --resample.")
    print("Source article matching and provider records require the private archive.")


if __name__ == "__main__":
    main()
