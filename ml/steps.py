import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split

MODEL_NAME = "iris-classifier"


def parent(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return path


def preprocess(a):
    df = load_iris(as_frame=True).frame
    df.columns = ["sepal_length", "sepal_width", "petal_length", "petal_width", "target"]
    train, test = train_test_split(df, test_size=0.2, random_state=42, stratify=df["target"])
    train.to_csv(parent(a.train_data), index=False)
    test.to_csv(parent(a.test_data), index=False)
    print(f"train rows={len(train)} test rows={len(test)}")


def train(a):
    df = pd.read_csv(a.train_data)
    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(df.drop(columns="target"), df["target"])
    joblib.dump(model, parent(a.model))
    print("model trained")


def evaluate(a):
    df = pd.read_csv(a.test_data)
    pred = joblib.load(a.model).predict(df.drop(columns="target"))
    metrics = {
        "accuracy": float(accuracy_score(df["target"], pred)),
        "f1_macro": float(f1_score(df["target"], pred, average="macro")),
    }
    Path(parent(a.metrics)).write_text(json.dumps(metrics))
    print(metrics)


def package(a):
    import mlflow
    import mlflow.sklearn
    from mlflow.models import infer_signature
    from mlflow.tracking import MlflowClient

    metrics = json.loads(Path(a.metrics).read_text())
    if metrics["accuracy"] < 0.85:
        raise SystemExit(f"accuracy kam hai: {metrics}")
    model = joblib.load(a.model)
    sample = pd.read_csv(a.test_data).drop(columns="target").head(3)

    mlflow.set_tracking_uri(a.tracking_uri)
    mlflow.set_experiment("iris-experiment")
    with mlflow.start_run():
        mlflow.log_param("n_estimators", 100)
        mlflow.log_metrics(metrics)
        info = mlflow.sklearn.log_model(
            model, "model",
            signature=infer_signature(sample, model.predict(sample)),
            input_example=sample,
            registered_model_name=MODEL_NAME,
        )

    client = MlflowClient()
    version = str(info.registered_model_version)
    for stage in ("Staging", "Production"):
        client.transition_model_version_stage(
            MODEL_NAME, version, stage, archive_existing_versions=True)
        print(f"{MODEL_NAME} v{version} -> {stage}")
    client.set_registered_model_alias(MODEL_NAME, "champion", version)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["preprocess", "train", "evaluate", "package"])
    for name in ("train-data", "test-data", "model", "metrics", "tracking-uri"):
        p.add_argument(f"--{name}")
    args = p.parse_args()
    globals()[args.step](args)
