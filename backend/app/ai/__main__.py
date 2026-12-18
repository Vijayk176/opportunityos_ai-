"""python -m app.ai embed [--rebuild]   compute embeddings for opportunities and student profiles."""
import argparse

from app.ai.embed_service import run_cli

parser = argparse.ArgumentParser(prog="python -m app.ai")
parser.add_argument("command", choices=["embed"])
parser.add_argument("--rebuild", action="store_true", help="re-embed everything, not only missing vectors")
args = parser.parse_args()
run_cli(rebuild=args.rebuild)
