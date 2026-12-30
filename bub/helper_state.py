"""The running helper, whether it was started as a program or loaded by a test."""
import sys
def _h(): return sys.modules["__main__"] if hasattr(sys.modules["__main__"], "plan_quiet") else sys.modules["helper"]
def TOLD(): return _h().TOLD
def TRIES(): return _h().TRIES
