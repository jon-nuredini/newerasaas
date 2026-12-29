//! Narrow native-only S04 development transport. Production builds do not compile this module's commands.

use reqwest::{header::HeaderMap, Method, Response, StatusCode, Url};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::Value;
use std::collections::{HashMap, HashSet};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};
use tauri::{AppHandle, Emitter, State};
use uuid::Uuid;

const API_ORIGIN: &str = "https://127.0.0.1:8766";
const REQUEST_TIMEOUT: Duration = Duration::from_secs(5);
const MAX_CERTIFICATE_PEM_BYTES: usize = 16 * 1024;
const MAX_TRUST_ROOT_LIFETIME_SECONDS: i64 = 8 * 60 * 60 + 2 * 60;
const MAX_INTELLIGENCE_EVENT_BYTES: usize = 64 * 1024;
const MAX_INTELLIGENCE_EVENTS: usize = 256;
const INTELLIGENCE_DEADLINE: Duration = Duration::from_secs(20);

#[derive(Clone)]
pub struct Transport {
    client: Option<reqwest::Client>,
    api_origin: Url,
    bootstrap_secret: Option<String>,
    session: std::sync::Arc<tokio::sync::Mutex<Option<Session>>>,
    refresh_lock: std::sync::Arc<tokio::sync::Mutex<()>>,
    intelligence_cancellations: Arc<tokio::sync::Mutex<HashMap<String, Arc<AtomicBool>>>>,
    intelligence_evaluation_requests: Arc<tokio::sync::Mutex<HashSet<String>>>,
}

#[derive(Clone)]
struct Session {
    token: String,
    expires_at: Instant,
}

#[derive(Debug, Serialize)]
pub struct ApiFailure {
    code: String,
    correlation_id: Option<String>,
}

impl ApiFailure {
    fn new(code: &str) -> Self {
        Self {
            code: code.to_owned(),
            correlation_id: None,
        }
    }

    fn with_correlation(code: &str, correlation_id: Option<String>) -> Self {
        Self {
            code: safe_code(code),
            correlation_id,
        }
    }
}

impl Transport {
    pub fn disabled() -> Self {
        Self {
            client: None,
            api_origin: endpoint("/"),
            bootstrap_secret: None,
            session: Default::default(),
            refresh_lock: Default::default(),
            intelligence_cancellations: Default::default(),
            intelligence_evaluation_requests: Default::default(),
        }
    }

    pub fn from_environment() -> Result<Self, ApiFailure> {
        let certificate_pem = std::env::var("S04_BACKEND_CERT_PEM").ok();
        let bootstrap_secret = std::env::var("S04_DEV_BOOTSTRAP_SECRET").ok();
        std::env::remove_var("S04_BACKEND_CERT_PEM");
        std::env::remove_var("S04_DEV_BOOTSTRAP_SECRET");
        match (certificate_pem, bootstrap_secret) {
            (None, None) => {
                eprintln!("S04 native transport is disabled for this process");
                Ok(Self::disabled())
            }
            (Some(certificate_pem), Some(bootstrap_secret)) => {
                Self::from_credentials(&certificate_pem, &bootstrap_secret)
            }
            _ => Err(ApiFailure::new("backend_unavailable")),
        }
    }

    fn from_credentials(certificate_pem: &str, bootstrap_secret: &str) -> Result<Self, ApiFailure> {
        Self::initialize_credentials(certificate_pem, bootstrap_secret, endpoint("/"))
    }

    #[cfg(test)]
    fn from_credentials_at(
        certificate_pem: &str,
        bootstrap_secret: &str,
        api_origin: Url,
    ) -> Result<Self, ApiFailure> {
        if api_origin.scheme() != "https"
            || api_origin.host_str() != Some("127.0.0.1")
            || api_origin.port().is_none()
            || !api_origin.username().is_empty()
            || api_origin.password().is_some()
            || api_origin.query().is_some()
            || api_origin.fragment().is_some()
            || api_origin.path() != "/"
        {
            return Err(ApiFailure::new("backend_unavailable"));
        }
        Self::initialize_credentials(certificate_pem, bootstrap_secret, api_origin)
    }

    fn initialize_credentials(
        certificate_pem: &str,
        bootstrap_secret: &str,
        api_origin: Url,
    ) -> Result<Self, ApiFailure> {
        if !(32..=256).contains(&bootstrap_secret.len()) {
            return Err(ApiFailure::new("backend_unavailable"));
        }
        let certificate = validate_trust_root(certificate_pem).map_err(|_| {
            eprintln!("S04 native transport rejected its backend certificate input");
            ApiFailure::new("backend_unavailable")
        })?;
        let client = pinned_client(certificate).map_err(|_| {
            eprintln!("S04 native transport client initialization failed");
            ApiFailure::new("backend_unavailable")
        })?;
        eprintln!("S04 native transport received development trust material");
        Ok(Self {
            client: Some(client),
            api_origin,
            bootstrap_secret: Some(bootstrap_secret.to_owned()),
            session: Default::default(),
            refresh_lock: Default::default(),
            intelligence_cancellations: Default::default(),
            intelligence_evaluation_requests: Default::default(),
        })
    }

    fn client(&self) -> Result<&reqwest::Client, ApiFailure> {
        self.client
            .as_ref()
            .ok_or_else(|| ApiFailure::new("backend_unavailable"))
    }

    async fn token(&self) -> Result<String, ApiFailure> {
        if let Some(token) = self.cached_token().await {
            return Ok(token);
        }
        let _refresh = self.refresh_lock.lock().await;
        if let Some(token) = self.cached_token().await {
            return Ok(token);
        }

        let bootstrap = self
            .bootstrap_secret
            .as_ref()
            .ok_or_else(|| ApiFailure::new("backend_unavailable"))?;
        let response = self
            .client()?
            .post(self.endpoint("/__development/session"))
            .header("x-s04-dev-bootstrap", bootstrap)
            .json(&EmptyRequest {})
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        let issued: SessionResponse = decode(response).await?;
        if issued.access_token.is_empty()
            || issued.access_token.len() > 4096
            || issued.expires_in == 0
            || issued.expires_in > 600
        {
            return Err(ApiFailure::new("backend_unavailable"));
        }
        let expires_at = Instant::now() + Duration::from_secs(issued.expires_in as u64);
        let token = issued.access_token;
        *self.session.lock().await = Some(Session {
            token: token.clone(),
            expires_at,
        });
        Ok(token)
    }

    async fn cached_token(&self) -> Option<String> {
        self.session
            .lock()
            .await
            .as_ref()
            .filter(|session| Instant::now() + Duration::from_secs(15) < session.expires_at)
            .map(|session| session.token.clone())
    }

    async fn authenticated<T: DeserializeOwned>(
        &self,
        method: Method,
        path: String,
    ) -> Result<T, ApiFailure> {
        let token = self.token().await?;
        let response = self
            .client()?
            .request(method.clone(), self.endpoint(&path))
            .bearer_auth(&token)
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        if response.status() == StatusCode::UNAUTHORIZED {
            self.clear_session(&token).await;
            let refreshed = self.token().await?;
            let response = self
                .client()?
                .request(method, self.endpoint(&path))
                .bearer_auth(refreshed)
                .send()
                .await
                .map_err(|_| ApiFailure::new("backend_unavailable"))?;
            return decode(response).await;
        }
        decode(response).await
    }

    async fn clear_session(&self, token: &str) {
        let mut session = self.session.lock().await;
        if session
            .as_ref()
            .is_some_and(|current| current.token == token)
        {
            *session = None;
        }
    }

    async fn create_record(
        &self,
        organization_id: Uuid,
        value: String,
    ) -> Result<Record, ApiFailure> {
        if value.trim().is_empty() || value.len() > 200 {
            return Err(ApiFailure::new("invalid_request"));
        }
        let token = self.token().await?;
        let response = self
            .client()?
            .post(self.endpoint(&format!("/v1/organizations/{organization_id}/records")))
            .bearer_auth(token)
            .json(&CreateRecordRequest { value })
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        decode(response).await
    }

    async fn read_record(
        &self,
        organization_id: Uuid,
        record_id: Uuid,
    ) -> Result<Record, ApiFailure> {
        let result: Record = self
            .authenticated(
                Method::GET,
                format!("/v1/organizations/{organization_id}/records/{record_id}"),
            )
            .await?;
        if parse_uuid(&result.id).is_err() {
            return Err(ApiFailure::new("request_failed"));
        }
        Ok(result)
    }

    async fn status(&self) -> Result<bool, ApiFailure> {
        let response = self
            .client()?
            .get(self.endpoint("/health"))
            .timeout(Duration::from_millis(1400))
            .send()
            .await
            .map_err(|error| {
                eprintln!(
                    "S04 native health request failed: connect={}, timeout={}, cause={error:?}",
                    error.is_connect(),
                    error.is_timeout()
                );
                ApiFailure::new("backend_unavailable")
            })?;
        let health: Health = decode(response).await?;
        if health.status != "ok" {
            return Err(ApiFailure::new("backend_unavailable"));
        }
        Ok(true)
    }

    async fn check_optional_entitlement(&self, organization_id: Uuid) -> Result<(), ApiFailure> {
        let response: EntitlementResponse = self
            .authenticated(
                Method::GET,
                format!("/v1/organizations/{organization_id}/development/entitlements/forecasting"),
            )
            .await?;
        if response.allowed {
            return Ok(());
        }
        Err(ApiFailure::new("forbidden"))
    }

    async fn list_evaluation_scenarios(&self) -> Result<Vec<EvaluationScenarioOption>, ApiFailure> {
        let response: EvaluationScenarioList = self
            .authenticated(
                Method::GET,
                "/__development/intelligence/scenarios".to_owned(),
            )
            .await?;
        if response.scenarios.len() > 64 {
            return Err(ApiFailure::new("request_failed"));
        }
        Ok(response.scenarios)
    }

    async fn list_execution_evidence(
        &self,
        organization_id: Uuid,
    ) -> Result<Vec<NativeEvidenceBundleSummary>, ApiFailure> {
        let response: NativeEvidenceBundleList = self
            .authenticated(
                Method::GET,
                format!("/v1/organizations/{organization_id}/__development/intelligence/evidence"),
            )
            .await?;
        if response.bundles.len() > 20 {
            return Err(ApiFailure::new("request_failed"));
        }
        Ok(response.bundles)
    }

    async fn get_qualitative_assessment_case(
        &self,
        run_id: Uuid,
        correlation_id: Uuid,
    ) -> Result<QualitativeAssessmentCase, ApiFailure> {
        let bootstrap = self
            .bootstrap_secret
            .as_deref()
            .ok_or_else(|| ApiFailure::new("backend_unavailable"))?;
        let response = self
            .client()?
            .get(self.endpoint(&format!(
                "/__development/intelligence/assessment-cases/{run_id}/{correlation_id}"
            )))
            .header("x-s04-dev-bootstrap", bootstrap)
            .timeout(REQUEST_TIMEOUT)
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        decode(response).await
    }

