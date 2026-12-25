import multiprocessing
import sys

from beatreel.main import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
