"""Read-only national package CLI; see app.national_package for safety limits."""
from pathlib import Path
import sys

local_backend=Path(__file__).resolve().parents[1]/'services'/'backend'
if local_backend.is_dir():sys.path.insert(0,str(local_backend))
from app.national_package import main

if __name__=='__main__':main()
