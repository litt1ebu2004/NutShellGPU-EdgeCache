"""Replace only the paper's repository URL. No network operations."""
import argparse
from pathlib import Path
import re
ap=argparse.ArgumentParser()
ap.add_argument('repo',help='GitHub owner/repo or full HTTPS URL')
args=ap.parse_args()
repo=args.repo.strip().removeprefix('https://github.com/').rstrip('/').removesuffix('.git')
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+',repo) or repo.split('/')[1] in ('.','..'):
    ap.error('Expected a GitHub owner and repository, e.g. owner/project')
url='https://github.com/'+repo
p=Path(__file__).resolve().parents[1]/'paper/sigplan.tex'
s=p.read_text(encoding='utf8')
key=r'\newcommand{\CodeURL}{'
match=[line for line in s.splitlines() if line.startswith(key)]
if len(match)!=1:
    raise RuntimeError('Expected a single CodeURL definition')
p.write_text(s.replace(match[0],key+url+'}'),encoding='utf8')
print('Updated',p,'to',url)
print('Recompile the paper twice with pdfLaTeX.')

