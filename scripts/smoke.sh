#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
region=$(terraform -chdir=infra output -raw region)
input=$(terraform -chdir=infra output -raw input_bucket)
reports=$(terraform -chdir=infra output -raw report_bucket)
stamp=$(basename "$tmp")
printf '{"control":"AC-2","status":"reviewed"}\n' > "$tmp/valid.json"
printf '{"control":\n' > "$tmp/invalid.json"

for file in valid invalid; do
  key="incoming/$stamp/$file.json"
  version=$(aws --region "$region" s3api put-object --bucket "$input" \
    --key "$key" --body "$tmp/$file.json" --query VersionId --output text)
  report_key=$(python3 - "$input" "$key" "$version" <<'PY'
import hashlib, json, sys
payload = json.dumps(sys.argv[1:], separators=(",", ":")).encode()
print("reports/" + hashlib.sha256(payload).hexdigest() + ".json")
PY
  )
  found=false
  for attempt in {1..30}; do
    if aws --region "$region" s3api get-object --bucket "$reports" \
      --key "$report_key" "$tmp/$file.report.json" > /dev/null 2>"$tmp/aws-error"; then
      found=true
      break
    fi
    sleep 2
  done
  if [[ "$found" != true ]]; then
    cat "$tmp/aws-error" >&2
    exit 1
  fi
  python3 - "$file" "$tmp" "$key" "$version" <<'PY'
import hashlib, json, sys
from pathlib import Path

label, directory, key, version = sys.argv[1:]
folder = Path(directory)
data = (folder / f"{label}.json").read_bytes()
report = json.loads((folder / f"{label}.report.json").read_text())
assert report["source_key"] == key, report
assert report["source_version"] == version, report
assert report["size_bytes"] == len(data), report
assert report["sha256"] == hashlib.sha256(data).hexdigest(), report
assert report["status"] == ("accepted" if label == "valid" else "rejected"), report
if label == "invalid":
    assert report["reason"] == "invalid_format", report
print(json.dumps(report, indent=2))
PY
done
