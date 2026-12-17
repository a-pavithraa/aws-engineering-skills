"""Run the alarm-topic example in a temporary directory. No Terraform apply."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import copier

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests/scripts"))
from terraform_cache import share_plugin_cache

share_plugin_cache()
with tempfile.TemporaryDirectory(prefix="alarm-demo-") as folder:
    project = Path(folder) / "service"
    copier.run_copy(str(ROOT / "skills/creating-aws-projects/templates/apigw-lambda"), str(project),
                    data=dict(project_name="alarm-demo", aws_region="us-east-1", environment="dev",
                              auth_mode="iam", log_retention_days=14), defaults=True, quiet=True, unsafe=False)
    subprocess.run([sys.executable, ROOT / "skills/aws-iac-team-harness/scripts/apply_harness.py", project],
                   check=True, stdout=subprocess.DEVNULL)
    tf = project / "infra/observability.tf"
    original = tf.read_text(encoding="utf-8")
    broken = original.replace("kms_master_key_id = aws_kms_key.alarms.arn", 'kms_master_key_id = "alias/aws/sns"')
    if broken == original:
        raise SystemExit("The template changed. Check the alarm topic before rerunning.")
    for label, source in [("before", broken), ("after", original)]:
        tf.write_text(source, encoding="utf-8", newline="\n")
        result = subprocess.run([sys.executable, "harness/check.py", ".", "--json"], cwd=project,
                                stdout=subprocess.PIPE, encoding="utf-8")
        report = json.loads(result.stdout)
        print(label, result.returncode, flush=True)
        print(json.dumps(report, indent=2), flush=True)
        ids = [f["id"] for check in report["checks"] for f in check["findings"]]
        if label == "before" and (result.returncode != 1 or "HARNESS_AWS_3" not in ids):
            raise SystemExit("Expected the alarm key finding. Review the check results above.")
        if label == "after" and result.returncode != 0:
            raise SystemExit("The restored template did not pass. Review the check results above.")
