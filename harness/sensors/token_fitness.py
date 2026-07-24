#!/usr/bin/env python3
import os
import re
import sys

# Regexes for hex colors, rgb, and rgba declarations
HEX_COLOR_RE = re.compile(r"#(?:[a-fA-F0-9]{3,4}){1,2}\b")
RGB_COLOR_RE = re.compile(r"\brgba?\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*(?:,\s*[0-9\.]+\s*)?\)")

def is_line_custom_property_definition(line):
    # Matches --my-color: #ffffff or --my-color: rgba(...)
    # Checks if there's a custom variable declaration '--' before ':'
    stripped = line.strip()
    return stripped.startswith("--") and ":" in stripped

def check_file(filepath):
    violations = []
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    is_html = filepath.endswith(".html")
    in_style_tag = False

    for idx, line in enumerate(lines, 1):
        stripped = line.strip()

        # Simple HTML style tag tracking
        if is_html:
            if "<style" in stripped:
                in_style_tag = True
                continue
            if "</style" in stripped:
                in_style_tag = False
                continue

        # If inside a style block or is a CSS file
        if not is_html or in_style_tag:
            if is_line_custom_property_definition(line):
                continue
            
            # Check for hex colors
            for match in HEX_COLOR_RE.finditer(line):
                violations.append({
                    "line": idx,
                    "content": stripped,
                    "matched": match.group(0),
                    "type": "Raw Hex Code"
                })

            # Check for RGB/RGBA colors
            for match in RGB_COLOR_RE.finditer(line):
                violations.append({
                    "line": idx,
                    "content": stripped,
                    "matched": match.group(0),
                    "type": "Raw RGB/RGBA Color"
                })
        
        # Check inline style attributes in HTML (e.g. style="background: #fff")
        if is_html:
            style_attr_match = re.search(r'style\s*=\s*"([^"]*)"', line)
            if style_attr_match:
                style_content = style_attr_match.group(1)
                if HEX_COLOR_RE.search(style_content) or RGB_COLOR_RE.search(style_content):
                    violations.append({
                        "line": idx,
                        "content": stripped,
                        "matched": style_content,
                        "type": "Inline Hex/RGB Styling"
                    })

    return violations

def check_design_tokens():
    violations = []
    docs_dir = os.path.abspath("docs")

    if not os.path.isdir(docs_dir):
        # Gracefully exit if docs directory doesn't exist
        print("INFO: 'docs' directory not found. Skipping CSS token sensor.")
        return []

    for root, _, files in os.walk(docs_dir):
        for file in files:
            if not (file.endswith(".html") or file.endswith(".css")):
                continue
            
            filepath = os.path.join(root, file)
            file_violations = check_file(filepath)
            for v in file_violations:
                violations.append({
                    "file": os.path.relpath(filepath),
                    **v
                })
                
    return violations

def main():
    print("Executing Visual Design Token Compliance Fitness Sensor...")
    violations = check_design_tokens()
    
    if violations:
        print("\n\x1b[31;1m=== DESIGN TOKEN COMPLIANCE VIOLATIONS DETECTED ===\x1b[0m")
        for v in violations:
            print(f"\n\x1b[33;1mWHAT:\x1b[0m File '{v['file']}' (Line {v['line']}) contains raw styling parameter '{v['matched']}'.")
            print(f"      Code: {v['content']}")
            print(f"\x1b[34;1mWHY:\x1b[0m Visual guidelines require that all layout properties, sizes, and colors")
            print(f"     must utilize standardized CSS variable tokens (e.g. var(--accent-cyan)) for design consistency.")
            print(f"\x1b[32;1mFIX:\x1b[0m Refactor. Define the color as a custom token at the :root and use the var() wrapper.")
        sys.exit(1)
    else:
        print("\n\x1b[32;1m✔ Design Token Fitness Checks: Passed\x1b[0m")
        sys.exit(0)

if __name__ == "__main__":
    main()
