# Cloud and infrastructure capabilities

Cloud tools are optional integrations. Their availability depends on installed SDKs/CLIs, valid credentials, IAM permissions, selected region and account configuration. No cloud account is required for local development tools.

## AWS

When boto3 is installed, the application uses it; otherwise it can use the AWS CLI. Current registered operations include:

- EC2 instance inventory and start/stop/reboot.
- S3 bucket and object listing.
- Cost Explorer month-to-date service spend and a simple linear projection.
- Security-group ingress review for world-open rules and sensitive ports.
- EBS volume inventory, including unattached and unencrypted findings.
- CloudWatch log event retrieval.
- Elastic IP inventory, highlighting allocations without an association.
- RDS database inventory, including engine, size, status, public accessibility and Multi-AZ state.

The EIP and RDS additions are read-only inventory. They do not release addresses, modify security groups, delete volumes, change database settings or remediate findings.

## DigitalOcean, Hetzner and Google Cloud

The `cloud_cli` tool exposes read-only inventory commands for selected resources using `doctl`, `hcloud` and `gcloud`. Run `/tool toolchain` to see whether those CLIs are installed. Authenticate them using each provider's supported method before use.

## Operational boundaries

This is a growing collection of practical operations, not complete multi-cloud coverage. It does not currently reconcile desired state, provide a full Terraform/OpenTofu lifecycle, or guarantee cost attribution for every resource. Inventory output is only as complete as the permissions and APIs used.

Cloud API calls can incur charges. The AWS Cost Explorer API itself may be billable. Check the provider's current pricing and IAM documentation before enabling access.

For safer adoption, start with read-only credentials and a test account. Review [the security model](SECURITY.md) before granting write permissions.

## Calling inventory tools

Use these commands from the REPL (adjust the region to match your account):

```text
/tool aws_eip region=us-east-1
/tool aws_rds_list region=us-east-1
/tool aws_ebs_snapshots region=us-east-1
/tool aws_nat_gateways region=us-east-1
```

These are inventory calls only. They do not delete, release, stop or modify the listed resources. The NAT gateway and unattached-address findings are prompts for human cost review, not automatic savings estimates.
