from __future__ import annotations

from tools import cloud


def test_aws_eip_reports_unattached_allocations(monkeypatch):
    monkeypatch.setattr(cloud, "_aws", lambda *a, **k: {
        "ok": True, "data": {"Addresses": [
            {"AllocationId": "eipalloc-free", "PublicIp": "203.0.113.10"},
            {"AllocationId": "eipalloc-used", "PublicIp": "203.0.113.11", "InstanceId": "i-123"},
        ]},
    })
    result = cloud.aws_eip()
    assert result["ok"]
    assert result["unattached"] == 1
    assert "eipalloc-free" in result["output"]
    assert "UNATTACHED" in result["output"]


def test_aws_rds_inventory_does_not_display_credentials(monkeypatch):
    monkeypatch.setattr(cloud, "_aws", lambda *a, **k: {
        "ok": True, "data": {"DBInstances": [{
            "DBInstanceIdentifier": "production-db", "Engine": "postgres",
            "DBInstanceClass": "db.t4g.micro", "DBInstanceStatus": "available",
            "AllocatedStorage": 30, "PubliclyAccessible": False, "MultiAZ": True,
            "MasterUserPassword": "must-never-be-shown",
        }]},
    })
    result = cloud.aws_rds_list()
    assert result["ok"]
    assert "production-db" in result["output"]
    assert "public=False" in result["output"]
    assert "must-never-be-shown" not in result["output"]

def test_aws_ebs_snapshots_only_requests_account_owned_snapshots(monkeypatch):
    seen = {}
    def fake_aws(*args, **kwargs):
        seen["args"] = args
        seen["kwargs"] = kwargs
        return {"ok": True, "data": {"Snapshots": [
            {"SnapshotId": "snap-1", "State": "completed", "VolumeSize": 8,
             "VolumeId": "vol-1", "StartTime": "2026-12-01T10:00:00Z"},
        ]}}
    monkeypatch.setattr(cloud, "_aws", fake_aws)
    result = cloud.aws_ebs_snapshots()
    assert result["ok"]
    assert "snap-1" in result["output"]
    assert seen["args"][1] == "describe_snapshots"
    assert seen["args"][3] == {"OwnerIds": ["self"]}


def test_aws_nat_gateway_inventory_is_read_only(monkeypatch):
    monkeypatch.setattr(cloud, "_aws", lambda *a, **k: {
        "ok": True, "data": {"NatGateways": [
            {"NatGatewayId": "nat-1", "State": "available", "SubnetId": "subnet-1",
             "VpcId": "vpc-1", "NatGatewayAddresses": [{"PublicIp": "198.51.100.2"}]},
        ]},
    })
    result = cloud.aws_nat_gateways()
    assert result["ok"]
    assert "nat-1" in result["output"]
    assert "198.51.100.2" in result["output"]
