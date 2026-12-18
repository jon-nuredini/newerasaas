# EXP-001: Genesis feasibility experiment

The experiment investigates a Windows Tauri shell, a React UI and a loopback FastAPI test service using synthetic data. It is disposable and does not implement production identity, tenancy, business data, billing, AI orchestration, or a hosted service. The only provider currently implemented is a deterministic mock.

Acceptance: demonstrate actual desktop launch and local backend communication; verify streaming, cancellation, errors and recovery; reject invalid structured definitions and unauthorized native operations; measure packaging and runtime behavior. Local inference requires a real pre-existing runtime and model, not a mock. All unobserved or incomplete criteria are blocked and cannot be inferred from compilation or unit tests.

The test service is a stand-in only. It does not claim security suitable for a production deployment. Paid cloud requests, API keys, large model downloads and system-wide installs are outside scope.