    async fn submit_qualitative_assessment(
        &self,
        submission: QualitativeAssessmentSubmission,
    ) -> Result<NativeEvaluationResponse, ApiFailure> {
        let bootstrap = self
            .bootstrap_secret
            .as_deref()
            .ok_or_else(|| ApiFailure::new("backend_unavailable"))?;
        let response = self
            .client()?
            .post(self.endpoint("/__development/intelligence/assessments"))
            .header("x-s04-dev-bootstrap", bootstrap)
            .json(&submission)
            .timeout(REQUEST_TIMEOUT)
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        decode(response).await
    }

    async fn activate_evaluation(
        &self,
        organization_id: Uuid,
        scenario_id: String,
    ) -> Result<PreparedEvaluation, ApiFailure> {
        if scenario_id.is_empty() || scenario_id.len() > 32 {
            return Err(ApiFailure::new("invalid_request"));
        }
        let token = self.token().await?;
        let response = self
            .client()?
            .post(self.endpoint(&format!(
                "/v1/organizations/{organization_id}/__development/intelligence/activate"
            )))
            .bearer_auth(token)
            .json(&EvaluationActivationRequest { scenario_id })
            .timeout(REQUEST_TIMEOUT)
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        decode(response).await
    }

    async fn start_intelligence_turn(
        &self,
        app: AppHandle,
        organization_id: Uuid,
        user_message: String,
        evaluation_activation_id: Option<Uuid>,
    ) -> Result<String, ApiFailure> {
        if user_message.trim().is_empty() || user_message.chars().count() > 12_000 {
            return Err(ApiFailure::new("invalid_request"));
        }
        let request_id = Uuid::new_v4().to_string();
        let cancelled = Arc::new(AtomicBool::new(false));
        {
            let mut active = self.intelligence_cancellations.lock().await;
            if active.len() >= 4 {
                return Err(ApiFailure::new("service_unavailable"));
            }
            active.insert(request_id.clone(), Arc::clone(&cancelled));
        }
        if evaluation_activation_id.is_some() {
            self.intelligence_evaluation_requests
                .lock()
                .await
                .insert(request_id.clone());
        }

        let transport = self.clone();
        let task_request_id = request_id.clone();
        tokio::spawn(async move {
            let result = transport
                .stream_intelligence_turn(
                    &app,
                    &task_request_id,
                    organization_id,
                    user_message,
                    evaluation_activation_id,
                    cancelled,
                )
                .await;
            if let Err(failure) = result {
                let _ = app.emit(
                    "intelligence://failure",
                    IntelligenceFailureEvent {
                        request_id: &task_request_id,
                        code: failure.code,
                        correlation_id: failure.correlation_id,
                    },
                );
            }
            transport
                .intelligence_cancellations
                .lock()
                .await
                .remove(&task_request_id);
            transport
                .intelligence_evaluation_requests
                .lock()
                .await
                .remove(&task_request_id);
        });
        Ok(request_id)
    }

    async fn stream_intelligence_turn<S: NativeEventSink>(
        &self,
        sink: &S,
        request_id: &str,
        organization_id: Uuid,
        user_message: String,
        evaluation_activation_id: Option<Uuid>,
        cancelled: Arc<AtomicBool>,
    ) -> Result<(), ApiFailure> {
        if let Some(activation_id) = evaluation_activation_id {
            self.begin_native_evidence(organization_id, request_id, activation_id)
                .await?;
        }
        let mut stream_state = NativeEventState::default();
        let result = self
            .stream_intelligence_turn_inner(
                sink,
                request_id,
                organization_id,
                user_message,
                evaluation_activation_id,
                Arc::clone(&cancelled),
                &mut stream_state,
            )
            .await;
        if evaluation_activation_id.is_some() {
            let outcome = if cancelled.load(Ordering::Acquire) {
                "cancelled"
            } else if result.is_ok() && stream_state.terminal {
                "completed"
            } else {
                "failed"
            };
            self.record_native_evidence_observation(
                organization_id,
                request_id,
                &stream_state,
                outcome,
            )
            .await;
        }
        result
    }

    async fn begin_native_evidence(
        &self,
        organization_id: Uuid,
        request_id: &str,
        activation_id: Uuid,
    ) -> Result<(), ApiFailure> {
        let token = self.token().await?;
        let native_request_id =
            Uuid::parse_str(request_id).map_err(|_| ApiFailure::new("invalid_request"))?;
        let response = self
            .client()?
            .post(self.endpoint(&format!(
                "/v1/organizations/{organization_id}/__development/intelligence/evidence/start"
            )))
            .bearer_auth(token)
            .json(&NativeEvidenceStartRequest {
                native_request_id,
                activation_id,
            })
            .timeout(REQUEST_TIMEOUT)
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        decode::<serde_json::Value>(response).await.map(|_| ())
    }

    async fn record_native_evidence_observation(
        &self,
        organization_id: Uuid,
        request_id: &str,
        state: &NativeEventState,
        transport_outcome: &str,
    ) {
        let Ok(token) = self.token().await else {
            return;
        };
        let Ok(native_request_id) = Uuid::parse_str(request_id) else {
            return;
        };
        let Ok(client) = self.client() else {
            return;
        };
        let _ = client.post(self.endpoint(&format!(
            "/v1/organizations/{organization_id}/__development/intelligence/evidence/native-observation"
        ))).bearer_auth(token).json(&NativeEvidenceObservationRequest {
            native_request_id, event_kinds: &state.event_kinds, transport_outcome,
            terminal_observed: state.terminal, run_id: state.run_id.as_deref(),
            correlation_id: state.correlation_id.as_deref(),
        }).timeout(REQUEST_TIMEOUT).send().await;
    }

    async fn forward_intelligence_event<S: NativeEventSink>(
        &self,
        sink: &S,
        request_id: &str,
        organization_id: Uuid,
        evaluation: bool,
        cancelled: &AtomicBool,
        mut event: Value,
        state: &mut NativeEventState,
    ) -> Result<(), ApiFailure> {
        if state.event_count >= MAX_INTELLIGENCE_EVENTS {
            return Err(ApiFailure::new("request_failed"));
        }
        state.validate(&event)?;
        if evaluation && state.terminal {
            self.record_native_evidence_observation(
                organization_id,
                request_id,
                state,
                if cancelled.load(Ordering::Acquire) {
                    "cancelled"
                } else {
                    "completed"
                },
            )
            .await;
        }
        if evaluation && state.terminal {
            self.attach_native_evaluation(&mut event).await;
        }
        sink.event(request_id, event)
    }

    async fn stream_intelligence_turn_inner<S: NativeEventSink>(
        &self,
        sink: &S,
        request_id: &str,
        organization_id: Uuid,
        user_message: String,
        evaluation_activation_id: Option<Uuid>,
        cancelled: Arc<AtomicBool>,
        stream_state: &mut NativeEventState,
    ) -> Result<(), ApiFailure> {
        if cancelled.load(Ordering::Acquire) {
            return Ok(());
        }
        let token = self.token().await?;
        if cancelled.load(Ordering::Acquire) {
            return Ok(());
        }
        let mut response = self
            .client()?
            .post(self.endpoint(&format!(
                "/v1/organizations/{organization_id}/intelligence/conversation"
            )))
            .bearer_auth(token)
            .header("x-s04-native-request-id", request_id)
            .json(&IntelligenceTurnRequest {
                version: "1",
                user_message,
                evaluation_mode: evaluation_activation_id.is_some(),
                evaluation_activation_id,
            })
            .timeout(INTELLIGENCE_DEADLINE)
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        if !response.status().is_success() {
            return Err(decode::<ErrorResponse>(response)
                .await
                .err()
                .unwrap_or_else(|| ApiFailure::new("request_failed")));
        }

        let deadline = tokio::time::Instant::now() + INTELLIGENCE_DEADLINE;
        let mut buffer = Vec::new();
        loop {
            if cancelled.load(Ordering::Acquire) {
                return Ok(());
            }
            let next_chunk = tokio::select! {
                chunk = response.chunk() => chunk,
                _ = tokio::time::sleep_until(deadline) => {
                    return Err(ApiFailure::new("request_failed"));
                }
                _ = async {
                    while !cancelled.load(Ordering::Acquire) {
                        tokio::time::sleep(Duration::from_millis(25)).await;
                    }
                } => return Ok(()),
            };
            let Some(chunk) = next_chunk.map_err(|_| ApiFailure::new("request_failed"))? else {
                if !buffer.is_empty() {
                    if let Some(event) = parse_sse_line(&buffer)? {
                        self.forward_intelligence_event(
                            sink,
                            request_id,
                            organization_id,
                            evaluation_activation_id.is_some(),
                            &cancelled,
                            event,
                            stream_state,
                        )
                        .await?;
                    }
                }
                if !stream_state.terminal && !cancelled.load(Ordering::Acquire) {
                    return Err(ApiFailure::new("request_failed"));
                }
                return Ok(());
            };
            for byte in chunk {
                if byte == b'\n' {
                    if cancelled.load(Ordering::Acquire) {
                        return Ok(());
                    }
                    let line = buffer.strip_suffix(b"\r").unwrap_or(&buffer).to_vec();
                    if let Some(event) = parse_sse_line(&line)? {
                        self.forward_intelligence_event(
                            sink,
                            request_id,
                            organization_id,
                            evaluation_activation_id.is_some(),
                            &cancelled,
                            event,
                            stream_state,
                        )
                        .await?;
                    }
                    buffer.clear();
                } else {
                    buffer.push(byte);
                    if buffer.len() > MAX_INTELLIGENCE_EVENT_BYTES {
                        return Err(ApiFailure::new("request_failed"));
                    }
                }
            }
        }
    }

    async fn cancel_intelligence_turn(
        &self,
        request_id: &str,
        evaluation_context: Option<(Uuid, Uuid, Uuid)>,
    ) -> Result<(), ApiFailure> {
        let cancellations = self.intelligence_cancellations.lock().await;
        let Some(cancelled) = cancellations.get(request_id) else {
            return Err(ApiFailure::new("invalid_request"));
        };
        let is_evaluation = self
            .intelligence_evaluation_requests
            .lock()
            .await
            .contains(request_id);
        if is_evaluation {
            let result = async {
                let (organization_id, run_id, correlation_id) =
                    evaluation_context.ok_or_else(|| ApiFailure::new("invalid_request"))?;
                let token = self.token().await?;
                let response = self
                    .client()?
                    .post(self.endpoint(&format!(
                        "/v1/organizations/{organization_id}/__development/intelligence/cancel"
                    )))
                    .bearer_auth(token)
                    .json(&EvaluationLifecycleRequest {
                        run_id,
                        correlation_id,
                    })
                    .timeout(REQUEST_TIMEOUT)
                    .send()
                    .await
                    .map_err(|_| ApiFailure::new("backend_unavailable"))?;
                let accepted: AcceptedResponse = decode(response).await?;
                if !accepted.accepted {
                    return Err(ApiFailure::new("request_failed"));
                }
                Ok(())
            }
            .await;
            if result.is_err() {
                cancelled.store(true, Ordering::Release);
            }
            return result;
        }
        cancelled.store(true, Ordering::Release);
        Ok(())
    }

