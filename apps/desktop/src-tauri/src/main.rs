#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

#[cfg(not(debug_assertions))]
mod health;
#[cfg(debug_assertions)]
mod transport;

fn main() {
    let builder = tauri::Builder::default();

    #[cfg(debug_assertions)]
    let builder = {
        let transport = transport::Transport::from_environment()
            .unwrap_or_else(|_| transport::Transport::disabled());
        builder
            .manage(transport)
            .invoke_handler(tauri::generate_handler![
                transport::backend_status,
                transport::workspace_context,
                transport::list_records,
                transport::read_record,
                transport::create_record,
                transport::check_optional_entitlement,
                transport::list_intelligence_evaluation_scenarios,
                transport::list_intelligence_execution_evidence,
                transport::get_intelligence_qualitative_assessment_case,
                transport::submit_intelligence_qualitative_assessment,
                transport::activate_intelligence_evaluation,
                transport::read_intelligence_evaluation_lifecycle,
                transport::start_intelligence_turn,
                transport::cancel_intelligence_turn
            ])
    };

    #[cfg(not(debug_assertions))]
    let builder = builder.invoke_handler(tauri::generate_handler![health::backend_health_status]);

    builder
        .run(tauri::generate_context!())
        .expect("application startup failed");
}
