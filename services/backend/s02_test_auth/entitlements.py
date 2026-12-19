"""Injectable local entitlement fixture for the isolated test composition root."""
from enum import Enum
from uuid import UUID


class EntitlementDecision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    UNKNOWN = "unknown"


class MockEntitlementEvaluator:
    def __init__(self, decisions=None):
        self._decisions = dict(decisions or {})
        self.on_evaluate = None

    def set_decision(self, organization_id: UUID, capability: str, decision: EntitlementDecision):
        self._decisions[(organization_id, capability)] = decision

    def evaluate(self, organization_id: UUID, capability: str) -> EntitlementDecision:
        if self.on_evaluate is not None:
            decision = self.on_evaluate(organization_id, capability)
            if decision is not None:
                return decision
        return self._decisions.get((organization_id, capability), EntitlementDecision.UNKNOWN)
