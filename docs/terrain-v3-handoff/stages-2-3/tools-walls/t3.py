import importlib
for m in ("matplotlib","PIL","cv2"):
    try: print(m,importlib.import_module(m).__version__)
    except Exception as e: print(m,e)
