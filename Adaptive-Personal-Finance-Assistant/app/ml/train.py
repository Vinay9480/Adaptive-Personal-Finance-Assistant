"""
Training CLI — run to train all ML models.

Usage:
    python app/ml/train.py             # train classifier only
    python app/ml/train.py --all       # train classifier + generate dataset if missing
    python app/ml/train.py --force     # retrain even if models exist
"""

import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))


def main():
    parser = argparse.ArgumentParser(description="FinanceIQ ML trainer")
    parser.add_argument("--all",   action="store_true", help="Generate dataset if missing, then train")
    parser.add_argument("--force", action="store_true", help="Retrain even if models already exist")
    args = parser.parse_args()

    from app.ml.classifier import (
        train, MODEL_PATH, ENCODER_PATH, DATA_PATH,
        MODELS_DIR, BASE_DIR
    )

    # Generate dataset if needed
    if args.all and not DATA_PATH.exists():
        print("📦 Dataset missing — generating...")
        import subprocess
        gen_script = BASE_DIR / "data" / "synthetic" / "generate_dataset.py"
        subprocess.run([sys.executable, str(gen_script)], check=True)

    # Check if training is needed
    if not args.force and MODEL_PATH.exists() and ENCODER_PATH.exists():
        print(f"✓  Models already exist in {MODELS_DIR}. Use --force to retrain.")
        return

    if not DATA_PATH.exists():
        print(f"❌ Dataset not found at {DATA_PATH}")
        print("   Run first: python data/synthetic/generate_dataset.py")
        sys.exit(1)

    print("\n🚀 Training NLP Expense Classifier")
    print("   Algorithm: TF-IDF (1-2 gram) + Logistic Regression")
    print("   Data:", DATA_PATH)
    print()

    metrics = train(verbose=True)

    print(f"\n{'─'*50}")
    print(f"  Final test accuracy : {metrics['accuracy']*100:.1f}%")
    print(f"  5-fold CV           : {metrics['cv_mean']*100:.1f}% ± {metrics['cv_std']*100:.1f}%")
    print(f"  Training samples    : {metrics['n_train']:,}")
    print(f"{'─'*50}\n")


if __name__ == "__main__":
    main()