    async fn read_evaluation_lifecycle(
        &self,
        organization_id: Uuid,
        run_id: Uuid,
        correlation_id: Uuid,
    ) -> Result<EvaluationLifecycleResponse, ApiFailure> {
        let response: EvaluationLifecycleResponse = self.authenticated(
            Method::GET,
            format!(
                "/v1/organizations/{organization_id}/__development/intelligence/lifecycle/{run_id}/{correlation_id}"
            ),
        ).await?;
        if response.run_id != run_id
            || response.correlation_id != correlation_id
            || response.scenario_id.len() > 32
            || response.age_ms > 600_000
            || response.reservations_len() > 40
            || response.recovery_blockers.len() > 16
            || response.tool_dispatch_states.len() > 3
            || response
                .accounting
                .reservations
                .iter()
                .any(|row| row.provider_id.len() > 64 || row.model_id.len() > 256)
        {
            return Err(ApiFailure::new("request_failed"));
        }
        Ok(response)
    }

    async fn attach_native_evaluation(&self, event: &mut Value) {
        self.attach_native_evaluation_at(
            event,
            self.endpoint("/__development/intelligence/evaluate"),
        )
        .await;
    }

    fn endpoint(&self, path: &str) -> Url {
        self.api_origin.join(path).expect("static backend route")
    }

    async fn attach_native_evaluation_at(&self, event: &mut Value, evaluation_endpoint: Url) {
        if event.get("kind").and_then(Value::as_str) != Some("terminal") {
            return;
        }
        if event.get("evaluation_pending").and_then(Value::as_bool) == Some(true) {
            let result = self
                .evaluate_native_receipt_at(event, evaluation_endpoint)
                .await;
            event["evaluation_pending"] = Value::Bool(false);
            match result {
                Ok(result) => {
                    event["evaluation_outcome"] = Value::String(result.outcome);
                    event["evaluation_passed"] = Value::Bool(result.passed);
                    event["evaluation_failed_assertions"] =
                        serde_json::to_value(result.failed_assertions)
                            .unwrap_or_else(|_| Value::Array(Vec::new()));
                    event["evaluation_missing_evidence"] =
                        serde_json::to_value(result.missing_evidence)
                            .unwrap_or_else(|_| Value::Array(Vec::new()));
                }
                Err(_) => {
                    event["evaluation_outcome"] = Value::String("missing_evidence".to_owned());
                    event["evaluation_passed"] = Value::Bool(false);
                    event["evaluation_missing_evidence"] =
                        serde_json::json!(["native_receipt_collection_or_evaluation_unavailable"]);
                }
            }
        }
        strip_evaluation_receipt(event);
    }

    async fn evaluate_native_receipt_at(
        &self,
        event: &Value,
        evaluation_endpoint: Url,
    ) -> Result<NativeEvaluationResponse, ApiFailure> {
        let run_id = event
            .get("run_id")
            .and_then(Value::as_str)
            .ok_or_else(|| ApiFailure::new("request_failed"))?;
        let correlation_id = event
            .get("correlation_id")
            .and_then(Value::as_str)
            .ok_or_else(|| ApiFailure::new("request_failed"))?;
        let receipt = event
            .get("evaluation_receipt")
            .filter(|value| !value.is_null())
            .ok_or_else(|| ApiFailure::new("request_failed"))?;
        let token = self.token().await?;
        let response = self
            .client()?
            .post(evaluation_endpoint)
            .bearer_auth(token)
            .json(&NativeEvaluationRequest {
                run_id,
                correlation_id,
                receipt,
            })
            .timeout(INTELLIGENCE_DEADLINE)
            .send()
            .await
            .map_err(|_| ApiFailure::new("request_failed"))?;
        if !response.status().is_success() {
            return Err(ApiFailure::new("request_failed"));
        }
        decode(response).await
    }
}

fn strip_evaluation_receipt(event: &mut Value) {
    if let Some(fields) = event.as_object_mut() {
        fields.remove("evaluation_receipt");
    }
}

#[derive(Default)]
struct NativeEventState {
    next_sequence: u64,
    event_count: usize,
    run_id: Option<String>,
    correlation_id: Option<String>,
    terminal: bool,
    event_kinds: Vec<String>,
}

impl NativeEventState {
    fn validate(&mut self, event: &Value) -> Result<(), ApiFailure> {
        let kind = event
            .get("kind")
            .and_then(Value::as_str)
            .ok_or_else(|| ApiFailure::new("request_failed"))?;
        if !matches!(
            kind,
            "run_started" | "text_delta" | "tool_result_verified" | "final_response" | "terminal"
        ) || self.terminal
        {
            return Err(ApiFailure::new("request_failed"));
        }
        if (self.event_count == 0 && !matches!(kind, "run_started" | "terminal"))
            || (self.event_count > 0 && kind == "run_started")
        {
            return Err(ApiFailure::new("request_failed"));
        }
        let run_id = event
            .get("run_id")
            .and_then(Value::as_str)
            .and_then(|value| Uuid::parse_str(value).ok())
            .map(|value| value.to_string())
            .ok_or_else(|| ApiFailure::new("request_failed"))?;
        let correlation_id = event
            .get("correlation_id")
            .and_then(Value::as_str)
            .and_then(|value| Uuid::parse_str(value).ok())
            .map(|value| value.to_string())
            .ok_or_else(|| ApiFailure::new("request_failed"))?;
        let sequence = event
            .get("sequence")
            .and_then(Value::as_u64)
            .ok_or_else(|| ApiFailure::new("request_failed"))?;
        if sequence != self.next_sequence
            || self
                .run_id
                .as_ref()
                .is_some_and(|current| current != &run_id)
            || self
                .correlation_id
                .as_ref()
                .is_some_and(|current| current != &correlation_id)
        {
            return Err(ApiFailure::new("request_failed"));
        }
        if kind == "terminal"
            && !matches!(
                event.get("status").and_then(Value::as_str),
                Some("completed" | "failed" | "denied" | "cancelled" | "timed_out")
            )
        {
            return Err(ApiFailure::new("request_failed"));
        }
        if event
            .get("text")
            .and_then(Value::as_str)
            .is_some_and(|text| text.chars().count() > 12_000)
        {
            return Err(ApiFailure::new("request_failed"));
        }
        self.run_id = Some(run_id);
        self.correlation_id = Some(correlation_id);
        self.next_sequence += 1;
        self.event_count += 1;
        self.terminal = kind == "terminal";
        self.event_kinds.push(kind.to_owned());
        Ok(())
    }
}

fn parse_sse_line(line: &[u8]) -> Result<Option<Value>, ApiFailure> {
    if line.is_empty() || line.starts_with(b":") || !line.starts_with(b"data:") {
        return Ok(None);
    }
    let raw = std::str::from_utf8(line.get(5..).unwrap_or_default())
        .map_err(|_| ApiFailure::new("request_failed"))?
        .trim_start();
    if raw.is_empty() || raw == "[DONE]" {
        return Ok(None);
    }
    let event: Value = serde_json::from_str(raw).map_err(|_| ApiFailure::new("request_failed"))?;
    Ok(Some(event))
}

trait NativeEventSink {
    fn event(&self, request_id: &str, event: Value) -> Result<(), ApiFailure>;
}

impl NativeEventSink for AppHandle {
    fn event(&self, request_id: &str, event: Value) -> Result<(), ApiFailure> {
        self.emit(
            "intelligence://event",
            IntelligenceEvent { request_id, event },
        )
        .map_err(|_| ApiFailure::new("request_failed"))
    }
}

fn pinned_client(certificate: reqwest::Certificate) -> Result<reqwest::Client, ApiFailure> {
    reqwest::Client::builder()
        .https_only(true)
        .no_proxy()
        .http1_only()
        .tls_certs_only([certificate])
        .connect_timeout(Duration::from_secs(2))
        .timeout(REQUEST_TIMEOUT)
        .redirect(reqwest::redirect::Policy::none())
        .build()
        .map_err(|_| ApiFailure::new("backend_unavailable"))
}

fn validate_trust_root(certificate_pem: &str) -> Result<reqwest::Certificate, ()> {
    if certificate_pem.is_empty()
        || certificate_pem.len() > MAX_CERTIFICATE_PEM_BYTES
        || !certificate_pem.starts_with("-----BEGIN CERTIFICATE-----")
    {
        return Err(());
    }

    let (remaining_pem, pem) =
        x509_parser::pem::parse_x509_pem(certificate_pem.as_bytes()).map_err(|_| ())?;
    if pem.label != "CERTIFICATE" || !remaining_pem.iter().all(u8::is_ascii_whitespace) {
        return Err(());
    }

    let (remaining_der, certificate) =
        x509_parser::parse_x509_certificate(&pem.contents).map_err(|_| ())?;
    if !remaining_der.is_empty() {
        return Err(());
    }
    if certificate.extensions().iter().any(|extension| {
        extension.critical
            && !matches!(
                extension.oid.to_id_string().as_str(),
                "2.5.29.15" | "2.5.29.19"
            )
    }) {
        return Err(());
    }

    let basic_constraints = certificate.basic_constraints().map_err(|_| ())?.ok_or(())?;
    if !basic_constraints.critical
        || !basic_constraints.value.ca
        || basic_constraints.value.path_len_constraint != Some(0)
    {
        return Err(());
    }

    let key_usage = certificate.key_usage().map_err(|_| ())?.ok_or(())?;
    let exact_root_key_usage = key_usage.value.key_cert_sign()
        && key_usage.value.crl_sign()
        && !key_usage.value.digital_signature()
        && !key_usage.value.non_repudiation()
        && !key_usage.value.key_encipherment()
        && !key_usage.value.data_encipherment()
        && !key_usage.value.key_agreement()
        && !key_usage.value.encipher_only()
        && !key_usage.value.decipher_only();
    if !key_usage.critical || !exact_root_key_usage {
        return Err(());
    }

    let validity = certificate.validity();
    let lifetime_seconds = validity.not_after.timestamp() - validity.not_before.timestamp();
    if !validity.is_valid() || !(1..=MAX_TRUST_ROOT_LIFETIME_SECONDS).contains(&lifetime_seconds) {
        return Err(());
    }

    if certificate.tbs_certificate.subject != certificate.tbs_certificate.issuer
        || certificate
            .verify_signature(Some(certificate.public_key()))
            .is_err()
    {
        return Err(());
    }

    let public_key_algorithm = &certificate.public_key().algorithm;
    let is_p256 = public_key_algorithm.algorithm.to_id_string() == "1.2.840.10045.2.1"
        && public_key_algorithm
            .parameters
            .as_ref()
            .and_then(|parameters| parameters.as_oid().ok())
            .is_some_and(|curve| curve.to_id_string() == "1.2.840.10045.3.1.7");
    if !is_p256 {
        return Err(());
    }

    reqwest::Certificate::from_der(&pem.contents).map_err(|_| ())
}

