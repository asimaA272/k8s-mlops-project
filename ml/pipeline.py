import os

from kfp import compiler, dsl
from kfp.dsl import Artifact, Dataset, Input, Model, Output

IMAGE = os.environ.get("IMAGE", "iris-ml:1.0")
CMD = ["python", "/app/steps.py"]


@dsl.container_component
def preprocess(train_data: Output[Dataset], test_data: Output[Dataset]):
    return dsl.ContainerSpec(image=IMAGE, command=CMD, args=[
        "preprocess", "--train-data", train_data.path, "--test-data", test_data.path])


@dsl.container_component
def train(train_data: Input[Dataset], model: Output[Model]):
    return dsl.ContainerSpec(image=IMAGE, command=CMD, args=[
        "train", "--train-data", train_data.path, "--model", model.path])


@dsl.container_component
def evaluate(test_data: Input[Dataset], model: Input[Model], metrics: Output[Artifact]):
    return dsl.ContainerSpec(image=IMAGE, command=CMD, args=[
        "evaluate", "--test-data", test_data.path, "--model", model.path,
        "--metrics", metrics.path])


@dsl.container_component
def package(test_data: Input[Dataset], model: Input[Model], metrics: Input[Artifact],
            tracking_uri: str):
    return dsl.ContainerSpec(image=IMAGE, command=CMD, args=[
        "package", "--test-data", test_data.path, "--model", model.path,
        "--metrics", metrics.path, "--tracking-uri", tracking_uri])


@dsl.pipeline(name="iris-mlops-pipeline")
def iris_pipeline(tracking_uri: str = "http://mlflow.mlflow.svc.cluster.local:5000"):
    data = preprocess()
    fit = train(train_data=data.outputs["train_data"])
    score = evaluate(test_data=data.outputs["test_data"], model=fit.outputs["model"])
    reg = package(test_data=data.outputs["test_data"], model=fit.outputs["model"],
                  metrics=score.outputs["metrics"], tracking_uri=tracking_uri)
    for task in (data, fit, score, reg):
        task.set_caching_options(False)


if __name__ == "__main__":
    compiler.Compiler().compile(iris_pipeline, "iris_pipeline.yaml")
    print(f"compiled: iris_pipeline.yaml (image={IMAGE})")
