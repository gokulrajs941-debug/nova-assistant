
import os as _os
# newer transformers fetch "hub kernels" (compiled code from the internet) for some layers by default.
# Nova runs its own models offline - no downloaded code, please
_os.environ.setdefault("USE_HUB_KERNELS", "0")
