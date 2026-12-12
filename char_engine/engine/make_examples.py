import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from concurrent.futures import ThreadPoolExecutor
from engine.generate import make
from engine.examples import EX
OUT = sys.argv[1]
names = sys.argv[2:]
todo = [c for c in EX if not names or c["name"] in names]
with ThreadPoolExecutor(2) as ex:
    for r in ex.map(lambda c: make(c, OUT, log=lambda m: print(m, flush=True)), todo):
        pass
