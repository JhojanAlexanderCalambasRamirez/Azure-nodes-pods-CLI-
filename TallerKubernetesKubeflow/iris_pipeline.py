from kfp import dsl, compiler
from kfp.dsl import Input, Output, Dataset, Model


@dsl.component(
    base_image="python:3.11",
    packages_to_install=["scikit-learn==1.5.1", "pandas==2.2.2", "joblib==1.4.2"]
)
def load_split_data(
    x_train: Output[Dataset],
    x_test: Output[Dataset],
    y_train: Output[Dataset],
    y_test: Output[Dataset],
    test_size: float = 0.2,
    random_state: int = 42,
):
    from sklearn.datasets import load_iris
    from sklearn.model_selection import train_test_split
    import pandas as pd

    iris = load_iris(as_frame=True)
    X = iris.data
    y = iris.target

    X_train_df, X_test_df, y_train_df, y_test_df = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=y,
    )

    X_train_df.to_csv(x_train.path, index=False)
    X_test_df.to_csv(x_test.path, index=False)
    y_train_df.to_frame(name="target").to_csv(y_train.path, index=False)
    y_test_df.to_frame(name="target").to_csv(y_test.path, index=False)


@dsl.component(
    base_image="python:3.11",
    packages_to_install=["scikit-learn==1.5.1", "pandas==2.2.2", "joblib==1.4.2"]
)
def train_model(
    x_train: Input[Dataset],
    y_train: Input[Dataset],
    model: Output[Model],
    n_estimators: int = 100,
    random_state: int = 42,
):
    import pandas as pd
    import joblib
    from sklearn.ensemble import RandomForestClassifier

    X_train_df = pd.read_csv(x_train.path)
    y_train_df = pd.read_csv(y_train.path)

    clf = RandomForestClassifier(
        n_estimators=n_estimators,
        random_state=random_state
    )
    clf.fit(X_train_df, y_train_df["target"])

    joblib.dump(clf, model.path)


@dsl.component(
    base_image="python:3.11",
    packages_to_install=["scikit-learn==1.5.1", "pandas==2.2.2", "joblib==1.4.2"]
)
def evaluate_model(
    x_test: Input[Dataset],
    y_test: Input[Dataset],
    model: Input[Model],
) -> str:
    import pandas as pd
    import joblib
    from sklearn.metrics import accuracy_score, classification_report

    X_test_df = pd.read_csv(x_test.path)
    y_test_df = pd.read_csv(y_test.path)

    clf = joblib.load(model.path)
    preds = clf.predict(X_test_df)

    acc = accuracy_score(y_test_df["target"], preds)
    report = classification_report(y_test_df["target"], preds)

    result = f"Accuracy: {acc:.4f}\n\nClassification report:\n{report}"
    print(result)
    return result


@dsl.pipeline(
    name="iris-ml-pipeline",
    description="Pipeline simple de ML con Iris y RandomForest"
)
def iris_pipeline(
    test_size: float = 0.2,
    random_state: int = 42,
    n_estimators: int = 100,
):
    split_task = load_split_data(
        test_size=test_size,
        random_state=random_state,
    )

    train_task = train_model(
        x_train=split_task.outputs["x_train"],
        y_train=split_task.outputs["y_train"],
        n_estimators=n_estimators,
        random_state=random_state,
    )

    evaluate_model(
        x_test=split_task.outputs["x_test"],
        y_test=split_task.outputs["y_test"],
        model=train_task.outputs["model"],
    )


if __name__ == "__main__":
    compiler.Compiler().compile(
        pipeline_func=iris_pipeline,
        package_path="iris_pipeline.yaml"
    )