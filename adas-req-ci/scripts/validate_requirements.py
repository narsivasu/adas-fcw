#!/usr/bin/env python3
"""
ADAS Requirements Validator
---------------------------
Validates ADAS requirement YAML files and their traceability to test files.

Checks:
  1. Valid YAML           - every requirement/test file parses
  2. Required fields      - mandatory fields exist and are not empty
  3. Naming convention    - requirement_id matches ADAS-<FEATURE>-<NUMBER>
  4. Valid status         - status is one of the allowed values
  5. Unique IDs           - no duplicate requirement_id across files
  6. Safety traceability  - safety_relevant requirements have linked tests
  7. Test file exists     - every linked test file exists in the repo
  8. Test covers req      - linked test lists the requirement in verified_requirements

Usage:
  python scripts/validate_requirements.py
  python scripts/validate_requirements.py --requirements-dir requirements --repo-root .

Exit code 0 = all checks passed, 1 = one or more checks failed.
"""

import argparse
import re
import sys
from pathlib import Path

import yaml

REQUIRED_FIELDS = [
    "requirement_id",
    "title",
    "description",
    "owner",
    "status",
    "verification_method",
]
VALID_STATUSES = {"draft", "in_review", "approved", "deprecated"}
VALID_VERIFICATION_METHODS = {
    "simulation",
    "vehicle_test",
    "hil_test",
    "sil_test",
    "review",
    "analysis",
}
REQUIREMENT_ID_PATTERN = re.compile(r"^ADAS-[A-Z]+-[0-9]+$")


class Validator:
    def __init__(self, requirements_dir: Path, repo_root: Path):
        self.requirements_dir = requirements_dir
        self.repo_root = repo_root
        self.errors: list[str] = []
        self.seen_ids: dict[str, Path] = {}
        self.files_checked = 0

    # ---------- helpers ----------
    def error(self, file: Path, rule: str, message: str) -> None:
        self.errors.append(f"[FAIL] {file} | {rule} | {message}")

    def load_yaml(self, path: Path):
        try:
            with path.open("r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as exc:
            self.error(path, "VALID_YAML", f"Invalid YAML: {exc}")
            return None
        if not isinstance(data, dict):
            self.error(path, "VALID_YAML", "File must contain a YAML mapping (key: value)")
            return None
        return data

    # ---------- main ----------
    def run(self) -> int:
        if not self.requirements_dir.is_dir():
            print(f"[FAIL] Requirements directory not found: {self.requirements_dir}")
            return 1

        files = sorted(
            list(self.requirements_dir.rglob("*.yaml"))
            + list(self.requirements_dir.rglob("*.yml"))
        )
        if not files:
            print(f"[FAIL] No requirement files found in {self.requirements_dir}")
            return 1

        for path in files:
            self.files_checked += 1
            self.validate_requirement(path)

        return self.report()

    def validate_requirement(self, path: Path) -> None:
        req = self.load_yaml(path)
        if req is None:
            return

        # 2. Required fields
        for field in REQUIRED_FIELDS:
            value = req.get(field)
            if value is None or (isinstance(value, (str, list)) and len(value) == 0):
                self.error(path, "REQUIRED_FIELD", f"Missing or empty field '{field}'")

        req_id = req.get("requirement_id")

        # 3. Naming convention
        if req_id and not REQUIREMENT_ID_PATTERN.match(str(req_id)):
            self.error(
                path,
                "NAMING_CONVENTION",
                f"requirement_id '{req_id}' must match ADAS-<FEATURE>-<NUMBER> (e.g. ADAS-LKA-001)",
            )

        # 4. Valid status
        status = req.get("status")
        if status and status not in VALID_STATUSES:
            self.error(
                path,
                "VALID_STATUS",
                f"status '{status}' is invalid. Allowed: {sorted(VALID_STATUSES)}",
            )

        # Verification methods must be a list of known values
        methods = req.get("verification_method")
        if methods:
            if not isinstance(methods, list):
                self.error(path, "VERIFICATION_METHOD", "verification_method must be a list")
            else:
                for m in methods:
                    if m not in VALID_VERIFICATION_METHODS:
                        self.error(
                            path,
                            "VERIFICATION_METHOD",
                            f"Unknown verification method '{m}'. Allowed: {sorted(VALID_VERIFICATION_METHODS)}",
                        )

        # 5. Unique IDs
        if req_id:
            if req_id in self.seen_ids:
                self.error(
                    path,
                    "UNIQUE_ID",
                    f"Duplicate requirement_id '{req_id}' (already defined in {self.seen_ids[req_id]})",
                )
            else:
                self.seen_ids[req_id] = path

        # 6. Safety traceability
        linked_tests = req.get("linked_tests") or []
        if not isinstance(linked_tests, list):
            self.error(path, "LINKED_TESTS", "linked_tests must be a list")
            linked_tests = []

        if req.get("safety_relevant") is True and not linked_tests and status != "deprecated":
            self.error(
                path,
                "SAFETY_TRACEABILITY",
                "safety_relevant requirement must have at least one linked test",
            )

        # 7 & 8. Linked tests exist and cover the requirement
        for test_ref in linked_tests:
            self.validate_linked_test(path, req_id, test_ref)

    def validate_linked_test(self, req_path: Path, req_id, test_ref: str) -> None:
        test_path = self.repo_root / test_ref

        # 7. Test file exists
        if not test_path.is_file():
            self.error(req_path, "TEST_FILE_EXISTS", f"Linked test not found: {test_ref}")
            return

        test = self.load_yaml(test_path)
        if test is None:
            return

        # 8. Test covers requirement
        verified = test.get("verified_requirements") or []
        if req_id and req_id not in verified:
            self.error(
                req_path,
                "TEST_COVERS_REQUIREMENT",
                f"{test_ref} does not list '{req_id}' in verified_requirements",
            )

    def report(self) -> int:
        print("=" * 70)
        print("ADAS Requirements Validation Report")
        print("=" * 70)
        print(f"Requirement files checked : {self.files_checked}")
        print(f"Unique requirement IDs    : {len(self.seen_ids)}")
        print(f"Errors found              : {len(self.errors)}")
        print("-" * 70)

        if self.errors:
            for e in self.errors:
                print(e)
            print("-" * 70)
            print("RESULT: FAILED")
            return 1

        print("RESULT: PASSED - all requirements are valid and traceable")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate ADAS requirement files.")
    parser.add_argument("--requirements-dir", default="requirements", help="Folder with requirement YAML files")
    parser.add_argument("--repo-root", default=".", help="Repository root used to resolve linked_tests paths")
    args = parser.parse_args()

    validator = Validator(Path(args.requirements_dir), Path(args.repo_root))
    return validator.run()


if __name__ == "__main__":
    sys.exit(main())
