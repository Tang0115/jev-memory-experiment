"""Set before numpy loads: one BLAS thread. With more, launching a subprocess (every Claude call)
while another thread is in a matrix product can deadlock the whole run (reproduced 2026-12-22)."""
import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