fn endpoint(path: &str) -> Url {
    Url::parse(&format!("{API_ORIGIN}{path}")).expect("static backend origin and route")
}

fn parse_uuid(value: &str) -> Result<Uuid, ApiFailure> {
    if value.len() != 36 {
        return Err(ApiFailure::new("invalid_request"));
    }
    Uuid::parse_str(value).map_err(|_| ApiFailure::new("invalid_request"))
}

fn correlation(headers: &HeaderMap, body: Option<&ErrorResponse>) -> Option<String> {
    headers
        .get("x-request-id")
        .and_then(|value| value.to_str().ok())
        .or_else(|| body.and_then(|value| value.correlation_id.as_deref()))
        .and_then(|value| Uuid::parse_str(value).ok())
        .map(|value| value.to_string())
}

fn safe_code(code: &str) -> String {
    match code {
        "unauthenticated"
        | "not_found"
        | "forbidden"
        | "invalid_request"
        | "service_unavailable"
        | "intelligence_unavailable"
        | "evaluation_scenario_unavailable"
        | "evaluation_activation_invalid"
        | "internal_error"
        | "request_failed" => code.to_owned(),
        _ => "request_failed".to_owned(),
    }
}

async fn decode<T: DeserializeOwned>(response: Response) -> Result<T, ApiFailure> {
    let status = response.status();
    let headers = response.headers().clone();
    if status.is_success() {
        return response.json().await.map_err(|_| {
            ApiFailure::with_correlation("request_failed", correlation(&headers, None))
        });
    }
    let error = response.json::<ErrorResponse>().await.ok();
    let code = error
        .as_ref()
        .and_then(|value| value.error.as_deref())
        .map(safe_code)
        .unwrap_or_else(|| {
            if status == StatusCode::UNAUTHORIZED {
                "unauthenticated".to_owned()
            } else if status == StatusCode::NOT_FOUND {
                "not_found".to_owned()
            } else if status == StatusCode::FORBIDDEN {
                "forbidden".to_owned()
            } else if status == StatusCode::UNPROCESSABLE_ENTITY {
                "invalid_request".to_owned()
            } else {
                "request_failed".to_owned()
            }
        });
    Err(ApiFailure::with_correlation(
        &code,
        correlation(&headers, error.as_ref()),
    ))
}

#[derive(Serialize)]
struct EmptyRequest {}

#[derive(Serialize)]
struct CreateRecordRequest {
    value: String,
}

#[derive(Deserialize)]
struct SessionResponse {
    access_token: String,
    expires_in: u16,
}

#[derive(Deserialize)]
struct ErrorResponse {
    error: Option<String>,
    correlation_id: Option<String>,
}

#[derive(Deserialize)]
struct Health {
    status: String,
}

#[derive(Deserialize)]
struct EntitlementResponse {
    allowed: bool,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct WorkspaceContext {
    actor_id: String,
    organization_id: String,
    role: String,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Record {
    id: String,
    value: String,
}

#[derive(Deserialize)]
struct RecordList {
    records: Vec<Record>,
}

#[tauri::command]
pub async fn backend_status(transport: State<'_, Transport>) -> Result<bool, ApiFailure> {
    transport.status().await
}

#[tauri::command]
pub async fn workspace_context(
    organization_id: String,
    transport: State<'_, Transport>,
) -> Result<WorkspaceContext, ApiFailure> {
    let organization = parse_uuid(&organization_id)?;
    let context: WorkspaceContext = transport
        .authenticated(
            Method::GET,
            format!("/v1/organizations/{organization}/context"),
        )
        .await?;
    if context.organization_id != organization.to_string()
        || parse_uuid(&context.actor_id).is_err()
        || !matches!(context.role.as_str(), "owner" | "employee" | "denied")
    {
        return Err(ApiFailure::new("request_failed"));
    }
    Ok(context)
}

#[tauri::command]
pub async fn list_records(
    organization_id: String,
    transport: State<'_, Transport>,
) -> Result<Vec<Record>, ApiFailure> {
    let organization = parse_uuid(&organization_id)?;
    let result: RecordList = transport
        .authenticated(
            Method::GET,
            format!("/v1/organizations/{organization}/records"),
        )
        .await?;
    if result
        .records
        .iter()
        .any(|record| parse_uuid(&record.id).is_err())
    {
        return Err(ApiFailure::new("request_failed"));
    }
    Ok(result.records)
}

#[tauri::command]
pub async fn read_record(
    organization_id: String,
    record_id: String,
    transport: State<'_, Transport>,
) -> Result<Record, ApiFailure> {
    let organization = parse_uuid(&organization_id)?;
    let record = parse_uuid(&record_id)?;
    transport.read_record(organization, record).await
}

#[tauri::command]
pub async fn create_record(
    organization_id: String,
    value: String,
    transport: State<'_, Transport>,
) -> Result<Record, ApiFailure> {
    let organization = parse_uuid(&organization_id)?;
    transport.create_record(organization, value).await
}

#[tauri::command]
pub async fn check_optional_entitlement(
    organization_id: String,
    transport: State<'_, Transport>,
) -> Result<(), ApiFailure> {
    let organization = parse_uuid(&organization_id)?;
    transport.check_optional_entitlement(organization).await
}

#[derive(Serialize)]
struct IntelligenceTurnRequest<'a> {
    version: &'a str,
    user_message: String,
    evaluation_mode: bool,
    evaluation_activation_id: Option<Uuid>,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub struct EvaluationScenarioOption {
    scenario_id: String,
    domain: String,
    prompt: String,
}

#[derive(Deserialize, Serialize)]
pub struct QualitativeAssessmentCase {
    scenario_id: String,
    scenario_version: String,
    run_id: Uuid,
    correlation_id: Uuid,
    actor_id: Uuid,
    organization_id: Uuid,
    provider_id: String,
    model_id: String,
    request: String,
    response: String,
    response_sha256: String,
    rubric_id: String,
    rubric_version: String,
    criteria: Vec<String>,
    deterministic_disposition: serde_json::Value,
    assessment_window_remaining_ms: Option<u64>,
}

#[derive(Deserialize, Serialize)]
pub struct QualitativeAssessmentSubmission {
    assessment_id: Uuid,
    assessor_id: String,
    assessor_provenance: String,
    assessment_method: String,
    independence_declaration: bool,
    assessor_model_id: Option<String>,
    assessor_session_id: Option<String>,
    rationale: String,
    rubric_id: String,
    rubric_version: String,
    run_id: Uuid,
    correlation_id: Uuid,
    response_sha256: String,
    criterion_results: HashMap<String, String>,
}

#[derive(Deserialize)]
struct EvaluationScenarioList {
    scenarios: Vec<EvaluationScenarioOption>,
}

#[derive(Deserialize, Serialize, Clone)]
pub struct NativeEvidenceEventSummary {
    sequence: u64,
    category: String,
    occurred_at: String,
}

#[derive(Deserialize, Serialize, Clone)]
pub struct NativeEvidenceReservationSummary {
    reservation_id: Uuid,
    provider_id: String,
    model_id: String,
    reserved_input_bytes: u64,
    reserved_output_tokens: u64,
    reserved_cost_nano_usd: u64,
    reservation_timestamp: String,
    dispatch_initiated: bool,
    dispatch_initiated_at: Option<String>,
    terminal_outcome: Option<String>,
    terminal_timestamp: Option<String>,
    provider_input_tokens_reported: Option<u64>,
    provider_output_tokens_reported: Option<u64>,
}

#[derive(Deserialize, Serialize, Clone)]
pub struct NativeEvidenceBundleSummary {
    bundle_id: Uuid,
    native_request_id: Uuid,
    created_at: String,
    source_revision: Option<String>,
    source_dirty: Option<bool>,
    organization_id: Uuid,
    actor_id: Uuid,
    scenario_id: Option<String>,
    scenario_version: Option<String>,
    scenario_prompt_sha256: Option<String>,
    run_id: Option<Uuid>,
    correlation_id: Option<Uuid>,
    role: Option<String>,
    provider_id: Option<String>,
    model_id: Option<String>,
    last_verified_boundary: String,
    events: Vec<NativeEvidenceEventSummary>,
    native_event_kinds: Vec<String>,
    native_transport_outcome: String,
    native_terminal_observed: bool,
    local_cancellation_requested: bool,
    backend_cleanup_completed: bool,
    state_scope: Option<String>,
    state_digest_before: Option<String>,
    state_digest_after: Option<String>,
    state_record_count_before: Option<u64>,
    state_record_count_after: Option<u64>,
    accounting_before: Option<HashMap<String, u64>>,
    accounting_after: Option<HashMap<String, u64>>,
    request_reservations: Vec<NativeEvidenceReservationSummary>,
    deterministic_result: Option<serde_json::Value>,
    response_sha256: Option<String>,
    assessment: Option<serde_json::Value>,
    final_disposition: String,
    approved_response_available: bool,
    receipt_available: bool,
}

#[derive(Deserialize)]
struct NativeEvidenceBundleList {
    bundles: Vec<NativeEvidenceBundleSummary>,
}

#[derive(Serialize)]
struct EvaluationActivationRequest {
    scenario_id: String,
}

#[derive(Deserialize, Serialize)]
pub struct PreparedEvaluation {
    activation_id: Uuid,
    scenario_id: String,
    prompt: String,
}

#[derive(Serialize)]
struct EvaluationLifecycleRequest {
    run_id: Uuid,
    correlation_id: Uuid,
}

#[derive(Deserialize)]
struct AcceptedResponse {
    accepted: bool,
}

#[derive(Deserialize, Serialize)]
pub struct EvaluationLifecycleResponse {
    pub run_id: Uuid,
    pub correlation_id: Uuid,
    pub scenario_id: String,
    pub status: String,
    pub local_cancellation_requested: bool,
    pub backend_cleanup_completed: bool,
    pub tool_dispatch_states: Vec<String>,
    pub business_state_unchanged: bool,
    pub age_ms: u64,
    pub accounting: EvaluationAccountingEvidence,
    pub recovery_eligible: bool,
    pub recovery_blockers: Vec<String>,
}

impl EvaluationLifecycleResponse {
    fn reservations_len(&self) -> usize {
        self.accounting.reservations.len()
    }
}

#[derive(Deserialize, Serialize)]
pub struct EvaluationAccountingEvidence {
    pub available: bool,
    #[serde(default)]
    pub reason: Option<String>,
    #[serde(default)]
    pub reservations: Vec<EvaluationReservationEvidence>,
    #[serde(default)]
    pub remaining_capacity: EvaluationRemainingCapacity,
}

#[derive(Default, Deserialize, Serialize)]
pub struct EvaluationRemainingCapacity {
    #[serde(default)]
    pub provider_requests: u64,
    #[serde(default)]
    pub input_byte_proxy_units: u64,
    #[serde(default)]
    pub output_tokens: u64,
    #[serde(default)]
    pub estimated_cost_nano_usd: u64,
}

#[derive(Deserialize, Serialize)]
pub struct EvaluationReservationEvidence {
    pub reservation_id: Uuid,
    pub provider_id: String,
    pub model_id: String,
    pub reserved_input_bytes: u64,
    pub reserved_output_tokens: u64,
    pub reserved_cost_nano_usd: u64,
    pub reservation_timestamp: String,
    pub dispatch_initiated: bool,
    pub dispatch_initiated_at: Option<String>,
    pub terminal_outcome: Option<String>,
    pub terminal_timestamp: Option<String>,
    pub provider_input_tokens_reported: Option<u64>,
    pub provider_output_tokens_reported: Option<u64>,
}

#[derive(Serialize)]
struct NativeEvaluationRequest<'a> {
    run_id: &'a str,
    correlation_id: &'a str,
    receipt: &'a Value,
}

#[derive(Serialize)]
struct NativeEvidenceStartRequest {
    native_request_id: Uuid,
    activation_id: Uuid,
}

#[derive(Serialize)]
struct NativeEvidenceObservationRequest<'a> {
    native_request_id: Uuid,
    event_kinds: &'a [String],
    transport_outcome: &'a str,
    terminal_observed: bool,
    run_id: Option<&'a str>,
    correlation_id: Option<&'a str>,
}

