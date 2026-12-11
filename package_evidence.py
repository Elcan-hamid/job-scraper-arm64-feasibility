import argparse
import hashlib
import json
from pathlib import Path
import zipfile
import sys
# -I intentionally excludes cwd/PYTHONPATH; trust only this checked-out script directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from feasibility import verify_tree, ARM64, X64

cli=argparse.ArgumentParser()
cli.add_argument('--run',type=Path,required=True)
cli.add_argument('--architecture',choices=['arm64','x64'],required=True)
args=cli.parse_args()
bundle=args.run/'dist/NativeFeasibility'
files=sorted(p for p in bundle.rglob('*') if p.is_file())
count=verify_tree(bundle,ARM64 if args.architecture=='arm64' else X64)
archive=args.run/('native-feasibility-'+args.architecture+'.zip')
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
    for p in files:z.write(p,str(Path('NativeFeasibility')/p.relative_to(bundle)))
with archive.open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
result={'architecture':args.architecture,'native_binary_count':count,'installed_folder_bytes':sum(p.stat().st_size for p in files),'archive_bytes':archive.stat().st_size,'archive_sha256':sha,'source_runtime':json.loads((args.run/'source-runtime.json').read_text()),'frozen_runtime':json.loads((args.run/'frozen-runtime.json').read_text())}
(args.run/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result))
