"""Private disposable destructive-file browser fixture; never production imported."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from typing import Literal
import uvicorn
from pydantic import BaseModel, ConfigDict
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Backend'));sys.path.insert(0,str(ROOT/'EA/Tests/IntegratedPaper'))
from build_kernel import compile_kernel
from app.paper_system import create_paper_app
class Damage(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    store:Literal['workspace','archive']
    operation:Literal['remove','restore']
if __name__=='__main__':
    with TemporaryDirectory(prefix='tickframe-storage-browser-') as folder:
        root=Path(folder);kernel=compile_kernel(root/'kernel')
        app=create_paper_app(kernel,archive_path=root/'archive.sqlite3',workspace_path=root/'workspace.sqlite3')
        @app.post('/__test/storage')
        def fixture_damage(data:Damage):
            path=root/f'{data.store}.sqlite3';held=root/f'{data.store}.held'
            if data.operation=='remove': path.rename(held)
            else: held.rename(path)
            return {'fixture_only':True}
        uvicorn.run(app,host='127.0.0.1',port=5195,log_level='warning')
