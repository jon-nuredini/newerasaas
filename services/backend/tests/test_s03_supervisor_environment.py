"""Cloud credential boundary tests for the Windows S04 development supervisor."""

from tools.s04_dev_supervisor import backend_process_environment, tauri_process_environment
from tools.run_local_validation import validation_environment


def test_backend_validation_runner_strips_provider_credentials_and_routing():
    child = validation_environment(
        {
            "OPENAI_API_KEY": "synthetic-key-not-for-use",
            "S03_CLOUD_EXECUTION_ENABLED": "1",
            "S03_OPENAI_MODEL": "synthetic-model",
            "S03_DETERMINISTIC_PROVIDER": "1",
            "S03_EVALUATION_SCENARIO_IDS": "S02-E025",
            "PATH": "synthetic-path",
        },
        "synthetic-restricted-postgres-dsn",
    )

    assert "OPENAI_API_KEY" not in child
    assert "S03_CLOUD_EXECUTION_ENABLED" not in child
    assert "S03_OPENAI_MODEL" not in child
    assert "S03_DETERMINISTIC_PROVIDER" not in child
    assert "S03_EVALUATION_SCENARIO_IDS" not in child
    assert child["S02_TEST_ADMIN_DSN"] == "synthetic-restricted-postgres-dsn"
    assert child["S02_REQUIRE_POSTGRES"] == "1"


def test_cloud_key_is_removed_from_child_environments_and_enablement_is_backend_only():
    source = {
        "OPENAI_API_KEY": "synthetic-key-not-for-use",
        "S03_CLOUD_EXECUTION_ENABLED": "1",
        "S03_OPENAI_MODEL": "synthetic-model",
        "S03_EVALUATION_SCENARIO_IDS": "S02-E025",
        "S04_DEV_BOOTSTRAP_SECRET": "synthetic-bootstrap-secret",
        "S02_TEST_AUTH_KEY": "synthetic-test-auth-secret",
        "PATH": "synthetic-path",
    }

    backend = backend_process_environment(source)
    tauri = tauri_process_environment(source)

    assert backend["S03_OPENAI_MODEL"] == "synthetic-model"
    assert backend["S03_CLOUD_EXECUTION_ENABLED"] == "1"
    assert backend["S03_EVALUATION_SCENARIO_IDS"] == "S02-E025"
    assert "OPENAI_API_KEY" not in tauri
    assert "OPENAI_API_KEY" not in backend
    assert "S03_OPENAI_MODEL" not in tauri
    assert "S03_CLOUD_EXECUTION_ENABLED" not in tauri
    assert "S03_EVALUATION_SCENARIO_IDS" not in tauri
    assert "S04_DEV_BOOTSTRAP_SECRET" not in backend
    assert "S02_TEST_AUTH_KEY" not in backend
    assert "S04_DEV_BOOTSTRAP_SECRET" not in tauri
    assert "S02_TEST_AUTH_KEY" not in tauri


def test_cloud_environment_is_removed_when_any_enablement_value_is_missing():
    backend = backend_process_environment({
        "OPENAI_API_KEY": "synthetic-key-not-for-use",
        "S03_CLOUD_EXECUTION_ENABLED": "1",
        "PATH": "synthetic-path",
    })
    assert "OPENAI_API_KEY" not in backend
    assert "S03_CLOUD_EXECUTION_ENABLED" not in backend
    assert "S03_OPENAI_MODEL" not in backend


def test_cloud_enablement_never_passes_the_provider_key_to_backend_process_environment():
    backend = backend_process_environment({
        "OPENAI_API_KEY": "synthetic-key-not-for-use",
        "S03_CLOUD_EXECUTION_ENABLED": "1",
        "S03_OPENAI_MODEL": "synthetic-model",
        "PATH": "synthetic-path",
    })
    assert "OPENAI_API_KEY" not in backend
    assert backend["S03_CLOUD_EXECUTION_ENABLED"] == "1"


def test_deterministic_provider_mode_is_backend_only_and_never_needs_a_key():
    source = {
        "S03_DETERMINISTIC_PROVIDER": "1",
        "OPENAI_API_KEY": "synthetic-key-not-for-use",
        "PATH": "synthetic-path",
    }
    backend = backend_process_environment(source)
    tauri = tauri_process_environment(source)
    assert backend["S03_DETERMINISTIC_PROVIDER"] == "1"
    assert "OPENAI_API_KEY" not in backend
    assert "S03_DETERMINISTIC_PROVIDER" not in tauri
