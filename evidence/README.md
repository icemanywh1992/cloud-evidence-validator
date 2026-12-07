# Verification evidence

Verified in AWS `us-west-2` and GitHub Actions.

| Check | Observed result |
|---|---|
| Terraform apply | 15 resources added, 0 changed, 0 destroyed |
| Valid JSON upload | Accepted, 39 bytes |
| Malformed JSON upload | Rejected with `invalid_format`, 12 bytes |
| Live smoke test | Exit 0. Verified report keys, object versions, byte counts, and SHA-256 digests for both uploads. |
| CloudWatch | Logged both `accepted` and `rejected` outcomes |
| Lambda role | `s3:GetObjectVersion`, `s3:PutObject`, `logs:CreateLogStream`, and `logs:PutLogEvents` |
| GitHub Actions | [Python tests, Terraform checks, and Lambda packaging all passed](https://github.com/icemanywh1992/cloud-evidence-validator/actions/runs/47915579808) |

## AWS deployment and smoke test

![CloudShell output showing the successful Terraform apply, both validation reports, the CloudWatch statuses, and the Lambda role permissions](aws-live-verification.jpg)

## GitHub Actions

![GitHub Actions run with passing Python, Terraform, and package jobs](github-actions-checks.jpg)
