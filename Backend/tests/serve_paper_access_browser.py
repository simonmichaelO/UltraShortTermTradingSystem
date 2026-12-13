"""Private disposable browser fixture. Synthetic credentials and test clock routes ONLY here.

Never imported by the production/local Paper entry point; never bind externally.
"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import pyotp
import uvicorn
from pydantic import BaseModel,ConfigDict,StrictInt,Field
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Backend'));sys.path.insert(0,str(ROOT/'EA/Tests/IntegratedPaper'))
from build_kernel import compile_kernel
from app.paper_system import create_paper_app
from app.security.paper_access import provision,PaperAccess
SECRET='JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP'
class Advance(BaseModel):
 model_config=ConfigDict(extra='forbid',strict=True)
 seconds:StrictInt=Field(ge=0,le=3600)
if __name__=='__main__':
 with TemporaryDirectory(prefix='tickframe-access-browser-') as directory:
  root=Path(directory);kernel=compile_kernel(root/'kernel');clock=[1800000000]
  files=provision(root/'private','fixture-operator','disposable-fixture-passphrase-123',otp_secret=SECRET)
  access=PaperAccess(files['database'],files['key_file'],'http://127.0.0.1:5196',clock=lambda:clock[0])
  app=create_paper_app(kernel,archive_path=root/'archive.sqlite3',workspace_path=root/'workspace.sqlite3',access=access)
  @app.post('/__test/clock')
  def fixture_clock(data:Advance):
   clock[0]+=data.seconds
   return {'code':pyotp.TOTP(SECRET).at(clock[0])}
  uvicorn.run(app,host='127.0.0.1',port=5196,log_level='warning')
