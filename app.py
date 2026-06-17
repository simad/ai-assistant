#!/usr/bin/env python3
"""Astra — entry point: start the autonomic loop, then launch the TUI."""

from src.brain.autonomic import initialize_ans
from src.skin.terminal import AstraTUI


def main():
    # Workspace directories are created on import of config.
    initialize_ans()
    AstraTUI().run()


if __name__ == "__main__":
    main()
