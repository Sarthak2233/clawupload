#!/usr/bin/env python3
import os
import re
import sys

# Regexes for hex colors, rgb, rgba declarations, and transition: all
HEX_COLOR_RE = re.compile(r"#(?:[a-fA-F0-9]{3,4}){1,2}\b")
RGB_COLOR_RE = re.compile(r"\brgba?\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*(?:,\s*[0-9\.]+\s*)?\)")
TRANSITION_ALL_RE = re.compile(r"\btransition\s*:\s*all\b", re.IGNORECASE)


def is_line_custom_property_definition(line):
    stripped = line.strip()
    return stripped.startswith("--") and ":" in stripped


def check_file(filepath, allow_custom_props=True, forbid_transition_all=False):
    violations = []
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    is_html = filepath.endswith(".html")
    in_style_tag = False

    for idx, line in enumerate(lines, 1):
        stripped = line.strip()

        if is_html:
            if "<style" in stripped:
                in_style_tag = True
                continue
            if "</style" in stripped:
                in_style_tag = False
                continue

        if not is_html or in_style_tag:
            if forbid_transition_all and TRANSITION_ALL_RE.search(line):
                violations.append({
                    "line": idx,
                    "content": stripped,
                    "matched": "transition: all",
                    "type": "Disallowed Transition All",
                })

            if allow_custom_props and is_line_custom_property_definition(line):
                continue

            for match in HEX_COLOR_RE.finditer(line):
                violations.append({
                    "line": idx,
                    "content": stripped,
                    "matched": match.group(0),
                    "type": "Raw Hex Code",
                })

            for match in RGB_COLOR_RE.finditer(line):
                violations.append({
                    "line": idx,
                    "content": stripped,
                    "matched": match.group(0),
                    "type": "Raw RGB/RGBA Color",
                })

        if is_html:
            style_attr_match = re.search(r'style\s*=\s*"([^"]*)"', line)
            if style_attr_match:
                style_content = style_attr_match.group(1)
                if HEX_COLOR_RE.search(style_content) or RGB_COLOR_RE.search(style_content):
                    violations.append({
                        "line": idx,
                        "content": stripped,
                        "matched": style_content,
                        "type": "Inline Hex/RGB Styling",
                    })

    return violations


def check_design_tokens():
    violations = []

    docs_dir = os.path.abspath("docs")
    if os.path.isdir(docs_dir):
        for root, _, files in os.walk(docs_dir):
            for file in files:
                if not (file.endswith(".html") or file.endswith(".css")):
                    continue
                filepath = os.path.join(root, file)
                for v in check_file(filepath, allow_custom_props=True, forbid_transition_all=False):
                    violations.append({"file": os.path.relpath(filepath), **v})
    else:
        print("INFO: 'docs' directory not found. Skipping docs token scan.")

    client_src = os.path.abspath(os.path.join("client", "src"))
    tokens_file = os.path.abspath(os.path.join("client", "src", "styles", "tokens.css"))
    if os.path.isdir(client_src):
        for root, _, files in os.walk(client_src):
            for file in files:
                if not file.endswith(".css"):
                    continue
                filepath = os.path.join(root, file)
                is_tokens = os.path.abspath(filepath) == tokens_file
                for v in check_file(
                    filepath,
                    allow_custom_props=is_tokens,
                    forbid_transition_all=True,
                ):
                    violations.append({"file": os.path.relpath(filepath), **v})

    return violations


def main():
    print("Executing Visual Design Token Compliance Fitness Sensor...")
    violations = check_design_tokens()

    if violations:
        print("\n\x1b[31;1m=== DESIGN TOKEN COMPLIANCE VIOLATIONS DETECTED ===\x1b[0m")
        for v in violations:
            print(f"\n\x1b[33;1mWHAT:\x1b[0m File '{v['file']}' (Line {v['line']}) contains raw styling parameter '{v['matched']}'.")
            print(f"      Code: {v['content']}")
            print(f"\x1b[34;1mWHY:\x1b[0m Visual guidelines require CSS variable tokens defined in tokens.css and explicit property transitions.")
            print(f"\x1b[32;1mFIX:\x1b[0m Refactor to use var(--token) from tokens.css and list explicit CSS transition properties.")
        sys.exit(1)
    else:
        print("\n\x1b[32;1m✔ Design Token Fitness Checks: Passed\x1b[0m")
        sys.exit(0)


if __name__ == "__main__":
    main()
