# ADAS Requirements CI

A lightweight CI pipeline that automatically validates ADAS (Advanced Driver Assistance Systems) requirements and their traceability to test cases.

Every push and pull request to `main` runs a GitHub Actions workflow that checks the requirement YAML files. The build fails if any requirement is incomplete, inconsistent, or not traceable to a test.

## Why this project

In automotive development, every safety-relevant requirement must be traceable to verification evidence. Doing this manually is slow and error-prone. This repository automates the basic checks so problems are caught at pull-request time, before they reach `main`.

## Repository structure

```text
adas-requirements-ci/
├── requirements/
│   └── adas/
│       └── lane-keeping.yaml          # ADAS requirement files
├── tests/
│   └── lka/
│       └── test_corrective_steering.yaml   # Test case files
├── scripts/
│   └── validate_requirements.py       # Validation script
├── .github/
│   └── workflows/
│       └── adas-requirements-ci.yml   # GitHub Actions workflow
└── README.md
```

## Validation rules

| Rule ID | Check | Fails when |
|---|---|---|
| `VALID_YAML` | File parses as YAML | Syntax error or file is not a key-value mapping |
| `REQUIRED_FIELD` | Mandatory fields exist | `requirement_id`, `title`, `description`, `owner`, `status`, or `verification_method` is missing or empty |
| `NAMING_CONVENTION` | ID format | `requirement_id` does not match `ADAS-<FEATURE>-<NUMBER>` (e.g. `ADAS-LKA-001`) |
| `VALID_STATUS` | Allowed status | Status is not `draft`, `in_review`, `approved`, or `deprecated` |
| `VERIFICATION_METHOD` | Known methods | Method is not one of `simulation`, `vehicle_test`, `hil_test`, `sil_test`, `review`, `analysis` |
| `UNIQUE_ID` | No duplicates | Two files use the same `requirement_id` |
| `SAFETY_TRACEABILITY` | Safety coverage | `safety_relevant: true` but no `linked_tests` |
| `TEST_FILE_EXISTS` | Test file present | A path in `linked_tests` does not exist |
| `TEST_COVERS_REQUIREMENT` | Two-way traceability | Linked test does not list the requirement in `verified_requirements` |

## Requirement file format

```yaml
requirement_id: ADAS-LKA-001
title: Lane Keeping Assist shall provide corrective steering
description: >
  When the vehicle approaches an unintended lane departure and lane markings
  are clearly visible, the Lane Keeping Assist feature shall provide
  corrective steering support.
feature: Lane Keeping Assist
domain: ADAS
priority: high
safety_relevant: true
owner: adas-lka-team
status: draft
verification_method:
  - simulation
  - vehicle_test
linked_tests:
  - tests/lka/test_corrective_steering.yaml
acceptance_criteria:
  - The system detects unintended lane departure.
  - The system provides corrective steering support.
```

## Test file format

```yaml
test_id: TEST-LKA-002
title: Verify corrective steering support
verified_requirements:
  - ADAS-LKA-001
test_type: simulation
preconditions:
  - Vehicle is traveling above 60 km/h.
  - Lane markings are clearly visible.
steps:
  - Simulate unintended lane departure.
  - Observe corrective steering command.
expected_result: Corrective steering support is provided.
```

## Run locally

Requires Python 3.10 or newer.

```bash
pip install pyyaml
python scripts/validate_requirements.py
```

Optional arguments:

```bash
python scripts/validate_requirements.py --requirements-dir requirements --repo-root .
```

### Example: passing run

```text
======================================================================
ADAS Requirements Validation Report
======================================================================
Requirement files checked : 1
Unique requirement IDs    : 1
Errors found              : 0
----------------------------------------------------------------------
RESULT: PASSED - all requirements are valid and traceable
```

### Example: failing run

```text
[FAIL] requirements/adas/bad.yaml | REQUIRED_FIELD | Missing or empty field 'owner'
[FAIL] requirements/adas/bad.yaml | NAMING_CONVENTION | requirement_id 'adas-acc-1' must match ADAS-<FEATURE>-<NUMBER> (e.g. ADAS-LKA-001)
[FAIL] requirements/adas/bad.yaml | VALID_STATUS | status 'done' is invalid. Allowed: ['approved', 'deprecated', 'draft', 'in_review']
[FAIL] requirements/adas/bad.yaml | SAFETY_TRACEABILITY | safety_relevant requirement must have at least one linked test
[FAIL] requirements/adas/dup.yaml | TEST_FILE_EXISTS | Linked test not found: tests/lka/missing.yaml
----------------------------------------------------------------------
RESULT: FAILED
```

The script exits with code `0` on success and `1` on failure, which is what makes the CI job pass or fail.

## CI pipeline

The workflow in `.github/workflows/adas-requirements-ci.yml` runs on:

- every push to `main`
- every pull request targeting `main`

Steps: checkout code, set up Python, install `pyyaml`, run the validator.

## How to contribute a requirement

1. Create a branch: `git checkout -b add-acc-requirement`
2. Add a requirement file in `requirements/adas/`
3. Add or update the linked test file in `tests/`
4. Run the validator locally
5. Commit and push: `git push origin add-acc-requirement`
6. Open a pull request and confirm the CI check is green

## Try breaking it

To see the CI catch errors, open a pull request that:

- removes `owner` from a requirement
- sets `status: done`
- links a test file that does not exist
- copies a requirement with the same `requirement_id`

Each one should fail with a clear message naming the file and rule.

## Next steps

- Add unit tests for the validator with `pytest`
- Generate a traceability report (requirement to test matrix) as a CI artifact
- Add a pre-commit hook so errors are caught before pushing
- Recreate the same pipeline in Jenkins with a `Jenkinsfile`
