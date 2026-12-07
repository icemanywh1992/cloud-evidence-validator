# Cloud Evidence Validator

IT 3200 Cloud Computing Final Project · Wing Yee

Teams collecting audit evidence need a repeatable way to detect malformed files and record fingerprints for the exact versions they received. This AWS pipeline checks uploaded JSON and CSV files and writes a structured validation report for each upload. A valid structure and hash establish what was received. Verifying authorship and assessing the evidence itself require separate controls.

## Architecture

```mermaid
flowchart LR
    U["Evidence uploader"] -->|Put under incoming/| I["Private S3 input bucket"]
    I -->|ObjectCreated event| L["Python Lambda"]
    L -->|Read exact version| I
    L -->|Write acceptance or rejection| R["Private S3 report bucket"]
    L -->|Record outcome| C["CloudWatch Logs"]
```

S3 versioning lets Lambda read the upload that generated the event even when the same key has since been overwritten. Lambda checks size before downloading, computes a SHA-256 fingerprint for files up to 2 MiB, and validates the extension and structure. Reports identify the input bucket, key, object version, byte count, status, and fingerprint when computed. The report path is derived from the source bucket, key, and version, so a retried event overwrites the same report. Separate buckets prevent report writes from retriggering validation.

## Prerequisites

Install [Terraform](https://developer.hashicorp.com/terraform/install) 1.11 or later in the 1.x series, [AWS CLI v2](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), Python 3.13, and Bash for the smoke test. Authenticate using temporary credentials for your AWS lab account. If you use IAM Identity Center, sign in with `aws sso login --profile YOUR_PROFILE`, then export `AWS_PROFILE=YOUR_PROFILE`. Confirm the account with `aws sts get-caller-identity`.

## Deploy

From the repository root:

```bash
terraform -chdir=infra init
terraform -chdir=infra fmt -check
terraform -chdir=infra validate
terraform -chdir=infra plan -out=deploy.tfplan
terraform -chdir=infra apply deploy.tfplan
terraform -chdir=infra output
```

The default region is `us-west-2`. Override the region or the resource name with `-var='region=us-east-1'` or `-var='name=your-unique-validator'` during planning. Terraform packages the Lambda and provisions both buckets, their security settings and notification, execution identity, and the log group. Keep the local Terraform state private and available for cleanup. For a newly enabled input bucket, allow up to 15 minutes for S3 versioning to propagate before the first smoke test.

## Identity and permissions

| Identity | Scope |
|---|---|
| Terraform deployer | Provision the specified S3, IAM, Lambda, and CloudWatch Logs resources. Needs `iam:PassRole` for the execution role. |
| Lambda execution role | Read input object versions under `incoming/`, write JSON under the report bucket's `reports/`, and create streams and write events in its own log group. |
| S3 event source | Invoke this function only from the deployment account's input bucket. |
| Smoke-test operator | Read local Terraform outputs, upload sample input objects, and retrieve generated reports. |

Both buckets block public access, use SSE-S3 encryption, and deny requests over insecure transport. Lambda logs the report identifier and status. Keep real evidence, AWS credentials, Terraform state, and unredacted account details out of GitHub.

## Test and demonstrate

```bash
python3 -m unittest discover -s tests -v
bash scripts/smoke.sh
aws logs tail "$(terraform -chdir=infra output -raw log_group)" \
  --region "$(terraform -chdir=infra output -raw region)" --since 15m
```

The local suite checks the known SHA-256 of a sample, malformed inputs, CSV quoting, exact version selection, retry behavior, and the size limit. The live script uploads one valid and one malformed JSON file, waits for the S3 event pipeline, and verifies the resulting reports against the source versions, byte counts, hashes, and expected outcomes.

## CI/CD

GitHub Actions runs Python tests and Terraform formatting and validation in parallel on pushes and pull requests. A package job runs after both checks pass and uploads the Lambda ZIP as a workflow artifact. The workflow uses read-only repository access and runs without AWS credentials. Deployments use the lab account and the Terraform commands above.

## Results and screenshots

See [evidence](evidence/README.md) for verification status and capture points.

## Cleanup

After saving the evidence, remove demo objects from both buckets. Use S3's version view on the input bucket to remove demo object versions and delete markers. Then run `terraform -chdir=infra destroy` using the original account and state file.
