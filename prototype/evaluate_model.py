from adaptive_selector.data import load_development_summary
from adaptive_selector.model import evaluate_grouped

if __name__ == "__main__":
    metrics = evaluate_grouped(load_development_summary())
    for key, value in metrics.items():
        print(f"{key}: {value}")
