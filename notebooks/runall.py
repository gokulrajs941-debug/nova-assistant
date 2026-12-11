"""Makes Run All safe in the notebooks that record, download or train.

    import runall                 # in the first cell
    DONE = os.path.exists(...)    # whatever this notebook saves at the end

    %%skip_if DONE                # first line of a slow / recording cell
    ...

Once the thing is saved the cell just prints "skipped" instead of recording or training again.
REDO = True at the top of a notebook runs everything for real again.
"""
from IPython import get_ipython
from IPython.core.magic import register_cell_magic


@register_cell_magic
def skip_if(line, cell):
    ns = get_ipython().user_ns
    if eval(line, ns) and not ns.get("REDO", False):
        print("skipped - already done and saved (REDO = True at the top to run it again)")
        return
    get_ipython().run_cell(cell)
