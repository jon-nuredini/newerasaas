"""Fixed synthetic data for the isolated S04 desktop demonstration."""
from uuid import UUID

from s02_test_auth.entitlements import EntitlementDecision

DEMO_ACTOR = UUID("00000000-0000-0000-0000-000000004101")
ORGANIZATION_A = UUID("00000000-0000-0000-0000-000000004201")
ORGANIZATION_B = UUID("00000000-0000-0000-0000-000000004202")
RECORD_A = UUID("00000000-0000-0000-0000-000000004301")
RECORD_B = UUID("00000000-0000-0000-0000-000000004302")

ORGANIZATION_NAMES = {
    ORGANIZATION_A: "Northstar Studio",
    ORGANIZATION_B: "Cedarline Rentals",
}


def configure_entitlements(evaluator):
    for organization_id in (ORGANIZATION_A, ORGANIZATION_B):
        evaluator.set_decision(organization_id, "synthetic_records", EntitlementDecision.ALLOW)
        evaluator.set_decision(organization_id, "forecasting", EntitlementDecision.DENY)
    return evaluator
