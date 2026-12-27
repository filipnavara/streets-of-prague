import concurrent.futures as cf, sys, unittest, os
P = cf.ProcessPoolExecutor
CAP = int(os.environ.get("CAP", "5"))
class Capped(P):
    def __init__(self, n=None, *a, **k):
        n = k.pop("max_workers", n); super().__init__(min(n or CAP, CAP), *a, **k)
if __name__ == "__main__":
    cf.ProcessPoolExecutor = Capped; cf.process.ProcessPoolExecutor = Capped
    sys.path.insert(0, "."); unittest.main(module=None, argv=["unittest", "discover", "-p", "test_terrain3*.py"])
