"""Train the queue classifier (Model B): TF-IDF with Logistic Regression or LinearSVC."""
import argparse

from training.modeling import train_model

CONFIGS = [{"algorithm": "logistic_regression", "C": c} for c in (1.0, 4.0, 16.0)]
CONFIGS += [{"algorithm": "linear_svc", "C": c} for c in (0.1, 0.4, 1.0, 3.0, 10.0)]

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["real", "fixture"], default="real")
    train_model("classifier", "queue", CONFIGS, parser.parse_args().dataset)
