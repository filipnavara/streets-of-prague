"""capped.py: unittest discover of the suite with every process pool held to 3 workers"""
import concurrent.futures as cf, sys, unittest
P = cf.ProcessPoolExecutor
class Capped(P):
    def __init__(self, n=None, *a, **k):
        n = k.pop("max_workers", n); super().__init__(min(n or 3, int(__import__("os").environ.get("CAP",3))), *a, **k)
if __name__ == "__main__":
    cf.ProcessPoolExecutor = Capped; cf.process.ProcessPoolExecutor = Capped
    sys.path.insert(0, "."); unittest.main(module=None, argv=["unittest", "discover", "-p", "test_terrain3*.py"])
