---
name: Verification Pipeline Skill
description: Guides agents through running verify.sh pre-commit loops and resolving fitness sensor alerts.
---

# Pre-Commit Verification Pipeline

All agents must run the validation pipeline before concluding.

## 1. Running The Gate
Deploy validation sensors from repository root:
```bash
bash harness/verify.sh
```

## 2. Resolving Sensory Flags
- **Architecture sensor**: Analyzes Python cross-talk and layers.
- **Design Token sensor**: Verifies CSS variables inside HTML and styles.
- **Unit testing (pytest)**: Executes test files.

Read sensor outputs closely (reports follow **WHAT / WHY / FIX** syntax) and correct any violations.
