---
name: Test-Driven Development (TDD) Skill
description: System workflow instructing agents on Red-Green-Refactor, pytest setup, and boundary mocking.
---

# Test-Driven Development (TDD) Skill

Use this skill folder to master first-test implementation patterns in ClawUpload codebase.

## 1. Directory Structure
```
tests/
  ├── __init__.py
  ├── conftest.py          # Shared fixtures, global mock setups
  ├── test_config.py       # Config validation tests
  └── test_services/       # Individual service testing
```

## 2. Red-Green-Refactor Execution
1. **Red**: Define a new test in the appropriate test module matching your design inputs before creating the production code. Run it and ensure it fails:
   ```bash
   pytest tests/test_my_feature.py
   ```
2. **Green**: Write the minimum amount of coding in `app/` to satisfy the test requirements. Re-run and check success.
3. **Refactor**: Clean up implementation details while ensuring imports rules are respected.

## 3. Strict Mocking Guidelines
- Third-party connectors (Redis, OpenRouter Client, Google YouTube endpoints) must be mocked using explicit pytest fixtures.
- To avoid mock creep, never mock database layer structures or core state machines.
