"""Build deterministic plugin, single-skill and standalone source archives."""
import argparse
import hashlib
import json
from pathlib import Path
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ADDON = (
    'LICENSE',
    'README.md',
    '__init__.py',
    '_ui_kit/__init__.py',
    '_ui_kit/hud_overlay.py',
    '_ui_kit/icons.py',
    '_ui_kit/icons/brand_modeling_32.png',
    '_ui_kit/icons/brand_modeling_64.png',
    '_ui_kit/icons/modeling_export_exchange_32.png',
    '_ui_kit/icons/modeling_import_mesh_32.png',
    '_ui_kit/icons/modeling_ref_stage_32.png',
    '_ui_kit/icons/modeling_retopo_32.png',
    '_ui_kit/icons/status_error_32.png',
    '_ui_kit/icons/status_info_32.png',
    '_ui_kit/icons/status_ok_32.png',
    '_ui_kit/icons/status_running_32.png',
    '_ui_kit/icons/status_safe_32.png',
    '_ui_kit/icons/status_warn_32.png',
    '_ui_kit/job_runner.py',
    '_ui_kit/layout_kit.py',
    '_ui_kit/sidebar_dock.py',
    '_ui_kit/theme_tokens.py',
    'blender_manifest.toml',
    'contract.py',
    'core.py',
    'exchange_export.py',
    'exchange_jobs.py',
    'providers/__init__.py',
    'providers/approval_append.py',
    'providers/authorization_extension.py',
    'providers/batch.py',
    'providers/budget.py',
    'providers/common.py',
    'providers/documented.py',
    'providers/download.py',
    'providers/image_upload.py',
    'providers/legacy_trial.py',
    'providers/meshy.py',
    'providers/outstanding_increment.py',
    'providers/overseas_budget.py',
    'providers/overseas_contract.py',
    'providers/pre_submit_recovery.py',
    'providers/query_batch.py',
    'providers/registry.py',
    'providers/transport_diagnostics.py',
    'providers/tripo_cn.py',
    'providers/tripo_overseas.py',
    'ui.py',
)
SKILL = ('LICENSE', 'SKILL.md', 'agents/openai.yaml', 'references/api-generation.md', 'references/blender-handoff.md', 'references/parts-and-handoff.md', 'references/recovery.md', 'references/sources.md')
CLI = ('cli.py','linux_local.py','protocol.py','runner.py','worker.py','modeling_identity.py','filesystem.py','processes.py',
       'bootstrap.py','timing.py','modeling_interface.py','modeling_workflow_contract.py',
       'modeling_host.py','modeling_workflow.py','modeling_verifier.py')
SUPPORT = ('.gitattributes','.gitignore','.github/workflows/basic.yml','LICENSE','README.md','CHANGELOG.md',
           'THIRD_PARTY_NOTICES.md','blenderctl.ps1','docs/CAPABILITIES.md','docs/SECURITY.md',
           'docs/INSTALL.md','docs/VERIFICATION.md','scripts/modeling_workflow.py',
           'scripts/install_skill.py','scripts/build_release.py','tests/provider_smoke.py',
           'tests/repository_smoke.py','tests/linux_local_smoke.py','docs/LINUX.md')

def sha(data):return hashlib.sha256(data).hexdigest()

def product_files(folder, names):
    found={p.relative_to(folder).as_posix() for p in folder.rglob('*')
           if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.pyo')}
    if found != set(names):raise ValueError('Product whitelist mismatch: '+str(folder.relative_to(ROOT)))
    return [folder/name for name in names]

def read_sources(paths):
    result={}
    for path in paths:
        if not path.resolve().is_relative_to(ROOT):raise ValueError('Source leaves repository')
        for ancestor in (path,*path.parents):
            if ancestor.is_symlink() or getattr(ancestor,'is_junction',lambda:False)():
                raise ValueError('Source may not traverse a link')
            if ancestor==ROOT:break
        result[path]=path.read_bytes()
    return result

def archive(path, sources, folder, prefix=''):
    rows=[]
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_STORED) as output:
        for source in sorted(sources):
            name=prefix+source.relative_to(folder).as_posix();raw=sources[source]
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
            info.external_attr=0o100644 << 16;info.compress_type=zipfile.ZIP_STORED
            output.writestr(info,raw)
            rows.append({'file':name,'bytes':len(raw),'sha256':sha(raw)})
    return {'file':path.name,'bytes':path.stat().st_size,'sha256':sha(path.read_bytes()),'members':rows}

def build(destination):
    destination=Path(destination).resolve()
    destination.mkdir(parents=True,exist_ok=True)
    addon=ROOT/'tools/modeling_workflow_addon';skill=ROOT/'skills/blender-modeling-workflow'
    addon_paths=product_files(addon,ADDON);skill_paths=product_files(skill,SKILL)
    cli_paths=product_files(ROOT/'tools/blenderctl',CLI)
    paths=addon_paths+skill_paths+cli_paths+[ROOT/name for name in SUPPORT]
    sources=read_sources(paths)
    version=tomllib.loads(sources[addon/'blender_manifest.toml'].decode('utf8'))['version']
    names=[f'modeling-workflow-addon-{version}.zip',f'blender-modeling-workflow-skill-{version}.zip',
           f'blender-modeling-workflow-{version}-source.zip']
    if any((destination/name).exists() for name in [*names,'release-manifest.json','SHA256SUMS.txt']):
        raise ValueError('Destination already contains a release; choose a fresh directory')
    packages=[archive(destination/names[0],{p:sources[p] for p in addon_paths},addon),
              archive(destination/names[1],{p:sources[p] for p in skill_paths},skill,'blender-modeling-workflow/'),
              archive(destination/names[2],sources,ROOT,'blender-modeling-workflow/')]
    if any(path.read_bytes()!=raw for path,raw in sources.items()):
        raise ValueError('Source changed during packaging; do not publish these artifacts')
    result={'version':version,'license':'GPL-3.0-or-later','packages':packages,
            'scope':'Windows modeling CLI / synchronous Linux local import, Blender add-on and one companion skill; no credentials, jobs, models or runtime binaries'}
    manifest=destination/'release-manifest.json';manifest.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    sums=[(p['file'],p['sha256']) for p in packages]+[(manifest.name,sha(manifest.read_bytes()))]
    (destination/'SHA256SUMS.txt').write_text(''.join(f'{checksum}  {name}\n' for name,checksum in sorted(sums)),encoding='utf8')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination',type=Path,required=True)
    options=parser.parse_args();result=build(options.destination)
    print(json.dumps({'version':result['version'],'packages':[{'file':p['file'],'sha256':p['sha256']} for p in result['packages']]}))
