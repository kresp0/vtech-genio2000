import sys
from pathlib import Path
R = Path(__file__).resolve().parent
sys.path[:0] = [str(R), str(R.parent / "host")]
