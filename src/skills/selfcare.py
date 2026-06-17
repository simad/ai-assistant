from src.system.logger import logger
import logging

def toggle_debug(enabled: bool):
    if enabled:
        logger.setLevel(logging.DEBUG)
        return "System logs set to DEBUG level."
    else:
        logger.setLevel(logging.INFO)
        return "System logs set to INFO level (Quiet)."
