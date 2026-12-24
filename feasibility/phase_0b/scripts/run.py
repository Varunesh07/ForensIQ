from base import *
import subprocess
for script in 'base eda experiment compare cases verify workflow test_phase finish'.split():
 subprocess.run([sys.executable,'-X','utf8',str(R/'scripts'/(script+'.py'))],check=True)

