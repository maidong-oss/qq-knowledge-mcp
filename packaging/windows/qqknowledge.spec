"""Build from repository root: pyinstaller packaging/windows/qqknowledge.spec."""
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules, copy_metadata

root = Path(SPECPATH).parents[1]
package = root / 'plugins' / 'qq-knowledge'
metadata = []
for name in ('mcp', 'pydantic', 'pydantic_core', 'anyio', 'httpx', 'jsonschema'):
    metadata += copy_metadata(name)
a = Analysis(
    [str(Path(SPECPATH) / 'entry.py')],
    pathex=[str(package)],
    binaries=[],
    datas=metadata + [(str(package / 'qq_knowledge' / 'assets'), 'assets')],
    hiddenimports=collect_submodules('qq_knowledge') + ['win32crypt', 'win32security', 'win32file',
        'win32api', 'win32con', 'win32job', 'pywintypes', 'win32timezone', 'tkinter', 'tkinter.ttk'],
    excludes=[
        'pytest', 'ruff', 'pip', 'setuptools', 'build', 'pip_audit',
        'pandas', 'numpy', 'matplotlib', 'scipy', 'tensorflow', 'torch',
        'IPython', 'jedi', 'parso', 'PIL', 'fsspec', 'numba', 'llvmlite',
        'gradio', 'win32com', 'pythoncom', 'pytest', 'pygments',
        'notebook', 'jupyter', 'IPython', 'tornado', 'zmq', 'docutils',
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)
cli = EXE(pyz, a.scripts, [], exclude_binaries=True, name='qqk', console=True, upx=False)
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name='QQKnowledge', console=False, upx=False)
coll = COLLECT(cli, gui, a.binaries, a.datas, strip=False, upx=False, name='QQKnowledge')
