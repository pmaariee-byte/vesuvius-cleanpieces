"""Clean single-sheet pieces from a published papyrus surface prediction."""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_v] = '1'       # one thread each: less memory, same numbers every time
__version__ = '1.0.0'
