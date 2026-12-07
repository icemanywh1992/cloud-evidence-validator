# Verification evidence

Live AWS deployment and GitHub Actions execution are pending. Capture these results after running them in the lab account.

| Capture | What to show |
|---|---|
| Terraform apply | Successful apply summary and outputs |
| AWS IAM | Execution policy scoped to input versions, report writes, and the function's log group |
| Live smoke test | Accepted and rejected JSON reports from `bash scripts/smoke.sh` |
| CloudWatch | Matching report identifiers and statuses |
| GitHub Actions | Green Python, Terraform, and package jobs on the submitted commit |

Save the screenshots here and link them from the project README. Redact sensitive account information before committing.
