//! Unauthenticated S01 health check, retained independently from the dev-only workspace transport.

use std::time::Duration;

#[derive(serde::Deserialize)]
struct Health {
    status: String,
}

#[derive(Debug, serde::Serialize)]
pub struct HealthFailure {
    code: &'static str,
}

#[tauri::command(rename = "backend_status")]
pub async fn backend_health_status() -> Result<bool, HealthFailure> {
    let client = reqwest::Client::builder()
        .no_proxy()
        .connect_timeout(Duration::from_millis(700))
        .timeout(Duration::from_millis(1400))
        .redirect(reqwest::redirect::Policy::none())
        .build()
        .map_err(|_| HealthFailure {
            code: "backend_unavailable",
        })?;
    let response = client
        .get("http://127.0.0.1:8765/health")
        .send()
        .await
        .map_err(|_| HealthFailure {
            code: "backend_unavailable",
        })?;
    let health: Health = response
        .error_for_status()
        .map_err(|_| HealthFailure {
            code: "backend_unavailable",
        })?
        .json()
        .await
        .map_err(|_| HealthFailure {
            code: "backend_unavailable",
        })?;
    if health.status == "ok" {
        Ok(true)
    } else {
        Err(HealthFailure {
            code: "backend_unavailable",
        })
    }
}