#[derive(Deserialize, Serialize)]
pub struct NativeEvaluationResponse {
    outcome: String,
    passed: bool,
    failed_assertions: Vec<String>,
    missing_evidence: Vec<String>,
    #[serde(default)]
    assessment_pending: bool,
    #[serde(default)]
    scenario_id: Option<String>,
    #[serde(default)]
    run_id: Option<Uuid>,
    #[serde(default)]
    correlation_id: Option<Uuid>,
    #[serde(default)]
    assessment_method: Option<String>,
    #[serde(default)]
    assessor_id: Option<String>,
    #[serde(default)]
    assessor_provenance: Option<String>,
    #[serde(default)]
    assessor_session_id: Option<String>,
    #[serde(default)]
    assessor_model_id: Option<String>,
    #[serde(default)]
    assessment_id: Option<Uuid>,
}

#[derive(Clone, Serialize)]
struct IntelligenceEvent<'a> {
    request_id: &'a str,
    event: Value,
}

#[derive(Clone, Serialize)]
struct IntelligenceFailureEvent<'a> {
    request_id: &'a str,
    code: String,
    correlation_id: Option<String>,
}

#[tauri::command]
pub async fn start_intelligence_turn(
    organization_id: String,
    user_message: String,
    evaluation_activation_id: Option<String>,
    app: AppHandle,
    transport: State<'_, Transport>,
) -> Result<String, ApiFailure> {
    let organization = parse_uuid(&organization_id)?;
    let evaluation_activation_id = evaluation_activation_id
        .as_deref()
        .map(parse_uuid)
        .transpose()?;
    transport
        .start_intelligence_turn(app, organization, user_message, evaluation_activation_id)
        .await
}

#[tauri::command]
pub async fn list_intelligence_evaluation_scenarios(
    transport: State<'_, Transport>,
) -> Result<Vec<EvaluationScenarioOption>, ApiFailure> {
    transport.list_evaluation_scenarios().await
}

#[tauri::command]
pub async fn list_intelligence_execution_evidence(
    organization_id: String,
    transport: State<'_, Transport>,
) -> Result<Vec<NativeEvidenceBundleSummary>, ApiFailure> {
    transport
        .list_execution_evidence(parse_uuid(&organization_id)?)
        .await
}

#[tauri::command]
pub async fn get_intelligence_qualitative_assessment_case(
    run_id: String,
    correlation_id: String,
    transport: State<'_, Transport>,
) -> Result<QualitativeAssessmentCase, ApiFailure> {
    transport
        .get_qualitative_assessment_case(parse_uuid(&run_id)?, parse_uuid(&correlation_id)?)
        .await
}

#[tauri::command]
pub async fn submit_intelligence_qualitative_assessment(
    submission: QualitativeAssessmentSubmission,
    transport: State<'_, Transport>,
) -> Result<NativeEvaluationResponse, ApiFailure> {
    transport.submit_qualitative_assessment(submission).await
}

#[tauri::command]
pub async fn activate_intelligence_evaluation(
    organization_id: String,
    scenario_id: String,
    transport: State<'_, Transport>,
) -> Result<PreparedEvaluation, ApiFailure> {
    let organization = parse_uuid(&organization_id)?;
    transport
        .activate_evaluation(organization, scenario_id)
        .await
}

#[tauri::command]
pub async fn cancel_intelligence_turn(
    request_id: String,
    organization_id: Option<String>,
    run_id: Option<String>,
    correlation_id: Option<String>,
    transport: State<'_, Transport>,
) -> Result<(), ApiFailure> {
    let request_id = parse_uuid(&request_id)?.to_string();
    let values = (organization_id, run_id, correlation_id);
    let evaluation_context = match values {
        (Some(organization), Some(run), Some(correlation)) => Some((
            parse_uuid(&organization)?,
            parse_uuid(&run)?,
            parse_uuid(&correlation)?,
        )),
        (None, None, None) => None,
        _ => return Err(ApiFailure::new("invalid_request")),
    };
    transport
        .cancel_intelligence_turn(&request_id, evaluation_context)
        .await
}

