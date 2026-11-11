"""Typed, tenant-scoped governance capabilities over synthetic SaaS records."""

from pydantic import BaseModel, ConfigDict, ValidationError

from companion.policy import DomainError


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TenantData(Contract):
    account: str
    minimum_retention_days: int
    residency: str
    legal_hold: bool
    entitlements: list[str]
    retention_request_days: int | None = None
    review_state: str | None = None


class CapabilityResult(Contract):
    source: str
    observed_at: str
    tenant: str
    limitation: str = "Synthetic tenant governance fixture; no real account, storage, or integration system is contacted."


class TenantResourceResult(CapabilityResult):
    allowed: bool = True
    summary: str
    account_reference: str
    residency: str
    legal_hold: bool


class EntitlementResult(CapabilityResult):
    allowed: bool
    summary: str
    entitlement: str
    granted: bool


class RetentionRequestResult(CapabilityResult):
    allowed: bool
    summary: str
    account_reference: str
    requested_days: int
    minimum_days: int
    residency: str
    legal_hold: bool
    proposed_patch: dict


class IntegrationHealthResult(CapabilityResult):
    allowed: bool = True
    summary: str
    status: str
    integrations: list[dict]


ENTITLEMENTS = {"context.read", "retention.request", "account.admin"}
REGIONS = {"EU", "US"}
INTEGRATIONS = ("identity", "billing", "support")


def validated_data(record):
    try:
        return TenantData.model_validate(record["data"])
    except (KeyError, ValidationError) as error:
        raise DomainError("invalid_tenant_context", "Tenant governance context failed its typed contract.", 502) from error


def tenant_aware_resource_lookup(record, parameters):
    data = validated_data(record)
    allowed = "context.read" in data.entitlements
    return TenantResourceResult(allowed=allowed,
                                summary="Retrieved minimal pseudonymous tenant context." if allowed else "Tenant context access denied by entitlement.",
                                account_reference=data.account if allowed else "",
                                residency=data.residency, legal_hold=data.legal_hold,
                                source=record["source"], observed_at=record["observed_at"], tenant=record["workspace"])


def entitlement_reporting(record, parameters):
    data = validated_data(record)
    entitlement = parameters.get("entitlement", "context.read")
    if entitlement not in ENTITLEMENTS:
        raise DomainError("validation", "Requested entitlement is not in the published governance catalogue.", 422)
    granted = entitlement in data.entitlements
    return EntitlementResult(allowed=granted,
                             summary="Entitlement is granted to this tenant fixture." if granted else "Entitlement is not granted to this tenant fixture.",
                             entitlement=entitlement, granted=granted,
                             source=record["source"], observed_at=record["observed_at"], tenant=record["workspace"])


def retention_request(record, parameters):
    data = validated_data(record)
    days = parameters.get("retention_days", data.minimum_retention_days)
    region = parameters.get("region", data.residency)
    allowed = ("retention.request" in data.entitlements and days >= data.minimum_retention_days
               and region == data.residency and not data.legal_hold)
    return RetentionRequestResult(
        allowed=allowed,
        summary="Prepared a local retention-policy preview for independent approval." if allowed else "Retention request denied by entitlement, residency, minimum-retention, or legal-hold policy.",
        account_reference=data.account, requested_days=days, minimum_days=data.minimum_retention_days,
        residency=data.residency, legal_hold=data.legal_hold,
        proposed_patch={"retention_request_days": days} if allowed else {},
        source=record["source"], observed_at=record["observed_at"], tenant=record["workspace"])


def integration_health(record, parameters):
    validated_data(record)
    integrations = [{"name": name, "status": "simulated"} for name in INTEGRATIONS]
    return IntegrationHealthResult(summary="Integration status is synthetic fixture metadata, not a live health probe.",
                                    status="simulated", integrations=integrations,
                                    source=record["source"], observed_at=record["observed_at"], tenant=record["workspace"])


CAPABILITIES = {
    "retention_request": (retention_request, RetentionRequestResult),
    "tenant_aware_resource_lookup": (tenant_aware_resource_lookup, TenantResourceResult),
    "entitlement_reporting": (entitlement_reporting, EntitlementResult),
    "integration_health": (integration_health, IntegrationHealthResult),
}


def evaluate_capability(record, capability, parameters):
    if capability not in CAPABILITIES:
        raise DomainError("unknown_tenant_capability", "Unknown tenant governance capability.", 404)
    handler, _ = CAPABILITIES[capability]
    output = handler(record, parameters)
    return {"allowed": output.allowed, "summary": output.summary,
            "facts": output.model_dump(mode="json"),
            "proposed_patch": getattr(output, "proposed_patch", {})}


def evaluate(record, parameters):
    return evaluate_capability(record, "retention_request", parameters)
