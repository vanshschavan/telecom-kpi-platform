# run_dbt.py - loads .env, then runs dbt against the dbt_project folder
# Use:  python run_dbt.py run     or     python run_dbt.py test
import subprocess
import sys

from dotenv import load_dotenv

load_dotenv()
sys.exit(subprocess.call(
    ['dbt', *sys.argv[1:], '--project-dir', 'dbt_project', '--profiles-dir', 'dbt_project']))