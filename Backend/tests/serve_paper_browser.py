"""Private disposable synthetic server used only by browser tests."""
from pathlib import Path
import sys
import os
from tempfile import TemporaryDirectory
import uvicorn

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Backend'))
sys.path.insert(0,str(ROOT/'EA/Tests/IntegratedPaper'))
from build_kernel import compile_kernel
from app.paper_system import create_paper_app

if __name__=='__main__':
    with TemporaryDirectory(prefix='tickframe-paper-browser-') as directory:
        root=Path(directory)
        kernel=compile_kernel(root/'kernel')
        uvicorn.run(create_paper_app(kernel,archive_path=root/'runs.sqlite3',workspace_path=root/'workspace.sqlite3'),host='127.0.0.1',port=int(os.environ.get('PAPER_BROWSER_PORT','5198')),log_level='warning')
