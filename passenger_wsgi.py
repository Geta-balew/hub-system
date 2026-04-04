import sys
import os

# Add app directory to path
INTERP = os.path.expanduser("~/virtualenv/hub_system/3.11/bin/python3")
if sys.executable != INTERP:
    os.execl(INTERP, INTERP, *sys.argv)

sys.path.insert(0, os.path.dirname(__file__))

from app import app as application
