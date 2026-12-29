"""Shared paths and loading for the IPN Connect build steps. Paths are relative to the repo, so the
pipeline runs the same on any machine: library/kb is the knowledge base, explorer/ the page."""
import glob, json, os

KB = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
REPO = os.path.abspath(os.path.join(KB, '..', '..'))
EXPLORER = os.path.join(REPO, 'explorer')
TOOLS = os.path.join(KB, 'tools')


def records():
    """Every record by id, read fresh from disk."""
    R = {}
    for f in sorted(glob.glob(os.path.join(KB, 'records', '**', '*.json'), recursive=True)):
        for r in json.load(open(f)):
            R[r['id']] = r
    return R


def dump(data, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
