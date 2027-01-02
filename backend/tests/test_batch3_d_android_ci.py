"""The Android contract CI job is manual, uses tasks and tests that exist, and matches the Android build's versions."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
ANDROID = ROOT / "android"
WORKFLOW = ROOT / ".github" / "workflows" / "android-contract.yml"


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text("utf-8"))


def _steps() -> list[dict]:
    return _workflow()["jobs"]["contract-conformance"]["steps"]


def test_manual_trigger_only_and_read_only():
    wf = _workflow()
    assert list(wf[True]) == ["workflow_dispatch"]  # YAML 1.1 reads the key `on` as True
    assert wf["permissions"] == {"contents": "read"}


def test_failures_are_not_hidden_and_no_secrets_are_used():
    text = WORKFLOW.read_text("utf-8")
    assert "continue-on-error" not in text and "secrets." not in text
    gradle = [s["run"] for s in _steps() if "gradlew" in s.get("run", "")]
    assert gradle == [
        "sh ./gradlew --no-daemon :core:network:verifyContractPin",
        "sh ./gradlew --no-daemon :core:network:testDebugUnitTest",
    ]
    assert not any("if" in s for s in _steps())
    assert not any(flag in c for c in gradle for flag in (" -x ", "--exclude-task", "--tests"))


def test_tasks_and_test_classes_exist():
    build = (ANDROID / "core" / "network" / "build.gradle.kts").read_text("utf-8")
    assert 'tasks.register<VerifyContractPinTask>("verifyContractPin")' in build
    assert "rova.android.library" in build  # provides testDebugUnitTest
    tests = ANDROID / "core" / "network" / "src" / "test" / "kotlin" / "com" / "rova" / "core" / "network" / "contract"
    assert (tests / "ContractConformanceTest.kt").is_file() and (tests / "ResponseDecodingTest.kt").is_file()


def test_versions_match_the_android_build():
    java = next(s for s in _steps() if s.get("uses", "").startswith("actions/setup-java"))["with"]["java-version"]
    assert java.split() == ["17", "21"]
    assert "toolchainVersion=21" in (ANDROID / "gradle" / "gradle-daemon-jvm.properties").read_text("utf-8")
    logic = ANDROID / "build-logic" / "convention"
    assert "JavaVersion.VERSION_21" in (logic / "build.gradle.kts").read_text("utf-8")
    sdk = (logic / "src" / "main" / "kotlin" / "com" / "rova" / "buildlogic" / "RovaBuild.kt").read_text("utf-8")
    assert "const val COMPILE = 37\n" in sdk and "const val COMPILE_MINOR = 2\n" in sdk
    assert "JavaVersion.VERSION_17" in sdk
    assert any("platforms;android-37.2" in s.get("run", "") for s in _steps())
    wrapper = (ANDROID / "gradle" / "wrapper" / "gradle-wrapper.properties").read_text("utf-8")
    assert "gradle-9.6.0-" in wrapper


def test_documented_activation_states_the_mismatch():
    pin = (ANDROID / "contract" / "CONTRACT_PIN").read_text("utf-8")
    doc = (ROOT / "docs" / "android" / "CONTRACT_COORDINATION.md").read_text("utf-8")
    assert "android-contract.yml" in doc
    if "version=0.12.0" in pin:
        assert "Current state: incompatible" in doc
