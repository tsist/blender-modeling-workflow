"""Native exchange exporters, shared by the panel and its background process."""

import json
from pathlib import Path
import sys

import bpy


def export_exchange(path, file_format, collection, *, staged=False):
    selected = collection is None
    scope = {} if selected else {'collection': collection}
    if file_format == 'GLB':
        result = bpy.ops.export_scene.gltf(
            filepath=str(path), export_format='GLB', use_selection=selected, **scope,
        )
    else:
        # A staged file moves up one directory. Absolute image paths survive the move.
        paths = {'path_mode': 'ABSOLUTE'} if staged else {}
        if file_format == 'FBX':
            result = bpy.ops.export_scene.fbx(
                filepath=str(path), use_selection=selected, add_leaf_bones=False, **scope, **paths,
            )
        else:
            result = bpy.ops.wm.obj_export(
                filepath=str(path), export_selected_objects=selected, **scope, **paths,
            )
    if 'FINISHED' not in result or not path.is_file():
        raise ValueError('导出未生成文件')


def _run(request_path):
    request = json.loads(request_path.read_text(encoding='utf-8'))
    scene = bpy.data.scenes[request['scene']]
    view_layer = scene.view_layers[request['view_layer']]
    window = bpy.context.window
    window.scene = scene
    window.view_layer = view_layer
    collection = request['collection']
    if collection is None:
        names = set(request['selected'])
        for obj in view_layer.objects:
            obj.select_set(obj.name in names, view_layer=view_layer)
    (request_path.parent / 'status.json').write_text(
        json.dumps({'detail': '正在生成交换文件', 'progress': 0.35}, ensure_ascii=False), encoding='utf-8',
    )
    export_exchange(request_path.parent / request['filename'], request['format'], collection, staged=True)


if __name__ == '__main__':
    request_path = Path(sys.argv[sys.argv.index('--') + 1])
    result_path = request_path.parent / 'result.json'
    try:
        _run(request_path)
    except Exception as error:
        result_path.write_text(json.dumps({'ok': False, 'error': str(error)}), encoding='utf-8')
        raise
    result_path.write_text(json.dumps({'ok': True}), encoding='utf-8')