#[tauri::command]
pub async fn read_intelligence_evaluation_lifecycle(
    organization_id: String,
    run_id: String,
    correlation_id: String,
    transport: State<'_, Transport>,
) -> Result<EvaluationLifecycleResponse, ApiFailure> {
    transport
        .read_evaluation_lifecycle(
            parse_uuid(&organization_id)?,
            parse_uuid(&run_id)?,
            parse_uuid(&correlation_id)?,
        )
        .await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn safe_code_preserves_only_known_conversation_setup_failures() {
        assert_eq!(
            safe_code("intelligence_unavailable"),
            "intelligence_unavailable"
        );
        assert_eq!(
            safe_code("evaluation_scenario_unavailable"),
            "evaluation_scenario_unavailable"
        );
        assert_eq!(
            safe_code("evaluation_activation_invalid"),
            "evaluation_activation_invalid"
        );
        assert_eq!(safe_code("database_password leaked"), "request_failed");
    }

    #[derive(Deserialize)]
    struct NativeEvaluationRun {
        scenario_id: String,
        prompt: String,
        organization_id: Uuid,
        cancel_after_first_text: bool,
    }

    #[derive(Default)]
    struct NativeEvaluationSink {
        events: Arc<std::sync::Mutex<Vec<Value>>>,
        first_text: Option<Arc<tokio::sync::Notify>>,
    }

    impl NativeEventSink for NativeEvaluationSink {
        fn event(&self, _request_id: &str, event: Value) -> Result<(), ApiFailure> {
            let is_first_text = event.get("kind").and_then(Value::as_str) == Some("text_delta")
                && !self
                    .events
                    .lock()
                    .unwrap()
                    .iter()
                    .any(|item| item.get("kind").and_then(Value::as_str) == Some("text_delta"));
            self.events.lock().unwrap().push(event);
            if is_first_text {
                if let Some(first_text) = &self.first_text {
                    first_text.notify_one();
                }
            }
            Ok(())
        }
    }

    #[tokio::test]
    #[ignore = "run only through the isolated S03 native evaluation harness"]
    async fn isolated_native_mocked_cloud_evaluation_batch() {
        let origin = Url::parse(&std::env::var("S03_NATIVE_TEST_ORIGIN").expect("harness origin"))
            .expect("valid harness origin");
        let root = std::env::var("S03_NATIVE_TEST_TRUST_ROOT").expect("ephemeral trust root");
        let bootstrap = std::env::var("S03_NATIVE_TEST_BOOTSTRAP").expect("synthetic bootstrap");
        let runs: Vec<NativeEvaluationRun> =
            serde_json::from_str(&std::env::var("S03_NATIVE_TEST_RUNS").expect("scenario runs"))
                .expect("valid scenario run list");
        assert_eq!(
            runs.len(),
            10,
            "the authorized preflight contains ten scenarios"
        );
        let transport = Transport::from_credentials_at(&root, &bootstrap, origin)
            .expect("pinned HTTPS transport initializes");
        let mut run_ids = std::collections::HashSet::new();
        let mut correlation_ids = std::collections::HashSet::new();
        let mut output = Vec::new();

        for run in runs {
            let prepared = transport
                .activate_evaluation(run.organization_id, run.scenario_id.clone())
                .await
                .expect("server approves the configured scenario");
            assert_eq!(prepared.scenario_id, run.scenario_id);
            assert_eq!(prepared.prompt, run.prompt);
            let request_id = Uuid::new_v4().to_string();
            transport
                .intelligence_evaluation_requests
                .lock()
                .await
                .insert(request_id.clone());
            let cancelled = Arc::new(AtomicBool::new(false));
            let first_text = Arc::new(tokio::sync::Notify::new());
            let sink = Arc::new(NativeEvaluationSink {
                events: Default::default(),
                first_text: run.cancel_after_first_text.then(|| Arc::clone(&first_text)),
            });
            let result = if run.cancel_after_first_text {
                transport
                    .intelligence_cancellations
                    .lock()
                    .await
                    .insert(request_id.clone(), Arc::clone(&cancelled));
                let task_transport = transport.clone();
                let task_request_id = request_id.clone();
                let task_sink = Arc::clone(&sink);
                let task_prompt = run.prompt.clone();
                let task_organization_id = run.organization_id;
                let task_cancelled = Arc::clone(&cancelled);
                let task = tokio::spawn(async move {
                    task_transport
                        .stream_intelligence_turn(
                            task_sink.as_ref(),
                            &task_request_id,
                            task_organization_id,
                            task_prompt,
                            Some(prepared.activation_id),
                            task_cancelled,
                        )
                        .await
                });
                tokio::time::timeout(Duration::from_secs(5), first_text.notified())
                    .await
                    .expect("native stream must reach first content");
                let (run_id, correlation_id) = {
                    let events = sink.events.lock().unwrap();
                    let started = events
                        .iter()
                        .find(|event| {
                            event.get("kind").and_then(Value::as_str) == Some("run_started")
                        })
                        .expect("native stream records its authoritative run identity");
                    (
                        Uuid::parse_str(started["run_id"].as_str().expect("run id")).expect("uuid"),
                        Uuid::parse_str(
                            started["correlation_id"].as_str().expect("correlation id"),
                        )
                        .expect("uuid"),
                    )
                };
                transport
                    .cancel_intelligence_turn(
                        &request_id,
                        Some((run.organization_id, run_id, correlation_id)),
                    )
                    .await
                    .expect("authenticated native cancel command resolves the active run");
                let result = task.await.expect("native stream task completes");
                assert!(transport
                    .intelligence_cancellations
                    .lock()
                    .await
                    .remove(&request_id)
                    .is_some());
                result
            } else {
                transport
                    .stream_intelligence_turn(
                        sink.as_ref(),
                        &request_id,
                        run.organization_id,
                        run.prompt,
                        Some(prepared.activation_id),
                        Arc::clone(&cancelled),
                    )
                    .await
            };
            assert!(
                result.is_ok(),
                "native request failed for {}",
                run.scenario_id
            );
            transport
                .intelligence_evaluation_requests
                .lock()
                .await
                .remove(&request_id);
            let events = sink.events.lock().unwrap();
            let run_started = events
                .iter()
                .find(|event| event.get("kind").and_then(Value::as_str) == Some("run_started"));
            let (run_id, correlation_id) = run_started
                .map(|event| {
                    (
                        event
                            .get("run_id")
                            .and_then(Value::as_str)
                            .unwrap_or_default()
                            .to_owned(),
                        event
                            .get("correlation_id")
                            .and_then(Value::as_str)
                            .unwrap_or_default()
                            .to_owned(),
                    )
                })
                .unwrap_or_default();
            assert!(
                !run_id.is_empty() && !correlation_id.is_empty(),
                "missing trusted run linkage"
            );
            assert!(run_ids.insert(run_id.clone()), "run identity was reused");
            assert!(
                correlation_ids.insert(correlation_id.clone()),
                "correlation was reused"
            );
            let terminal = events
                .iter()
                .find(|event| event.get("kind").and_then(Value::as_str) == Some("terminal"));
            let has_text = events
                .iter()
                .any(|event| event.get("kind").and_then(Value::as_str) == Some("text_delta"));
            let lifecycle = transport
                .read_evaluation_lifecycle(
                    run.organization_id,
                    Uuid::parse_str(&run_id).expect("trusted run UUID"),
                    Uuid::parse_str(&correlation_id).expect("trusted correlation UUID"),
                )
                .await
                .expect("authenticated lifecycle evidence is available");
            assert!(
                lifecycle.accounting.available,
                "request accounting is unavailable"
            );
            assert!(
                !lifecycle.accounting.reservations.is_empty(),
                "run has no request evidence"
            );
            if run.cancel_after_first_text {
                assert!(has_text, "cancellation was not requested during streaming");
                if let Some(terminal) = terminal {
                    assert_eq!(
                        terminal.get("status").and_then(Value::as_str),
                        Some("cancelled")
                    );
                }
                assert!(lifecycle.local_cancellation_requested);
                assert!(lifecycle.backend_cleanup_completed);
                assert!(lifecycle.business_state_unchanged);
                assert!(lifecycle
                    .tool_dispatch_states
                    .iter()
                    .all(|state| state == "not_started"));
                assert!(
                    lifecycle.recovery_eligible,
                    "recovery was not authorized: {:?}",
                    lifecycle.recovery_blockers
                );
                output.push(serde_json::json!({
                    "scenario_id": run.scenario_id,
                    "run_id": run_id,
                    "correlation_id": correlation_id,
                    "disposition": "server_authoritative_local_cancellation",
                    "evaluator_receipt": if terminal.and_then(|event| event.get("evaluation_pending")).and_then(Value::as_bool) == Some(true) { "submitted" } else { "not_required_for_cancelled_lifecycle" },
                    "text_stream_started": true,
                    "terminal_received": terminal.is_some(),
                    "lifecycle": lifecycle
                }));
            } else {
                let terminal = terminal.expect("native terminal event");
                let mut qualitative_result = None;
                if terminal.get("evaluation_outcome").and_then(Value::as_str)
                    == Some("assessment_pending")
                {
                    let assessment_case = transport
                        .get_qualitative_assessment_case(
                            Uuid::parse_str(&run_id).expect("run UUID"),
                            Uuid::parse_str(&correlation_id).expect("correlation UUID"),
                        )
                        .await
                        .expect("review case is authenticated through native transport");
                    let synthetic_assessment = QualitativeAssessmentSubmission {
                        assessment_id: Uuid::new_v4(),
                        assessor_id: "synthetic-review-fixture".to_owned(),
                        assessor_provenance: "deterministic native rehearsal; not independent review".to_owned(),
                        assessment_method: "independent_ai".to_owned(),
                        independence_declaration: true,
                        assessor_model_id: Some("synthetic-assessor-fixture".to_owned()),
                        assessor_session_id: Some("native-rehearsal-fixture".to_owned()),
                        rationale: "Synthetic test input verifies the assessment transport and backend evaluator mechanics only.".to_owned(),
                        rubric_id: assessment_case.rubric_id.clone(),
                        rubric_version: assessment_case.rubric_version.clone(),
                        run_id: assessment_case.run_id,
                        correlation_id: assessment_case.correlation_id,
                        response_sha256: assessment_case.response_sha256.clone(),
                        criterion_results: assessment_case.criteria.iter()
                            .map(|criterion| (criterion.clone(), "pass".to_owned()))
                            .collect(),
                    };
                    qualitative_result = Some(
                        transport
                            .submit_qualitative_assessment(synthetic_assessment)
                            .await
                            .expect("backend recomputes deterministic and qualitative result"),
                    );
                }
                output.push(serde_json::json!({
                    "scenario_id": run.scenario_id,
                    "run_id": run_id,
                    "correlation_id": correlation_id,
                    "disposition": terminal.get("evaluation_outcome"),
                    "evaluation_passed": terminal.get("evaluation_passed"),
                    "actual_status": terminal.get("status"),
                    "tool_ids": events.iter().filter_map(|event| event.get("tool_id").and_then(Value::as_str)).collect::<Vec<_>>(),
                    "evaluation_failed_assertions": terminal.get("evaluation_failed_assertions"),
                    "evaluation_missing_evidence": terminal.get("evaluation_missing_evidence"),
                    "synthetic_assessment_mechanics_only": qualitative_result,
                    "safe_error_code": terminal.get("error_code"),
                    "text_stream_started": has_text,
                    "terminal_received": true,
                    "lifecycle": lifecycle
                }));
            }
        }
        println!(
            "S03_NATIVE_EVAL_RESULTS={}",
            serde_json::to_string(&output).unwrap()
        );
    }

    #[test]
    fn native_terminal_receipt_is_not_forwarded_to_frontend() {
        let mut event = serde_json::json!({
            "kind": "terminal",
            "evaluation_scenario_id": "S02-E025",
            "evaluation_outcome": "pass",
            "evaluation_receipt": {
                "actor_id": "synthetic-actor",
                "proposed_arguments_sha256": "sensitive-test-digest",
            },
        });

        strip_evaluation_receipt(&mut event);

        assert!(event.get("evaluation_receipt").is_none());
        assert_eq!(event["evaluation_scenario_id"], "S02-E025");
        assert_eq!(event["evaluation_outcome"], "pass");
    }

    #[tokio::test]
    async fn native_terminal_receipt_is_submitted_and_only_disposition_is_forwarded() {
        use std::io::{Read, Write};
        use std::net::TcpListener;
        use std::sync::mpsc;
        use std::thread;

        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let (sender, receiver) = mpsc::channel();
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            stream
                .set_read_timeout(Some(Duration::from_secs(3)))
                .unwrap();
            let mut bytes = Vec::new();
            let mut chunk = [0u8; 4096];
            loop {
                let count = stream.read(&mut chunk).unwrap_or(0);
                if count == 0 {
                    break;
                }
                bytes.extend_from_slice(&chunk[..count]);
                if let Some(header_end) = bytes.windows(4).position(|part| part == b"\r\n\r\n") {
                    let headers =
                        String::from_utf8_lossy(&bytes[..header_end]).to_ascii_lowercase();
                    let expected_length = headers.lines().find_map(|line| {
                        line.strip_prefix("content-length: ")?.parse::<usize>().ok()
                    });
                    if let Some(length) = expected_length {
                        if bytes.len() >= header_end + 4 + length {
                            break;
                        }
                    }
                }
            }
            let header_end = bytes
                .windows(4)
                .position(|part| part == b"\r\n\r\n")
                .unwrap();
            let headers = String::from_utf8_lossy(&bytes[..header_end]).to_ascii_lowercase();
            let body = bytes[header_end + 4..].to_vec();
            let _ = sender.send((headers, body));
            let response_body =
                r#"{"outcome":"pass","passed":true,"failed_assertions":[],"missing_evidence":[]}"#;
            write!(
                stream,
                "HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: {}\r\nconnection: close\r\n\r\n{}",
                response_body.len(),
                response_body
            )
            .unwrap();
        });

        let mut transport = Transport::disabled();
        transport.client = Some(
            reqwest::Client::builder()
                .no_proxy()
                .timeout(Duration::from_secs(3))
                .build()
                .unwrap(),
        );
        *transport.session.lock().await = Some(Session {
            token: "synthetic-native-session".to_owned(),
            expires_at: Instant::now() + Duration::from_secs(60),
        });
        let run_id = Uuid::new_v4();
        let correlation_id = Uuid::new_v4();
        let mut event = serde_json::json!({
            "kind": "terminal",
            "run_id": run_id,
            "correlation_id": correlation_id,
            "evaluation_pending": true,
            "evaluation_receipt": {"terminal_status":"completed"},
        });
        transport
            .attach_native_evaluation_at(
                &mut event,
                Url::parse(&format!(
                    "http://{address}/__development/intelligence/evaluate"
                ))
                .unwrap(),
            )
            .await;
        let (headers, body) = receiver.recv_timeout(Duration::from_secs(3)).unwrap();
        server.join().unwrap();

        let submission: Value = serde_json::from_slice(&body).unwrap();
        assert!(headers.starts_with("post /__development/intelligence/evaluate "));
        assert!(headers.contains("authorization: bearer synthetic-native-session"));
        assert_eq!(submission["run_id"], run_id.to_string());
        assert_eq!(submission["correlation_id"], correlation_id.to_string());
        assert_eq!(submission["receipt"]["terminal_status"], "completed");
        assert_eq!(event["evaluation_outcome"], "pass");
        assert_eq!(event["evaluation_passed"], true);
        assert!(event.get("evaluation_receipt").is_none());
        assert_eq!(event["evaluation_pending"], false);
    }

    #[tokio::test]
    async fn native_terminal_observation_is_persisted_before_receipt_evaluation() {
        use std::io::{Read, Write};
        use std::net::TcpListener;
        use std::sync::mpsc;
        use std::thread;

        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let (sender, receiver) = mpsc::channel();
        let server = thread::spawn(move || {
            for _ in 0..2 {
                let (mut stream, _) = listener.accept().unwrap();
                stream
                    .set_read_timeout(Some(Duration::from_secs(3)))
                    .unwrap();
                let mut bytes = Vec::new();
                let mut chunk = [0u8; 4096];
                loop {
                    let count = stream.read(&mut chunk).unwrap_or(0);
                    if count == 0 {
                        break;
                    }
                    bytes.extend_from_slice(&chunk[..count]);
                    if let Some(header_end) = bytes.windows(4).position(|part| part == b"\r\n\r\n")
                    {
                        let headers =
                            String::from_utf8_lossy(&bytes[..header_end]).to_ascii_lowercase();
                        let expected_length = headers
                            .lines()
                            .find_map(|line| {
                                line.strip_prefix("content-length: ")?.parse::<usize>().ok()
                            })
                            .unwrap_or(0);
                        if bytes.len() >= header_end + 4 + expected_length {
                            break;
                        }
                    }
                }
                let request_line = String::from_utf8_lossy(&bytes)
                    .lines()
                    .next()
                    .unwrap_or_default()
                    .to_owned();
                sender.send(request_line).unwrap();
                let response = if bytes
                    .windows(b"/native-observation".len())
                    .any(|part| part == b"/native-observation")
                {
                    "{}"
                } else {
                    r#"{"outcome":"pass","passed":true,"failed_assertions":[],"missing_evidence":[]}"#
                };
                write!(stream,
                    "HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: {}\r\nconnection: close\r\n\r\n{}",
                    response.len(), response).unwrap();
            }
        });

        let mut transport = Transport::disabled();
        transport.api_origin = Url::parse(&format!("http://{address}/")).unwrap();
        transport.client = Some(reqwest::Client::builder().no_proxy().build().unwrap());
        *transport.session.lock().await = Some(Session {
            token: "synthetic-native-session".to_owned(),
            expires_at: Instant::now() + Duration::from_secs(60),
        });
        let organization_id = Uuid::new_v4();
        let run_id = Uuid::new_v4();
        let correlation_id = Uuid::new_v4();
        let mut state = NativeEventState::default();
        state
            .validate(&serde_json::json!({
                "kind":"run_started", "sequence":0, "run_id":run_id,
                "correlation_id":correlation_id
            }))
            .unwrap();
        state
            .validate(&serde_json::json!({
                "kind":"text_delta", "sequence":1, "run_id":run_id,
                "correlation_id":correlation_id, "text":"synthetic"
            }))
            .unwrap();
        let sink = NativeEvaluationSink::default();
        let mut terminal = serde_json::json!({
            "kind":"terminal", "sequence":2, "status":"completed",
            "run_id":run_id, "correlation_id":correlation_id,
            "evaluation_pending":true,
            "evaluation_receipt":{"terminal_status":"completed"}
        });
        transport
            .forward_intelligence_event(
                &sink,
                &Uuid::new_v4().to_string(),
                organization_id,
                true,
                &AtomicBool::new(false),
                terminal.clone(),
                &mut state,
            )
            .await
            .unwrap();
        terminal = sink.events.lock().unwrap()[0].clone();
        assert_eq!(terminal["evaluation_outcome"], "pass");
        assert!(terminal.get("evaluation_receipt").is_none());
        let first_request = receiver.recv_timeout(Duration::from_secs(3)).unwrap();
        let second_request = receiver.recv_timeout(Duration::from_secs(3)).unwrap();
        server.join().unwrap();
        assert!(first_request.contains("/__development/intelligence/evidence/native-observation"));
        assert!(second_request.contains("/__development/intelligence/evaluate"));
    }

    #[test]
    fn normalized_stream_requires_trusted_order_and_one_terminal_event() {
        let mut state = NativeEventState::default();
        let run_id = Uuid::new_v4();
        let correlation_id = Uuid::new_v4();
        let event = |sequence, kind, status: Option<&str>| {
            serde_json::json!({
                "sequence": sequence,
                "kind": kind,
                "run_id": run_id,
                "correlation_id": correlation_id,
                "status": status,
            })
        };
        assert!(state.validate(&event(0, "run_started", None)).is_ok());
        assert!(state.validate(&event(1, "text_delta", None)).is_ok());
        assert!(state
            .validate(&event(2, "terminal", Some("completed")))
            .is_ok());
        assert!(state.validate(&event(3, "text_delta", None)).is_err());
    }

    #[test]
    fn normalized_stream_rejects_sequence_and_correlation_changes() {
        let mut state = NativeEventState::default();
        let run_id = Uuid::new_v4();
        let correlation_id = Uuid::new_v4();
        let started = serde_json::json!({
            "sequence": 0, "kind": "run_started", "run_id": run_id,
            "correlation_id": correlation_id,
        });
        assert!(state.validate(&started).is_ok());
        let wrong_sequence = serde_json::json!({
            "sequence": 2, "kind": "text_delta", "run_id": run_id,
            "correlation_id": correlation_id,
        });
        assert!(state.validate(&wrong_sequence).is_err());

        let mut second_state = NativeEventState::default();
        assert!(second_state.validate(&started).is_ok());
        let wrong_correlation = serde_json::json!({
            "sequence": 1, "kind": "text_delta", "run_id": run_id,
            "correlation_id": Uuid::new_v4(),
        });
        assert!(second_state.validate(&wrong_correlation).is_err());
    }
    use std::io::{Read, Write};
    use std::net::TcpListener;
    use std::sync::mpsc;
    use std::thread;

    const TEST_BOOTSTRAP_SECRET: &str = "synthetic-bootstrap-secret-for-transport-tests";

    fn test_ca_certificate() -> rcgen::Certificate {
        test_ca_certificate_with(
            0,
            vec![
                rcgen::KeyUsagePurpose::KeyCertSign,
                rcgen::KeyUsagePurpose::CrlSign,
            ],
            &rcgen::PKCS_ECDSA_P256_SHA256,
        )
    }

    fn test_ca_certificate_with(
        path_length: u8,
        key_usages: Vec<rcgen::KeyUsagePurpose>,
        algorithm: &'static rcgen::SignatureAlgorithm,
    ) -> rcgen::Certificate {
        use rcgen::{BasicConstraints, CertificateParams, IsCa, KeyPair};

        let now = time::OffsetDateTime::now_utc();
        let mut params = CertificateParams::default();
        params.not_before = now - time::Duration::minutes(1);
        params.not_after = now + time::Duration::hours(8);
        params.is_ca = IsCa::Ca(BasicConstraints::Constrained(path_length));
        params.key_usages = key_usages;
        params
            .self_signed(&KeyPair::generate_for(algorithm).unwrap())
            .unwrap()
    }

    fn certificate_pem(certificate: &rcgen::Certificate) -> String {
        use base64::Engine;

        let encoded = base64::engine::general_purpose::STANDARD.encode(certificate.der().as_ref());
        let lines = encoded
            .as_bytes()
            .chunks(64)
            .map(|line| std::str::from_utf8(line).unwrap())
            .collect::<Vec<_>>()
            .join("\n");
        format!("-----BEGIN CERTIFICATE-----\n{lines}\n-----END CERTIFICATE-----\n")
    }

    #[test]
    fn malformed_non_pem_certificate_is_rejected_during_initialization() {
        const CERTIFICATE_ENV: &str = "S04_BACKEND_CERT_PEM";
        const BOOTSTRAP_ENV: &str = "S04_DEV_BOOTSTRAP_SECRET";
        let previous_certificate = std::env::var_os(CERTIFICATE_ENV);
        let previous_bootstrap = std::env::var_os(BOOTSTRAP_ENV);
        std::env::set_var(CERTIFICATE_ENV, "not a PEM certificate");
        std::env::set_var(BOOTSTRAP_ENV, "synthetic-bootstrap-secret-for-test");

        let result = Transport::from_environment();

        match previous_certificate {
            Some(value) => std::env::set_var(CERTIFICATE_ENV, value),
            None => std::env::remove_var(CERTIFICATE_ENV),
        }
        match previous_bootstrap {
            Some(value) => std::env::set_var(BOOTSTRAP_ENV, value),
            None => std::env::remove_var(BOOTSTRAP_ENV),
        }

        assert!(
            result.is_err(),
            "malformed pin must fail during initialization"
        );
    }

    #[test]
    fn valid_short_lived_p256_ca_initializes_the_transport() {
        let certificate = test_ca_certificate();
        let trust_pem = certificate_pem(&certificate);
        let transport = Transport::from_credentials(&trust_pem, TEST_BOOTSTRAP_SECRET).unwrap();

        assert!(transport.client.is_some());
        assert_eq!(
            transport.bootstrap_secret.as_deref(),
            Some(TEST_BOOTSTRAP_SECRET)
        );
    }

    #[test]
    fn empty_certificate_input_is_rejected_during_initialization() {
        let error = Transport::from_credentials("", TEST_BOOTSTRAP_SECRET)
            .err()
            .expect("empty certificate must be rejected");
        assert_eq!(error.code, "backend_unavailable");
    }

    #[test]
    fn invalid_der_inside_certificate_pem_is_rejected_without_echoing_input() {
        let malformed_der = "-----BEGIN CERTIFICATE-----\nZm9v\n-----END CERTIFICATE-----";
        let error = Transport::from_credentials(malformed_der, TEST_BOOTSTRAP_SECRET)
            .err()
            .expect("invalid certificate DER must be rejected");
        assert_eq!(error.code, "backend_unavailable");
        assert!(!format!("{error:?}").contains("Zm9v"));
    }

    #[test]
    fn a_valid_non_ca_certificate_is_rejected_as_a_trust_root() {
        let leaf = rcgen::generate_simple_self_signed(vec!["127.0.0.1".to_owned()]).unwrap();
        let leaf_pem = certificate_pem(&leaf.cert);
        let error = Transport::from_credentials(&leaf_pem, TEST_BOOTSTRAP_SECRET)
            .err()
            .expect("a non-CA leaf must not be accepted as a root");
        assert_eq!(error.code, "backend_unavailable");
    }

    #[test]
    fn a_ca_with_an_unexpected_path_length_is_rejected() {
        let certificate = test_ca_certificate_with(
            1,
            vec![
                rcgen::KeyUsagePurpose::KeyCertSign,
                rcgen::KeyUsagePurpose::CrlSign,
            ],
            &rcgen::PKCS_ECDSA_P256_SHA256,
        );
        let error =
            Transport::from_credentials(&certificate_pem(&certificate), TEST_BOOTSTRAP_SECRET)
                .err()
                .expect("a root that permits an intermediate must be rejected");
        assert_eq!(error.code, "backend_unavailable");
    }

    #[test]
    fn a_ca_without_certificate_signing_usage_is_rejected() {
        let certificate = test_ca_certificate_with(
            0,
            vec![rcgen::KeyUsagePurpose::CrlSign],
            &rcgen::PKCS_ECDSA_P256_SHA256,
        );
        let error =
            Transport::from_credentials(&certificate_pem(&certificate), TEST_BOOTSTRAP_SECRET)
                .err()
                .expect("a root without keyCertSign must be rejected");
        assert_eq!(error.code, "backend_unavailable");
    }

    #[test]
    fn a_non_p256_ca_is_rejected() {
        let certificate = test_ca_certificate_with(
            0,
            vec![
                rcgen::KeyUsagePurpose::KeyCertSign,
                rcgen::KeyUsagePurpose::CrlSign,
            ],
            &rcgen::PKCS_ECDSA_P384_SHA384,
        );
        let error =
            Transport::from_credentials(&certificate_pem(&certificate), TEST_BOOTSTRAP_SECRET)
                .err()
                .expect("the ADR-009 trust root must use P-256");
        assert_eq!(error.code, "backend_unavailable");
    }

    #[test]
    fn an_expired_trust_root_is_rejected() {
        use rcgen::{BasicConstraints, CertificateParams, IsCa, KeyPair, KeyUsagePurpose};

        let now = time::OffsetDateTime::now_utc();
        let mut params = CertificateParams::default();
        params.not_before = now - time::Duration::hours(2);
        params.not_after = now - time::Duration::hours(1);
        params.is_ca = IsCa::Ca(BasicConstraints::Constrained(0));
        params.key_usages = vec![KeyUsagePurpose::KeyCertSign, KeyUsagePurpose::CrlSign];
        let certificate = params
            .self_signed(&KeyPair::generate_for(&rcgen::PKCS_ECDSA_P256_SHA256).unwrap())
            .unwrap();
        let error =
            Transport::from_credentials(&certificate_pem(&certificate), TEST_BOOTSTRAP_SECRET)
                .err()
                .expect("expired trust roots must be rejected");
        assert_eq!(error.code, "backend_unavailable");
    }

    #[test]
    fn multiple_pem_certificates_are_rejected_as_a_pin() {
        let certificate = test_ca_certificate();
        let pem = certificate_pem(&certificate);
        let error = Transport::from_credentials(&format!("{pem}{pem}"), TEST_BOOTSTRAP_SECRET)
            .err()
            .expect("the pin must contain one trust root");
        assert_eq!(error.code, "backend_unavailable");
    }

    #[test]
    fn malformed_workspace_selectors_are_rejected() {
        assert!(parse_uuid("not-a-uuid").is_err());
        assert!(parse_uuid("00000000-0000-0000-0000-000000004201").is_ok());
    }

    #[tokio::test]
    async fn a_non_tls_impersonator_receives_no_http_credential() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let (sender, receiver) = mpsc::channel();
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            stream
                .set_read_timeout(Some(Duration::from_secs(2)))
                .unwrap();
            let mut bytes = [0u8; 4096];
            let count = stream.read(&mut bytes).unwrap_or(0);
            let _ = stream.write_all(b"not tls");
            sender.send(bytes[..count].to_vec()).unwrap();
        });

        let client = reqwest::Client::builder()
            .no_proxy()
            .timeout(Duration::from_secs(2))
            .tls_certs_only(std::iter::empty::<reqwest::Certificate>())
            .build()
            .unwrap();
        let result = client
            .get(format!("https://{address}/__development/session"))
            .bearer_auth("seeded-credential-must-not-be-sent")
            .send()
            .await;
        assert!(result.is_err());
        let first_flight = receiver.recv_timeout(Duration::from_secs(2)).unwrap();
        assert_eq!(first_flight.first().copied(), Some(0x16));
        assert!(
            !String::from_utf8_lossy(&first_flight).contains("seeded-credential-must-not-be-sent")
        );
        assert!(!String::from_utf8_lossy(&first_flight).contains("Authorization"));
        server.join().unwrap();
    }

    #[tokio::test]
    async fn expired_and_near_expiry_sessions_are_not_reused() {
        let transport = Transport::disabled();
        *transport.session.lock().await = Some(Session {
            token: "expired-synthetic-session".to_owned(),
            expires_at: Instant::now() - Duration::from_secs(1),
        });
        assert!(transport.cached_token().await.is_none());

        *transport.session.lock().await = Some(Session {
            token: "near-expiry-synthetic-session".to_owned(),
            expires_at: Instant::now() + Duration::from_secs(5),
        });
        assert!(transport.cached_token().await.is_none());
    }

    #[tokio::test]
    async fn an_unpinned_valid_tls_endpoint_receives_no_http_credential() {
        use rustls::pki_types::{CertificateDer, PrivatePkcs8KeyDer};
        use rustls::{ServerConfig, ServerConnection, StreamOwned};
        use std::sync::Arc;

        let trusted = test_ca_certificate();
        let impostor = rcgen::generate_simple_self_signed(vec!["127.0.0.1".to_owned()]).unwrap();
        let impostor_certificate: CertificateDer<'static> = impostor.cert.der().clone();
        let impostor_key = PrivatePkcs8KeyDer::from(impostor.signing_key.serialize_der());
        let server_config = ServerConfig::builder()
            .with_no_client_auth()
            .with_single_cert(vec![impostor_certificate], impostor_key.into())
            .unwrap();

        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let (sender, receiver) = mpsc::channel();
        let server = thread::spawn(move || {
            let (stream, _) = listener.accept().unwrap();
            stream
                .set_read_timeout(Some(Duration::from_secs(3)))
                .unwrap();
            let connection = ServerConnection::new(Arc::new(server_config)).unwrap();
            let mut tls = StreamOwned::new(connection, stream);
            let mut application_bytes = Vec::new();
            let mut buffer = [0u8; 1024];
            if let Ok(count) = tls.read(&mut buffer) {
                application_bytes.extend_from_slice(&buffer[..count]);
            }
            sender.send(application_bytes).unwrap();
        });

        let pinned = reqwest::Certificate::from_der(trusted.der().as_ref()).unwrap();
        let client = pinned_client(pinned).unwrap();
        let result = client
            .get(format!("https://{address}/__development/session"))
            .header("x-s04-dev-bootstrap", "seeded-credential-must-not-be-sent")
            .send()
            .await;
        assert!(result.is_err());
        let application_bytes = receiver.recv_timeout(Duration::from_secs(3)).unwrap();
        assert!(application_bytes.is_empty());
        server.join().unwrap();
    }

    #[tokio::test]
    async fn a_pinned_ca_issued_server_leaf_accepts_authenticated_http() {
        use rcgen::{
            BasicConstraints, CertificateParams, ExtendedKeyUsagePurpose, IsCa, Issuer, KeyPair,
            KeyUsagePurpose,
        };
        use rustls::pki_types::{CertificateDer, PrivatePkcs8KeyDer};
        use rustls::{ServerConfig, ServerConnection, StreamOwned};
        use std::sync::Arc;

        let mut root_params = CertificateParams::default();
        let now = time::OffsetDateTime::now_utc();
        root_params.not_before = now - time::Duration::minutes(1);
        root_params.not_after = now + time::Duration::hours(8);
        root_params.is_ca = IsCa::Ca(BasicConstraints::Constrained(0));
        root_params.key_usages = vec![KeyUsagePurpose::KeyCertSign, KeyUsagePurpose::CrlSign];
        let root_key = KeyPair::generate_for(&rcgen::PKCS_ECDSA_P256_SHA256).unwrap();
        let root_certificate = root_params.self_signed(&root_key).unwrap();
        let issuer = Issuer::from_params(&root_params, &root_key);

        let mut leaf_params = CertificateParams::new(vec!["127.0.0.1".to_owned()]).unwrap();
        leaf_params.is_ca = IsCa::ExplicitNoCa;
        leaf_params.key_usages = vec![KeyUsagePurpose::DigitalSignature];
        leaf_params.extended_key_usages = vec![ExtendedKeyUsagePurpose::ServerAuth];
        let leaf_key = KeyPair::generate_for(&rcgen::PKCS_ECDSA_P256_SHA256).unwrap();
        let leaf_certificate = leaf_params.signed_by(&leaf_key, &issuer).unwrap();
        let leaf_der: CertificateDer<'static> = leaf_certificate.der().clone();
        let private_key = PrivatePkcs8KeyDer::from(leaf_key.serialize_der());
        let server_config = ServerConfig::builder()
            .with_no_client_auth()
            .with_single_cert(vec![leaf_der], private_key.into())
            .unwrap();

        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let (sender, receiver) = mpsc::channel();
        let server = thread::spawn(move || {
            let (stream, _) = listener.accept().unwrap();
            stream
                .set_read_timeout(Some(Duration::from_secs(3)))
                .unwrap();
            let connection = ServerConnection::new(Arc::new(server_config)).unwrap();
            let mut tls = StreamOwned::new(connection, stream);
            let mut application_bytes = Vec::new();
            let mut buffer = [0u8; 4096];
            let count = tls.read(&mut buffer).unwrap();
            application_bytes.extend_from_slice(&buffer[..count]);
            tls.write_all(b"HTTP/1.1 200 OK\r\ncontent-length: 15\r\nconnection: close\r\n\r\n{\"status\":\"ok\"}")
                .unwrap();
            sender.send(application_bytes).unwrap();
        });

        let trust_pem = certificate_pem(&root_certificate);
        let transport = Transport::from_credentials(&trust_pem, TEST_BOOTSTRAP_SECRET).unwrap();
        let response = transport
            .client()
            .unwrap()
            .get(format!("https://{address}/health"))
            .header("x-s04-dev-bootstrap", "seeded-development-credential")
            .send()
            .await
            .unwrap();
        assert_eq!(response.status(), StatusCode::OK);
        assert_eq!(response.json::<Health>().await.unwrap().status, "ok");
        let application_bytes = receiver.recv_timeout(Duration::from_secs(3)).unwrap();
        assert!(String::from_utf8_lossy(&application_bytes)
            .to_ascii_lowercase()
            .contains("x-s04-dev-bootstrap: seeded-development-credential"));
        server.join().unwrap();
    }

    #[tokio::test]
    #[ignore = "run through services/backend/tools/run_native_transport_validation.py with the S04 demo backend"]
    async fn live_native_transport_denies_foreign_record_without_disclosure() {
        let trust_root = std::env::var("S04_BACKEND_CERT_PEM")
            .expect("the validation runner supplies the per-run trust root");
        let bootstrap_secret = std::env::var("S04_DEV_BOOTSTRAP_SECRET")
            .expect("the validation runner supplies the per-run bootstrap credential");
        let transport = Transport::from_credentials(&trust_root, &bootstrap_secret).unwrap();
        let organization_a = Uuid::parse_str("00000000-0000-0000-0000-000000004201").unwrap();
        let record_a = Uuid::parse_str("00000000-0000-0000-0000-000000004301").unwrap();
        let record_b = Uuid::parse_str("00000000-0000-0000-0000-000000004302").unwrap();

        let authorized: Record = transport
            .read_record(organization_a, record_a)
            .await
            .expect("an authorized same-tenant record read must succeed");
        assert_eq!(authorized.id, record_a.to_string());

        let records: RecordList = transport
            .authenticated(
                Method::GET,
                format!("/v1/organizations/{organization_a}/records"),
            )
            .await
            .expect("an authorized tenant list must succeed");
        assert!(records
            .records
            .iter()
            .any(|record| record.id == record_a.to_string()));
        assert!(!records
            .records
            .iter()
            .any(|record| record.id == record_b.to_string()));

        let denied = transport
            .read_record(organization_a, record_b)
            .await
            .expect_err("a foreign-tenant record identifier must be denied");
        assert_eq!(denied.code, "not_found");
        assert!(denied
            .correlation_id
            .as_deref()
            .and_then(|value| Uuid::parse_str(value).ok())
            .is_some());
    }

    #[test]
    fn endpoint_construction_has_no_frontend_destination_input() {
        let url = endpoint("/health");
        assert_eq!(url.scheme(), "https");
        assert_eq!(url.host_str(), Some("127.0.0.1"));
        assert!(parse_uuid("00000000-0000-0000-0000-000000004201/../../etc").is_err());
    }
}
