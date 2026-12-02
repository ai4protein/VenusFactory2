"""Separate, bounded CPU worker; no external model provider calls."""
import sys
from backend.web_v2.model_platform import Platform

if __name__ == '__main__':
    Platform().execute(sys.argv[1])
