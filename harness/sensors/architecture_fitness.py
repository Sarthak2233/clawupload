#!/usr/bin/env python3
import os
import re
import sys

# Define architectural layers from top to bottom
LA_CLI = "cli"
LA_PIPELINES = "pipelines"
LA_SERVICES = "services"
LA_CORE_UTILS = "core_utils"

# Map directories to layers
LAYER_MAP = {
    "cli": LA_CLI,
    "control_api": LA_CLI,
    "scheduler": LA_CLI,
    "pipelines": LA_PIPELINES,
    "services": LA_SERVICES,
    "core": LA_CORE_UTILS,
    "utils": LA_CORE_UTILS,
}

# Define layer order (lower index = higher layer)
LAYER_ORDER = [LA_CLI, LA_PIPELINES, LA_SERVICES, LA_CORE_UTILS]

def get_layer_of_file(filepath):
    # Relative path from the app/ directory
    parts = os.path.relpath(filepath, "app").split(os.sep)
    if not parts or parts[0] == ".":
        return None
    if parts[0] == "main.py":
        return LA_CLI
    
    first_dir = parts[0]
    return LAYER_MAP.get(first_dir)

def parse_imports(filepath):
    imports = []
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    # Regex for "import x" and "from x import y"
    import_re = re.compile(r"^\s*(?:import|from)\s+([a-zA-Z0-9_\.]+)", re.MULTILINE)
    for match in import_re.finditer(content):
        module_name = match.group(1)
        imports.append(module_name)
    return imports

# Whitelisted exceptions for legacy code imports (to avoid violating zero-touch policy)
WHITELISTS = {
    "app/core/config.py": ["services.youtube.auth"],
    "app/services/queue/tasks.py": ["pipelines.shorts_pipeline"],
}

def check_architecture():
    violations = []
    app_dir = os.path.abspath("app")

    if not os.path.isdir(app_dir):
        print("ERROR: app directory not found. Must run from project root.")
        sys.exit(1)

    for root, _, files in os.walk(app_dir):
        for file in files:
            if not file.endswith(".py"):
                continue
            
            filepath = os.path.join(root, file)
            current_layer = get_layer_of_file(filepath)
            if not current_layer:
                continue

            imported_modules = parse_imports(filepath)
            for imp in imported_modules:
                # Check if it imports from app modules
                # e.g., "core.config" or "services.audio" or "app.core.config"
                parts = imp.split(".")
                if parts[0] == "app" and len(parts) > 1:
                    imported_top_level = parts[1]
                else:
                    imported_top_level = parts[0]

                imported_layer = LAYER_MAP.get(imported_top_level)
                if not imported_layer:
                    continue

                # Check layering violation: current layer index must be <= imported layer index
                # (since dependencies must flow downwards: CLI -> Pipelines -> Services -> Core/Utils)
                curr_idx = LAYER_ORDER.index(current_layer)
                imp_idx = LAYER_ORDER.index(imported_layer)

                if curr_idx > imp_idx:
                    rel_file = os.path.relpath(filepath)
                    
                    # Bypass check if imported module is whitelisted for this file
                    allowed_imports = WHITELISTS.get(rel_file, [])
                    is_whitelisted = False
                    for allowed in allowed_imports:
                        if imp.startswith(allowed):
                            is_whitelisted = True
                            break
                    
                    if not is_whitelisted:
                        violations.append({
                            "file": rel_file,
                            "current_layer": current_layer,
                            "imported_layer": imported_layer,
                            "imported_module": imp,
                        })

    return violations

def main():
    print("Executing Architecture Layering Fitness Sensor...")
    violations = check_architecture()
    
    if violations:
        print("\n\x1b[31;1m=== ARCHITECTURAL LAYERING VIOLATIONS DETECTED ===\x1b[0m")
        for v in violations:
            print(f"\n\x1b[33;1mWHAT:\x1b[0m File '{v['file']}' violates layering boundary.")
            print(f"      It belongs to layer '{v['current_layer']}' but imports module '{v['imported_module']}' (layer '{v['imported_layer']}').")
            print(f"\x1b[34;1mWHY:\x1b[0m Class architecture requires that dependencies only flow downwards:")
            print(f"     cli/scheduler -> pipelines -> services -> core/utils.")
            print(f"     Upwards imports violate modular separation of concerns.")
            print(f"\x1b[32;1mFIX:\x1b[0m Refactor the code. Avoid importing {v['imported_module']} inside {v['file']}.")
            print(f"     Move common values to core/utils, or inject dependencies dynamically.")
        sys.exit(1)
    else:
        print("\n\x1b[32;1m✔ Architecture Layering Fitness Checks: Passed\x1b[0m")
        sys.exit(0)

if __name__ == "__main__":
    main()
