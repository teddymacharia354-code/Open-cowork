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
