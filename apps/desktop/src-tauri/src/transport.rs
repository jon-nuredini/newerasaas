//! Narrow native-only S04 development transport. Production builds do not compile this module's commands.

use reqwest::{header::HeaderMap, Method, Response, StatusCode, Url};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::time::{Duration, Instant};
use tauri::State;
use uuid::Uuid;

const API_ORIGIN: &str = "https://127.0.0.1:8766";
const REQUEST_TIMEOUT: Duration = Duration::from_secs(5);

#[derive(Clone)]
pub struct Transport {
    client: Option<reqwest::Client>,
    bootstrap_secret: Option<String>,
    session: std::sync::Arc<tokio::sync::Mutex<Option<Session>>>,
    refresh_lock: std::sync::Arc<tokio::sync::Mutex<()>>,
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
            bootstrap_secret: None,
            session: Default::default(),
            refresh_lock: Default::default(),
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
            (Some(certificate_pem), Some(bootstrap_secret))
                if (32..=256).contains(&bootstrap_secret.len()) =>
            {
                eprintln!("S04 native transport received development trust material");
                let certificate = reqwest::Certificate::from_pem(certificate_pem.as_bytes())
                    .map_err(|_| {
                        eprintln!("S04 native transport rejected its backend certificate input");
                        ApiFailure::new("backend_unavailable")
                    })?;
                let client = pinned_client(certificate).map_err(|_| {
                    eprintln!("S04 native transport client initialization failed");
                    ApiFailure::new("backend_unavailable")
                })?;
                Ok(Self {
                    client: Some(client),
                    bootstrap_secret: Some(bootstrap_secret),
                    session: Default::default(),
                    refresh_lock: Default::default(),
                })
            }
            _ => Err(ApiFailure::new("backend_unavailable")),
        }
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
            .post(endpoint("/__development/session"))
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
            .request(method.clone(), endpoint(&path))
            .bearer_auth(&token)
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        if response.status() == StatusCode::UNAUTHORIZED {
            self.clear_session(&token).await;
            let refreshed = self.token().await?;
            let response = self
                .client()?
                .request(method, endpoint(&path))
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
            .post(endpoint(&format!(
                "/v1/organizations/{organization_id}/records"
            )))
            .bearer_auth(token)
            .json(&CreateRecordRequest { value })
            .send()
            .await
            .map_err(|_| ApiFailure::new("backend_unavailable"))?;
        decode(response).await
    }

    async fn status(&self) -> Result<bool, ApiFailure> {
        let response = self
            .client()?
            .get(endpoint("/health"))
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
    let result: Record = transport
        .authenticated(
            Method::GET,
            format!("/v1/organizations/{organization}/records/{record}"),
        )
        .await?;
    if parse_uuid(&result.id).is_err() {
        return Err(ApiFailure::new("request_failed"));
    }
    Ok(result)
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

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::{Read, Write};
    use std::net::TcpListener;
    use std::sync::mpsc;
    use std::thread;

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

        let trusted = rcgen::generate_simple_self_signed(vec!["127.0.0.1".to_owned()]).unwrap();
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

        let pinned = reqwest::Certificate::from_der(trusted.cert.der().as_ref()).unwrap();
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
        root_params.is_ca = IsCa::Ca(BasicConstraints::Constrained(0));
        root_params.key_usages = vec![KeyUsagePurpose::KeyCertSign, KeyUsagePurpose::CrlSign];
        let root_key = KeyPair::generate().unwrap();
        let root_certificate = root_params.self_signed(&root_key).unwrap();
        let issuer = Issuer::from_params(&root_params, &root_key);

        let mut leaf_params = CertificateParams::new(vec!["127.0.0.1".to_owned()]).unwrap();
        leaf_params.is_ca = IsCa::ExplicitNoCa;
        leaf_params.key_usages = vec![KeyUsagePurpose::DigitalSignature];
        leaf_params.extended_key_usages = vec![ExtendedKeyUsagePurpose::ServerAuth];
        let leaf_key = KeyPair::generate().unwrap();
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

        let pinned = reqwest::Certificate::from_der(root_certificate.der().as_ref()).unwrap();
        let client = pinned_client(pinned).unwrap();
        let response = client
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

    #[test]
    fn endpoint_construction_has_no_frontend_destination_input() {
        let url = endpoint("/health");
        assert_eq!(url.scheme(), "https");
        assert_eq!(url.host_str(), Some("127.0.0.1"));
        assert!(parse_uuid("00000000-0000-0000-0000-000000004201/../../etc").is_err());
    }
}
