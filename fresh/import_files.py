"""Index a user-selected folder of UTF-8 Markdown/text without copying its content."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
MAX_FILES = 2000
MAX_TEXT = 256 * 1024


def main() -> None:
    parser = argparse.ArgumentParser(description='Index your own .md and .txt files. Your source folder is never changed.')
    parser.add_argument('workspace',type=Path,help='Folder whose files you want to view locally')
    args = parser.parse_args()
    root = args.workspace.expanduser().resolve(strict=True)
    if not root.is_dir(): parser.error('Workspace must be a folder')
    files = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in {'.md','.txt'}: continue
        if any(c in path.relative_to(root).as_posix() for c in '<>"\'&\\\n\r\x00'): continue
        resolved = path.resolve(strict=True)
        if not resolved.is_relative_to(root) or path.stat().st_size > MAX_TEXT: continue
        try: path.read_text(encoding='utf-8')
        except (UnicodeDecodeError,OSError): continue
        files.append(path.relative_to(root).as_posix())
        if len(files) >= MAX_FILES: break
    areas = sorted({p.split('/')[0] if '/' in p else 'uncategorized' for p in files})
    nodes = [{'id':'root','label':'My workspace','kind':'root','layer':'core','area':None,'path':'','note':'Local file index','deg':0}]
    links = []
    for area in areas:
        aid = 'area:'+area
        nodes.append({'id':aid,'label':area.replace('-',' ').title(),'kind':'area','layer':'core','area':area,'path':'','note':'Local folder','deg':0})
        links.append({'s':'root','t':aid,'k':'area'})
    for rel in files:
        area = rel.split('/')[0] if '/' in rel else 'uncategorized'
        ident = 'file:'+rel
        nodes.append({'id':ident,'label':Path(rel).stem.replace('-',' ').replace('_',' ').title(),'kind':'note','layer':'memory','area':area,'path':rel,'note':'Local UTF-8 text. Open to read.','day':datetime.fromtimestamp((root/rel).stat().st_mtime,timezone.utc).date().isoformat(),'deg':0})
        links.append({'s':'area:'+area,'t':ident,'k':'file'})
    degree = {}
    for edge in links:
        degree[edge['s']] = degree.get(edge['s'],0)+1
        degree[edge['t']] = degree.get(edge['t'],0)+1
    for node in nodes: node['deg'] = degree.get(node['id'],0)
    now = datetime.now(timezone.utc).isoformat()
    brain = {'generated':now,'areas':areas,'nodes':nodes,'links':links,
             'counts':{kind:sum(n['kind']==kind for n in nodes) for kind in ['root','area','project','state','skill','memory','note','handoff','spec','plan','research','dash','script','vault','routine','hook','app','host','run']},
             'layers':{layer:sum(n['layer']==layer for n in nodes) for layer in ['core','memory','skills','routines','apps','runs']}}
    user = BASE/'data'/'user'
    if user.is_symlink() or (user.exists() and not user.resolve().is_relative_to(BASE.resolve())):
        parser.error('Refusing to write outside the extracted package')
    user.mkdir(parents=True,exist_ok=True)
    if any((user/name).is_symlink() for name in ['brain.json','source.json','config.json','panels.json']):
        parser.error('Refusing symlinked output files')
    (user/'brain.json').write_text(json.dumps(brain,indent=2)+'\n',encoding='utf-8')
    (user/'source.json').write_text(json.dumps({'root':str(root)},indent=2)+'\n',encoding='utf-8')
    sample = json.loads((BASE/'data'/'sample'/'config.json').read_text(encoding='utf-8'))
    sample['focus']['primary'] = 'My workspace'
    sample['focus']['summary'] = f'{len(files)} local text files across {len(areas)} folders.'
    sample['focus']['next'] = 'Search or click a file to open it.'
    sample['focus']['secondary'] = 'Explore the graph and open a local file.'
    sample['focus']['progress_label'] = 'Local index ready'
    sample['focus']['progress_detail'] = 'No automation is connected.'
    sample['focus']['views'] = f'{len(files)} indexed files'
    sample['focus']['completed'] = ['Local file index created']
    sample['gate_configured'] = False
    sample['focus'].update(waiting='No status source connected.', note='Import indexes files only. Add operational data separately.', duration='', start=now[:10], updated=now[:10], prep_heading='Workspace files', wait_heading='Status unavailable')
    if not (user/'config.json').exists(): (user/'config.json').write_text(json.dumps(sample,indent=2)+'\n',encoding='utf-8')
    panels = {'import_only':True,'rendered':now,'today':{'date':now[:10],'plan':[],'tracker':[]},'pulse':None,'actions':{'overdue':[],'due':[],'count_overdue':0,'count_due':0,'lanes':{}},
              'plans':{'from':now[:10],'to':now[:10],'days':[]},'mail':{'mail':'not connected','calendar':'not connected','scanned':'','status':'none'}}
    if not (user/'panels.json').exists(): (user/'panels.json').write_text(json.dumps(panels,indent=2)+'\n',encoding='utf-8')
    print(f'Indexed {len(files)} text files in {len(areas)} folders. No source files were changed.')
    print('Launch with: python3 server.py --user')

if __name__ == '__main__': main()
