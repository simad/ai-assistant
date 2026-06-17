import logging
import sys
# Create a custom logger
logger = logging.getLogger("astra")

# Create a handler (console output)
handler = logging.StreamHandler()
formatter = logging.Formatter('%(levelname)s: %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

# Set initial level
logger.setLevel(logging.INFO)


class LogRedirector:
    def __init__(self, widget):
        self.widget = widget

    def write(self, s):
        if s.strip():  # Avoid logging empty newlines
            self.widget.write(s.strip())

    def flush(self):
        # Required for sys.stdout compatibility
        pass
