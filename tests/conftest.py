"""Tests never use the user's own program folder: a window that closes there once deleted the copy of unsaved work."""
import os
import tempfile

os.environ["RCSRANGE_USER"] = tempfile.mkdtemp(prefix="rcs-tests-")
