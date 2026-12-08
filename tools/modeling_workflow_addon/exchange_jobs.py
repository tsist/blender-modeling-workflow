"""Snapshots, progress and publication for long exchange exports."""

import json
import os
from pathlib import Path
import tempfile

import bpy
from bpy.app.handlers import persistent

from ._ui_kit import BackgroundJobRunner, ensure_object_mode


RUNNER = BackgroundJobRunner('modeling')
_STAGING = None
_DENSE_MESH_SIZE = 1_000_000
_EXPANDING_MODIFIERS = {'ARRAY', 'MULTIRES', 'NODES', 'SCREW', 'SKIN', 'SUBSURF'}


def needs_worker(objects):
    size = 0
    for obj in objects:
        if obj.type != 'MESH':
            continue
        size += max(len(obj.data.polygons), len(obj.data.vertices))
        if size >= _DENSE_MESH_SIZE or any(
            mod.show_viewport and mod.type in _EXPANDING_MODIFIERS for mod in obj.modifiers
        ):
            return True
    return False


def check_destination(path):
    if path.exists() or path.is_symlink() or (
        path.suffix == '.obj' and (path.with_suffix('.mtl').exists() or path.with_suffix('.mtl').is_symlink())
    ):
        raise ValueError('目标文件或材质副文件已存在，请改用新文件名')


def _publish(staged_file, destination):
    if not staged_file.is_file():
        raise ValueError('后台导出未生成文件')
    check_destination(destination)
    material = staged_file.with_suffix('.mtl')
    pairs = []
    if staged_file.suffix == '.obj' and material.is_file():
        pairs.append((material, destination.with_suffix('.mtl')))
    pairs.append((staged_file, destination))
    published = []
    try:
        for source, target in pairs:
            identity = source.stat()
            if os.name == 'nt':
                # Same-volume rename rejects an existing destination on Windows.
                source.rename(target)
            else:
                os.link(source, target)
            published.append((target, identity))
    except OSError:
        for target, identity in published:
            if target.exists() and os.path.samestat(target.stat(), identity):
                target.unlink()
        raise


def _discard(staging):
    attempts = 0

    def retry_cleanup():
        nonlocal attempts
        try:
            staging.cleanup()
        except OSError as error:
            # Windows can retain a file handle briefly after worker termination.
            attempts += 1
            if attempts < 20:
                return 0.25
            print(f'[M·建模] 临时导出目录清理失败：{error}')
        return None

    if retry_cleanup() is not None:
        bpy.app.timers.register(retry_cleanup, first_interval=0.25, persistent=True)


@persistent
def reset(_):
    global _STAGING
    RUNNER.cleanup()
    staging, _STAGING = _STAGING, None
    if staging is not None:
        _discard(staging)


def start(context, destination, file_format, collection, finish):
    global _STAGING
    if RUNNER.running:
        raise ValueError('请等待当前导出完成或先取消')
    scene_pointer = context.scene.as_pointer()
    staging = tempfile.TemporaryDirectory(prefix='.blender-ai-modeling-', dir=destination.parent)
    folder = Path(staging.name)
    snapshot = folder / 'snapshot.blend'
    request = folder / 'request.json'
    try:
        with ensure_object_mode(context):
            data = {
                'scene': context.scene.name,
                'view_layer': context.view_layer.name,
                'collection': collection,
                'selected': [obj.name for obj in context.selected_objects] if collection is None else [],
                'filename': destination.name,
                'format': file_format,
            }
            result = bpy.ops.wm.save_as_mainfile(filepath=str(snapshot), copy=True, compress=False)
            if result != {'FINISHED'}:
                raise ValueError('无法保存当前场景的临时副本')
        request.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')

        def complete(ok, payload):
            global _STAGING
            _STAGING = None
            error = None
            try:
                if ok and payload.get('ok') is True:
                    _publish(folder / destination.name, destination)
                else:
                    error = '后台导出未完成，详情见系统控制台'
                    detail = payload.get('error') or payload.get('stderr_tail')
                    if detail:
                        print(f'[M·建模] {detail}')
            except (OSError, ValueError) as exc:
                error = str(exc)
            finally:
                _discard(staging)
            scene = next((item for item in bpy.data.scenes if item.as_pointer() == scene_pointer), None)
            if scene is not None:
                finish(scene, destination, error)

        RUNNER.start(
            [bpy.app.binary_path, '--background', '--quiet', '--factory-startup', '--offline-mode',
             str(snapshot), '--python-exit-code', '1', '--python',
             str(Path(__file__).with_name('exchange_export.py')), '--', str(request)],
            label=f'导出 {file_format}', status_file=folder / 'status.json',
            result_file=folder / 'result.json', on_complete=complete,
        )
    except Exception:
        RUNNER.cleanup()
        _discard(staging)
        raise
    _STAGING = staging
