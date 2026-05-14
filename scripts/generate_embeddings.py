from __future__ import annotations

import argparse

from src.services.training_service import train_model


def main():
    parser = argparse.ArgumentParser(description="Build FaceNet embedding gallery from dataset samples.")
    _ = parser.parse_args()
    train_model()


if __name__ == "__main__":
    main()

