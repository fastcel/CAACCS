from adaptive_selector.model import train_and_save

if __name__ == "__main__":
    _, metrics = train_and_save()
    print("CAACCS selector model trained.")
    for key, value in metrics.items():
        print(f"{key}: {value}")
