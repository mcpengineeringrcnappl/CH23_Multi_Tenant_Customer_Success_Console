"""Chapter 23 domain acceptance checks."""
import copy
import jsonschema
import pytest
from companion.config import PROFILE, domain
from companion.policy import DomainError


def record_fixture():
    return {**copy.deepcopy(PROFILE["records"][0]), "version": 1, "source": "sandbox://fixture", "observed_at": "2026-11-10"}


def test_capabilities_return_typed_tenant_governance_results():
    record = record_fixture()
    results = {}
    for descriptor in PROFILE["capabilities"]:
        handler, _ = domain.CAPABILITIES[descriptor["name"]]
        results[descriptor["name"]] = handler(record, descriptor["example_parameters"])
    assert results["retention_request"].allowed
    assert results["retention_request"].proposed_patch == {"retention_request_days": 30}
    assert results["tenant_aware_resource_lookup"].account_reference == "Customer pseudonym A"
    assert results["entitlement_reporting"].granted
    assert results["integration_health"].status == "simulated"
    assert len({type(result) for result in results.values()}) == len(PROFILE["capabilities"])


def test_retention_checks_entitlement_residency_minimum_and_legal_hold():
    record = record_fixture()
    parameters = PROFILE["example_parameters"]
    assert not domain.retention_request(record, {**parameters, "region": "US"}).allowed
    assert not domain.retention_request(record, {**parameters, "retention_days": 29}).allowed
    held = record_fixture()
    held["data"]["legal_hold"] = True
    assert not domain.retention_request(held, parameters).allowed
    unentitled = record_fixture()
    unentitled["data"]["entitlements"].remove("retention.request")
    assert not domain.retention_request(unentitled, parameters).allowed


def test_unknown_entitlements_and_schemas_are_rejected():
    with pytest.raises(DomainError, match="published governance catalogue"):
        domain.entitlement_reporting(record_fixture(), {"entitlement": "tenant.override"})
    for descriptor in PROFILE["capabilities"]:
        jsonschema.validate(descriptor["example_parameters"], descriptor["parameter_schema"])
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate({"tenant_override": "workspace-west"}, descriptor["parameter_schema"])


def test_all_domain_entities_and_capabilities_are_declared():
    assert PROFILE["chapter"] == 23
    assert len(PROFILE["entities"]) >= 4
    assert len(PROFILE["capabilities"]) == 4
    jsonschema.validate(PROFILE["records"][0]["data"], PROFILE["record_schema"])
