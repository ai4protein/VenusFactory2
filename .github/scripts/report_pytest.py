"""Show failing pytest cases as annotations on the GitHub Actions run."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--include-skipped", action="store_true")
    args = parser.parse_args()
    if not args.report.is_file():
        return
    tags = {"failure", "error"}
    if args.include_skipped:
        tags.add("skipped")
    for case in ET.parse(args.report).iter("testcase"):
        issue = next((node for node in case if node.tag in tags), None)
        if issue is None:
            continue
        lines = (issue.text or "").splitlines()
        reason = next((line[2:].strip() for line in lines if line.startswith("E ")), issue.get("message", ""))
        message = f"{case.get('classname', '')}.{case.get('name', '')} - {reason}"[:550]
        print("::error::" + message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A"))


if __name__ == "__main__":
    main()
