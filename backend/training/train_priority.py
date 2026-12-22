"""Train the source-priority classifier (Model C input): TF-IDF + Logistic Regression."""
import argparse

from training.modeling import train_model

CONFIGS = [{"algorithm": "logistic_regression", "C": c} for c in (1.0, 4.0, 16.0, 64.0)]

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["real", "fixture"], default="real")
    train_model("priority", "priority", CONFIGS, parser.parse_args().dataset)
