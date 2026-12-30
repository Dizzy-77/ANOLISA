# Copyright 2026 Alibaba Cloud
# Licensed under the Apache License, Version 2.0.

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1] / "assets/scripts/audit_prompt_disclosure.py"
)


@pytest.fixture
def audit() -> ModuleType:
    spec = importlib.util.spec_from_file_location("audit_added_lines", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_added_lines_count_plus_prefixed_code_inside_hunks(audit: ModuleType) -> None:
    patch = (
        "diff --git a/counter.c b/counter.c\n"
        "--- a/counter.c\n"
        "+++ b/counter.c\n"
        "@@ -1,2 +1,2 @@\n"
        " int main(void) {\n"
        "+    ++counter;\n"
        "+    ++other();\n"
        "-    return 0;\n"
        "+    return counter;\n"
        " }\n"
        "diff --git a/other.py b/other.py\n"
        "--- a/other.py\n"
        "+++ b/other.py\n"
        "@@ -0,0 +1,2 @@\n"
        "+def other():\n"
        "+    return 1\n"
    )
    assert audit.added_lines(patch) == [
        "++counter;",
        "++other();",
        "return counter;",
        "def other():",
        "return 1",
    ]


def test_added_lines_skip_file_headers_before_hunks(audit: ModuleType) -> None:
    patch = (
        "diff --git a/x.py b/x.py\n"
        "--- a/x.py\n"
        "+++ b/x.py\n"
        "@@ -0,0 +1 @@\n"
        "+return x\n"
    )
    assert audit.added_lines(patch) == ["return x"]


def test_added_lines_accept_diffs_without_git_header(audit: ModuleType) -> None:
    patch = "--- a/x.py\n+++ b/x.py\n@@ -0,0 +1 @@\n+++i;\n"
    assert audit.added_lines(patch) == ["++i;"]


def test_added_lines_accept_plus_header_like_additions_after_a_hunk(
    audit: ModuleType,
) -> None:
    patch = (
        "diff --git a/x.py b/x.py\n"
        "--- a/x.py\n"
        "+++ b/x.py\n"
        "@@ -1 +1,2 @@\n"
        " context\n"
        "+++ b/example path.py\n"
    )
    assert audit.added_lines(patch) == ["++ b/example path.py"]


def test_added_lines_drop_short_trivia_inside_hunks(audit: ModuleType) -> None:
    patch = (
        "diff --git a/x.py b/x.py\n"
        "--- a/x.py\n"
        "+++ b/x.py\n"
        "@@ -1 +1,4 @@\n"
        " }\n"
        "++\n"
        "+  {\n"
        "+pass\n"
    )
    assert audit.added_lines(patch) == ["pass"]
