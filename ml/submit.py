import sys
import time

import kfp

client = kfp.Client(host="http://127.0.0.1:8085")
run = client.create_run_from_pipeline_package(
    "iris_pipeline.yaml", arguments={}, experiment_name="iris-experiment",
    run_name=f"iris-run-{int(time.time())}", enable_caching=False)
print("run id:", run.run_id)
result = client.wait_for_run_completion(run.run_id, timeout=1800)
print("state:", result.state)
sys.exit(0 if str(result.state).upper().endswith("SUCCEEDED") else 1)
