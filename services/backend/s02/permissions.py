"""Server-owned role to permission mapping for the initial protected operations."""

ROLE_PERMISSIONS = {
    "owner": frozenset({"records.read", "records.create"}),
    "employee": frozenset({"records.read"}),
    "denied": frozenset(),
}
KNOWN_PERMISSIONS = frozenset(permission for permissions in ROLE_PERMISSIONS.values()
                               for permission in permissions)


def role_allows(role: str, permission: str) -> bool:
    if permission not in KNOWN_PERMISSIONS:
        return False
    return permission in ROLE_PERMISSIONS.get(role, frozenset())
