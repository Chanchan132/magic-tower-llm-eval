"""Black Tower development CLI, also available as magic-tower-eval rc7."""
import argparse
import sys

from .cli import configure, main


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    configure(parser)
    sys.exit(main(parser.parse_args()))
