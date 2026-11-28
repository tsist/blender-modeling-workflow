"""建模工作台、本地候选管理与交换文件操作。"""

import json
import math
from pathlib import Path
import tempfile

import bmesh
import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from mathutils import Euler

from . import core, exchange_jobs
from .exchange_export import export_exchange
from ._ui_kit import (
    IconPack,
    SidebarDock,
    apply_collection_theme,
    draw_brand_header,
    ensure_object_mode,
    get_theme,
    primary_button,
    progress_card,
    prop_column,
    section_panel,
    status_banner,
)

DOMAIN = 'modeling'
THEME = get_theme(DOMAIN)
_ICONS = IconPack(DOMAIN)
PROPERTY = 'modeling_workflow_ui_v1'
_DECIMATE = '建模 · 网格减面'


class MWCandidate(bpy.types.PropertyGroup):
    collection: PointerProperty(type=bpy.types.Collection)


class MWSettings(bpy.types.PropertyGroup):
    report_file: StringProperty(name='候选报告', subtype='FILE_PATH')
    reviewed_sha256: StringProperty(options={'HIDDEN'})
    summary: StringProperty(name='检查结果')
    last_message: StringProperty(name='最近操作')
    last_report: StringProperty(name='操作结果')
    last_report_kind: StringProperty(name='状态级别', default='INFO')
    source_file: StringProperty(name='模型文件', subtype='FILE_PATH')
    source_front: EnumProperty(
        name='源模型正面',
        items=[(axis, axis, '') for axis in ('-Y', '+Y', '+X', '-X')],
    )
    normalize_on_import: BoolProperty(name='导入时归正', default=True)
    ground: BoolProperty(name='落地归零', default=True)
    apply_scale: BoolProperty(name='应用缩放', default=True)
    candidates: CollectionProperty(type=MWCandidate)
    working_copies: CollectionProperty(type=MWCandidate, options={'HIDDEN'})
    candidate_index: IntProperty(name='当前候选', default=0, min=0)
    reference_front: StringProperty(name='正视图', subtype='FILE_PATH')
    reference_side: StringProperty(name='右视图', subtype='FILE_PATH')
    reference_top: StringProperty(name='顶视图', subtype='FILE_PATH')
    reference_dimensions: StringProperty(name='尺寸图', subtype='FILE_PATH')
    reference_size: FloatProperty(name='显示宽度', default=2.0, min=0.001, unit='LENGTH')
    reference_opacity: FloatProperty(name='图像不透明度', default=0.55, min=0.05, max=1.0, subtype='FACTOR')
    reference_stage: PointerProperty(type=bpy.types.Collection, options={'HIDDEN'})
    decimate_ratio: FloatProperty(name='保留面比例', default=0.5, min=0.01, max=1.0, subtype='FACTOR')
    export_file: StringProperty(name='输出路径', subtype='FILE_PATH')
    export_format: EnumProperty(
        name='交换格式', items=[(ext, ext, '') for ext in ('GLB', 'FBX', 'OBJ')],
    )
    export_scope: EnumProperty(
        name='导出范围',
        items=[
            ('SELECTED', '选中对象', '导出当前选中的对象'),
            ('CANDIDATE', '当前候选', '导出在比选列表中选中的整个候选集'),
        ],
    )


def settings(context):
    return getattr(context.scene, PROPERTY)


def _result(operator, state, message, kind='OK'):
    state.last_report = state.last_message = message
    state.last_report_kind = kind
    severity = {'OK': 'INFO', 'WARN': 'WARNING'}.get(kind, kind)
    operator.report({severity}, message)
    return {'CANCELLED'} if kind == 'ERROR' else {'FINISHED'}


def _input_file(raw, label):
    if not raw.strip():
        raise ValueError(f'请选择{label}')
    path = Path(bpy.path.abspath(raw)).resolve()
    if not path.is_file():
        raise ValueError(f'{label}不存在：{path.name}')
    return path


def _report_error(error):
    explanation = {
        'Candidate report exceeds 16 MiB': '候选报告大小超过 16 MiB',
        'Report changed since review; reload it before adoption': '候选报告已改动，请重新读取后再采用',
        'Not a Modeling Workflow candidate report': '所选文件不是建模工作台的候选报告',
        'Candidate requires successful independent reopen verification': '该候选缺少通过的独立重开检查',
        'Report candidate must be an absolute blend path': '报告需要包含有效的候选工程绝对路径',
        'Candidate changed since verification': '候选工程在核验后已经改动，请使用重新核验的候选',
        'Candidate scene is missing': '候选工程中找不到报告指定的场景',
        'Failed to append candidate scene': '无法追加候选场景',
    }
    reason = explanation.get(str(error))
    if reason:
        return reason
    if isinstance(error, (json.JSONDecodeError, KeyError)):
        return '候选报告内容不完整或格式有误'
    if isinstance(error, OSError):
        return f'无法读取候选文件：{error.filename or ""}'
    return str(error)


def _active_candidate(context):
    state = settings(context)
    if state.candidate_index < len(state.candidates):
        collection = state.candidates[state.candidate_index].collection
        if collection and context.scene.collection.children.get(collection.name) == collection:
            return collection
    return None


def _show_candidate(context, target=None):
    state = settings(context)
    for entries, hide_all in ((state.candidates, False), (state.working_copies, True)):
        for row in entries:
            collection = row.collection
            if collection is None:
                continue
            layer = context.view_layer.layer_collection.children.get(collection.name)
            if layer is not None:
                layer.hide_viewport = (target is not None or hide_all) and collection != target


def _select_candidate(context, collection):
    meshes = [obj for obj in collection.all_objects if obj.type == 'MESH' and obj.visible_get()]
    if not meshes:
        return
    for obj in context.selected_objects:
        obj.select_set(False)
    for obj in meshes:
        obj.select_set(True)
    context.view_layer.objects.active = meshes[0]


def _normalize(collection, state):
    objects = tuple(collection.all_objects)
    members = {collection, *collection.children_recursive}
    if any(set(obj.users_collection).difference(members) for obj in objects):
        raise ValueError('候选的部分对象已链接到其他集合，请先采用为独立副本')
    if any(not obj.is_editable or obj.type not in {'MESH', 'EMPTY'} or obj.animation_data or obj.constraints for obj in objects):
        raise ValueError('归正适用于没有动画或约束的静态网格，请保留已绑定模型的原始变换')
    if not any(obj.type == 'MESH' and len(obj.data.vertices) for obj in objects):
        raise ValueError('候选中没有可归正的网格')
    try:
        axes = ('-Y', '+X', '+Y', '-X')
        previous = collection.get('mw_gui_source_front', '-Y')
        delta = axes[(axes.index(state.source_front) - axes.index(previous)) % len(axes)]
        core.normalize_mesh_objects(objects, {
            'source_front': delta,
            'ground': state.ground,
            'apply_scale': state.apply_scale,
        })
    except ValueError as error:
        raise ValueError('无法归正：请检查网格是否有有效的包围盒和高度') from error
    collection['mw_gui_source_front'] = state.source_front


def _import_candidate(context, path, state):
    handlers = {
        '.glb': (bpy.ops.import_scene.gltf, {'import_pack_images': True, 'import_shading': 'NORMALS'}),
        '.fbx': (bpy.ops.import_scene.fbx, {'use_custom_normals': True}),
        '.obj': (bpy.ops.wm.obj_import, {}),
        '.usd': (bpy.ops.wm.usd_import, {'set_frame_range': False}),
        '.usda': (bpy.ops.wm.usd_import, {'set_frame_range': False}),
        '.usdc': (bpy.ops.wm.usd_import, {'set_frame_range': False}),
        '.usdz': (bpy.ops.wm.usd_import, {'set_frame_range': False}),
    }
    if path.suffix.lower() not in handlers:
        raise ValueError('请选择 GLB、FBX、OBJ 或 USD 模型')
    importer, arguments = handlers[path.suffix.lower()]
    destination = context.scene
    stage = bpy.data.scenes.new('建模导入暂存')
    collection = bpy.data.collections.new(path.stem)
    stage.collection.children.link(collection)
    original_objects = {obj.as_pointer() for obj in bpy.data.objects}
    original_collections = {col.as_pointer() for col in bpy.data.collections}
    warning = ''
    try:
        with context.temp_override(scene=stage, view_layer=stage.view_layers[0]):
            imported = importer(filepath=str(path), **arguments)
            if 'FINISHED' not in imported:
                raise ValueError('模型导入未完成')
            for obj in tuple(stage.collection.objects):
                collection.objects.link(obj)
                stage.collection.objects.unlink(obj)
            for child in tuple(stage.collection.children):
                if child != collection:
                    collection.children.link(child)
                    stage.collection.children.unlink(child)
            if not any(obj.type == 'MESH' and len(obj.data.vertices) for obj in collection.all_objects):
                raise ValueError('文件中没有可用的网格')
            if state.normalize_on_import:
                try:
                    _normalize(collection, state)
                except ValueError as error:
                    warning = str(error)
        destination.collection.children.link(collection)
        apply_collection_theme(collection, DOMAIN)
        return collection, warning
    except Exception:
        imported_objects = [obj for obj in stage.objects if obj.as_pointer() not in original_objects]
        imported_collections = [
            col for col in collection.children_recursive if col.as_pointer() not in original_collections
        ]
        bpy.data.batch_remove([*imported_objects, *imported_collections, collection])
        raise
    finally:
        bpy.data.scenes.remove(stage)


class MW_OT_import_model(bpy.types.Operator):
    bl_idname = 'modeling_workflow.import_model'
    bl_label = '导入模型到候选列表'
    bl_description = '将本地交换文件导入独立候选集合，保留当前场景的其他对象'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        state = settings(context)
        try:
            path = _input_file(state.source_file, '模型文件')
            switch_candidate = context.mode == 'OBJECT'
            with ensure_object_mode(context):
                collection, warning = _import_candidate(context, path, state)
                state.candidates.add().collection = collection
                state.candidate_index = len(state.candidates) - 1
                if switch_candidate:
                    _show_candidate(context, collection)
                    context.view_layer.update()
                    _select_candidate(context, collection)
            message = f'已导入候选「{collection.name}」'
            return _result(self, state, f'{message}。{warning}' if warning else message, 'WARN' if warning else 'OK')
        except (OSError, RuntimeError, ValueError) as error:
            return _result(self, state, f'导入失败。{error}', 'ERROR')


class MW_OT_normalize_candidate(bpy.types.Operator):
    bl_idname = 'modeling_workflow.normalize_candidate'
    bl_label = '归正到 −Y'
    bl_description = '按源模型正面归正当前候选，并应用勾选的落地和缩放选项'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        state = settings(context)
        collection = _active_candidate(context)
        if collection is None:
            return _result(self, state, '请在候选列表选择一个模型', 'ERROR')
        try:
            with ensure_object_mode(context):
                _normalize(collection, state)
            return _result(self, state, f'已归正「{collection.name}」')
        except ValueError as error:
            return _result(self, state, str(error), 'ERROR')


class MW_OT_compare_candidate(bpy.types.Operator):
    bl_idname = 'modeling_workflow.compare_candidate'
    bl_label = '比选候选'
    bl_description = '切换候选可见性，沿用当前相机、视角和灯光'
    bl_options = {'REGISTER', 'UNDO'}
    show_all: BoolProperty(default=False)

    def execute(self, context):
        state = settings(context)
        collection = _active_candidate(context)
        if not self.show_all and collection is None:
            return _result(self, state, '请在候选列表选择一个模型', 'ERROR')
        _show_candidate(context, None if self.show_all else collection)
        context.view_layer.update()
        if not self.show_all and context.mode == 'OBJECT':
            _select_candidate(context, collection)
        return _result(self, state, '已显示全部候选' if self.show_all else f'正在比选「{collection.name}」')


class MW_OT_copy_candidate(bpy.types.Operator):
    bl_idname = 'modeling_workflow.copy_candidate'
    bl_label = '采用为工作副本'
    bl_description = '追加候选的独立副本，保留原候选及其材质、网格和层级'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        state = settings(context)
        collection = _active_candidate(context)
        if collection is None:
            return _result(self, state, '请在候选列表选择要采用的模型', 'ERROR')
        switch_candidate = context.mode == 'OBJECT'
        try:
            with ensure_object_mode(context), tempfile.TemporaryDirectory(prefix='mw_adoption_') as directory:
                snapshot = str(Path(directory) / 'candidate.blend')
                bpy.data.libraries.write(snapshot, {collection}, path_remap='ABSOLUTE')
                with bpy.data.libraries.load(snapshot, link=False) as (_, destination):
                    destination.collections = [collection.name]
                working = destination.collections[0]
                if working is None:
                    raise RuntimeError('无法载入候选副本')
                working.name = f'{collection.name} · 工作副本'
                context.scene.collection.children.link(working)
                state.working_copies.add().collection = working
                apply_collection_theme(working, DOMAIN)
                if switch_candidate:
                    _show_candidate(context, working)
                    context.view_layer.update()
                    _select_candidate(context, working)
            return _result(self, state, f'已采用「{working.name}」，原候选仍在列表中')
        except (OSError, RuntimeError, ValueError) as error:
            return _result(self, state, f'采用失败。{error}', 'ERROR')


class MW_OT_read_report(bpy.types.Operator):
    bl_idname = 'modeling_workflow.read_report'
    bl_label = '读取并核对候选'
    bl_description = '核对候选校验值及独立重开结果'

    def execute(self, context):
        state = settings(context)
        try:
            path = _input_file(state.report_file, '候选报告')
            report, sha = core.load_report(path)
            content = report['content']
            state.reviewed_sha256 = sha
            state.summary = json.dumps({
                'meshes': len(content['meshes']),
                'triangles': sum(mesh['triangles'] for mesh in content['meshes']),
                'images': len(content['images']),
                'visual_review': report.get('visual_review', 'pending'),
                'task_id': report.get('provenance', {}).get('task_id', ''),
            })
            return _result(self, state, '候选技术检查通过，可采用至新场景')
        except Exception as error:
            state.reviewed_sha256, state.summary = '', ''
            return _result(self, state, _report_error(error), 'ERROR')


class MW_OT_adopt(bpy.types.Operator):
    bl_idname = 'modeling_workflow.adopt_candidate'
    bl_label = '采用到新场景'
    bl_description = '复制已核对的候选到新场景，原场景继续保留'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(context.scene and settings(context).reviewed_sha256)

    def execute(self, context):
        state = settings(context)
        try:
            path, sha = bpy.path.abspath(state.report_file), state.reviewed_sha256
            summary = state.summary
            with ensure_object_mode(context):
                result = core.adopt_candidate(path, sha)
            new_state = settings(context)
            new_state.report_file, new_state.reviewed_sha256 = path, sha
            new_state.summary = summary
            return _result(self, new_state, f"已追加「{result['scene']}」，原场景「{result['previous_scene']}」已保留")
        except Exception as error:
            return _result(self, state, _report_error(error), 'ERROR')


class MW_OT_reference_stage(bpy.types.Operator):
    bl_idname = 'modeling_workflow.reference_stage'
    bl_label = '搭建参考图舞台'
    bl_description = '为指定视角加载图像参考，尺寸图可在视口切换查看'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        state = settings(context)
        quarter_turn = math.pi / 2
        slots = (
            ('正视图', state.reference_front, (quarter_turn, 0, 0)),
            ('右视图', state.reference_side, (quarter_turn, 0, quarter_turn)),
            ('顶视图', state.reference_top, (0, 0, 0)),
            ('尺寸图', state.reference_dimensions, (quarter_turn, 0, 0)),
        )
        try:
            paths = [(name, _input_file(raw, name), rotation) for name, raw, rotation in slots if raw.strip()]
            if not paths:
                raise ValueError('请选择至少一张参考图')
            images = [(name, bpy.data.images.load(str(path), check_existing=True), rotation) for name, path, rotation in paths]
            with ensure_object_mode(context):
                collection = bpy.data.collections.new('建模 · 参考舞台')
                context.scene.collection.children.link(collection)
                state.reference_stage = collection
                apply_collection_theme(collection, DOMAIN)
                for name, image, rotation in images:
                    obj = bpy.data.objects.new(name, None)
                    obj.empty_display_type = 'IMAGE'
                    obj.data = image
                    obj.rotation_euler = Euler(rotation)
                    obj.empty_display_size = state.reference_size
                    obj.use_empty_image_alpha = True
                    obj.color[3] = state.reference_opacity
                    obj.empty_image_depth = 'BACK'
                    obj.show_empty_image_perspective = False
                    obj.show_empty_image_only_axis_aligned = True
                    obj.hide_render = True
                    obj.hide_select = True
                    obj['mw_reference_role'] = name
                    collection.objects.link(obj)
                    if name == '尺寸图' and state.reference_front:
                        context.view_layer.update()
                        obj.hide_set(True)
            return _result(self, state, f'参考舞台已加载 {len(images)} 张图')
        except (OSError, RuntimeError, ValueError) as error:
            return _result(self, state, f'参考图加载失败。{error}', 'ERROR')


class MW_OT_reference_view(bpy.types.Operator):
    bl_idname = 'modeling_workflow.reference_view'
    bl_label = '切换正视参考图'
    bl_options = {'REGISTER', 'UNDO'}
    dimensions: BoolProperty(default=False)

    def execute(self, context):
        state = settings(context)
        collection = state.reference_stage
        if not collection or context.scene.collection.children.get(collection.name) != collection:
            return _result(self, state, '请先搭建参考图舞台', 'ERROR')
        views = {obj.get('mw_reference_role'): obj for obj in collection.objects}
        first, second = views.get('正视图'), views.get('尺寸图')
        if not (first and second):
            return _result(self, state, '参考舞台需要同时包含正视图和尺寸图', 'ERROR')
        first.hide_set(self.dimensions)
        second.hide_set(not self.dimensions)
        return _result(self, state, '已切换到尺寸图' if self.dimensions else '已切换到正视图')


class MW_OT_mesh_cleanup(bpy.types.Operator):
    bl_idname = 'modeling_workflow.mesh_cleanup'
    bl_label = '处理选中网格'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(
        items=[
            ('DECIMATE', '添加减面修改器', ''),
            ('QUADS', '三角面转四边面', ''),
            ('NORMALS', '重算法线', ''),
            ('CHECK', '检查非流形边', ''),
        ],
    )

    def execute(self, context):
        state = settings(context)
        objects = [obj for obj in context.selected_objects if obj.type == 'MESH']
        if not objects:
            return _result(self, state, '请先选中要处理的网格', 'ERROR')
        changed = 0
        non_manifold = 0
        try:
            with ensure_object_mode(context):
                if self.action != 'CHECK' and any(not obj.is_editable for obj in objects):
                    raise ValueError('选中对象包含只读链接网格，请先采用为独立副本')
                if self.action == 'QUADS' and any(obj.data.shape_keys or obj.data.has_custom_normals for obj in objects):
                    raise ValueError('四边化会改变网格拓扑，请先复制含形态键或自定义法线的模型')
                for obj in objects:
                    if self.action == 'DECIMATE':
                        modifier = obj.modifiers.get(_DECIMATE)
                        if modifier is None or modifier.type != 'DECIMATE':
                            modifier = obj.modifiers.new(_DECIMATE, 'DECIMATE')
                        modifier.ratio = state.decimate_ratio
                        continue
                    mesh = obj.data
                    bm = bmesh.new()
                    try:
                        bm.from_mesh(mesh)
                        if self.action == 'CHECK':
                            non_manifold += sum(not edge.is_manifold for edge in bm.edges)
                            continue
                        if self.action == 'QUADS':
                            triangles = [face for face in bm.faces if len(face.verts) == 3]
                            bmesh.ops.join_triangles(
                                bm, faces=triangles, cmp_uvs=True, cmp_seam=True,
                                cmp_sharp=True, cmp_materials=True, cmp_vcols=True,
                                angle_face_threshold=math.radians(40), angle_shape_threshold=math.radians(40),
                            )
                            changed += len(triangles) - sum(len(face.verts) == 3 for face in bm.faces)
                        elif self.action == 'NORMALS':
                            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                        if mesh.users > 1 or not mesh.is_editable:
                            mesh = obj.data = mesh.copy()
                        bm.to_mesh(mesh)
                        mesh.update()
                    finally:
                        bm.free()
        except (RuntimeError, ValueError) as error:
            return _result(self, state, str(error), 'ERROR')
        if self.action == 'CHECK':
            return _result(self, state, f'{len(objects)} 个网格共有 {non_manifold} 条非流形边', 'WARN' if non_manifold else 'OK')
        if self.action == 'QUADS':
            return _result(self, state, f'已合并 {changed} 个三角面，保留材质、UV 和接缝边界')
        if self.action == 'DECIMATE':
            return _result(self, state, f'已为 {len(objects)} 个网格设置减面修改器')
        return _result(self, state, f'已重算 {len(objects)} 个网格的面朝向')


def _finish_background_export(scene, path, error):
    state = getattr(scene, PROPERTY)
    state.last_report = state.last_message = f'导出失败。{error}' if error else f'已导出 {path.name}'
    state.last_report_kind = 'ERROR' if error else 'OK'


class MW_OT_export_model(bpy.types.Operator):
    bl_idname = 'modeling_workflow.export_model'
    bl_label = '导出交换文件'
    bl_description = '按所选格式导出网格、材质与相应属性'

    def execute(self, context):
        state = settings(context)
        try:
            if exchange_jobs.RUNNER.running:
                raise ValueError('请等待当前导出完成或先取消')
            if not state.export_file.strip():
                raise ValueError('请选择输出路径')
            path = Path(bpy.path.abspath(state.export_file)).with_suffix('.' + state.export_format.lower())
            path = path.parent.resolve() / path.name
            if not path.parent.is_dir():
                raise ValueError('输出目录不存在')
            exchange_jobs.check_destination(path)
            selected = state.export_scope == 'SELECTED'
            candidate = _active_candidate(context)
            if selected and not any(obj.type == 'MESH' for obj in context.selected_objects):
                raise ValueError('请先选中要导出的网格')
            if not selected and candidate is None:
                raise ValueError('请先选择待导出的候选')
            collection = None if selected else candidate.name
            objects = context.selected_objects if selected else candidate.all_objects
            if exchange_jobs.needs_worker(objects):
                exchange_jobs.start(context, path, state.export_format, collection, _finish_background_export)
                return _result(self, state, f'正在后台导出 {path.name}', 'INFO')
            with ensure_object_mode(context):
                export_exchange(path, state.export_format, collection)
            return _result(self, state, f'已导出 {path.name}')
        except (OSError, RuntimeError, ValueError) as error:
            return _result(self, state, f'导出失败。{error}', 'ERROR')


class MW_OT_cancel_export(bpy.types.Operator):
    bl_idname = 'modeling_workflow.cancel_export'
    bl_label = '取消后台导出'

    @classmethod
    def poll(cls, _context):
        return exchange_jobs.RUNNER.running

    def execute(self, context):
        exchange_jobs.reset(None)
        return _result(self, settings(context), '已取消后台导出', 'WARN')


class MW_UL_candidates(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index=0):
        collection = item.collection
        if collection:
            layout.label(text=collection.name, icon='OUTLINER_COLLECTION')
        else:
            layout.label(text='原候选集合已移除', icon='ERROR')


class MW_PT_panel(bpy.types.Panel):
    bl_label = ''
    bl_idname = 'MW_PT_modeling_workflow'
    bl_space_type = THEME.editor_space
    bl_region_type = 'UI'
    bl_category = THEME.tab_label
    bl_options = {'HEADER_LAYOUT_EXPAND'}

    def draw_header(self, context):
        draw_brand_header(self.layout, DOMAIN, _ICONS, fallback_icon='MESH_DATA')

    def draw(self, context):
        layout, state = self.layout, settings(context)
        layout.prop(state, 'source_file')
        form = prop_column(layout, align=True)
        form.prop(state, 'source_front')
        row = layout.row(align=True)
        row.prop(state, 'normalize_on_import', toggle=True)
        row.prop(state, 'ground', toggle=True)
        row.prop(state, 'apply_scale', toggle=True)
        primary_button(
            layout, 'modeling_workflow.import_model', '导入模型到候选列表',
            icon_value=_ICONS.action_id('import_mesh'), icon='IMPORT',
            enabled=bool(state.source_file),
        )
        if state.candidates:
            layout.template_list('MW_UL_candidates', '', state, 'candidates', state, 'candidate_index', rows=3)
            row = layout.row(align=True)
            row.operator('modeling_workflow.compare_candidate', text='独显比选', icon='HIDE_OFF')
            row.operator('modeling_workflow.compare_candidate', text='显示全部').show_all = True
            row = layout.row(align=True)
            row.operator('modeling_workflow.normalize_candidate', icon='ORIENTATION_GLOBAL')
            row.operator('modeling_workflow.copy_candidate', icon='DUPLICATE')

        _, body = section_panel(
            layout, 'MW_SEC_reference', '参考图舞台',
            icon_value=_ICONS.action_id('ref_stage'), icon='IMAGE_DATA', default_closed=True,
        )
        if body is not None:
            col = prop_column(body, align=True)
            for field in ('reference_front', 'reference_side', 'reference_top', 'reference_dimensions',
                          'reference_size', 'reference_opacity'):
                col.prop(state, field)
            primary_button(body, 'modeling_workflow.reference_stage', '搭建参考图舞台',
                           icon_value=_ICONS.action_id('ref_stage'), icon='IMAGE_DATA')
            if state.reference_stage and {'正视图', '尺寸图'}.issubset(
                obj.get('mw_reference_role') for obj in state.reference_stage.objects
            ):
                row = body.row(align=True)
                row.operator('modeling_workflow.reference_view', text='查看正视图')
                row.operator('modeling_workflow.reference_view', text='查看尺寸图').dimensions = True

        _, body = section_panel(
            layout, 'MW_SEC_mesh', '重拓扑与网格清理',
            icon_value=_ICONS.action_id('retopo'), icon='MOD_DECIM', default_closed=True,
        )
        if body is not None:
            body.prop(state, 'decimate_ratio', slider=True)
            row = body.row(align=True)
            row.operator('modeling_workflow.mesh_cleanup', text='添加减面').action = 'DECIMATE'
            row.operator('modeling_workflow.mesh_cleanup', text='三角转四边').action = 'QUADS'
            row = body.row(align=True)
            row.operator('modeling_workflow.mesh_cleanup', text='重算法线').action = 'NORMALS'
            row.operator('modeling_workflow.mesh_cleanup', text='检查非流形边').action = 'CHECK'

        _, body = section_panel(
            layout, 'MW_SEC_export', '资产交换导出',
            icon_value=_ICONS.action_id('export_exchange'), icon='EXPORT', default_closed=True,
        )
        if body is not None:
            body.row(align=True).prop(state, 'export_format', expand=True)
            col = prop_column(body, align=True)
            col.prop(state, 'export_scope')
            col.prop(state, 'export_file')
            if not exchange_jobs.RUNNER.running:
                primary_button(body, 'modeling_workflow.export_model', '导出交换文件',
                               icon_value=_ICONS.action_id('export_exchange'), icon='EXPORT')

        _, body = section_panel(layout, 'MW_SEC_verified', '核验报告与场景采用', icon='FILE_TICK', default_closed=True)
        if body is not None:
            body.prop(state, 'report_file')
            body.operator('modeling_workflow.read_report')
            if state.summary:
                try:
                    summary = json.loads(state.summary)
                    body.label(text=f"网格 {summary['meshes']} · 三角面 {summary['triangles']:,}")
                    review = {'pending': '待审看', 'pass': '已通过', 'fail': '待调整'}
                    label = review.get(summary['visual_review'], '待确认')
                    body.label(text=f"贴图 {summary['images']} · 画面{label}")
                except (TypeError, ValueError, KeyError):
                    body.label(text='请重新读取候选报告', icon='INFO')
            body.operator('modeling_workflow.adopt_candidate')

        if exchange_jobs.RUNNER.running:
            progress_card(layout, DOMAIN, _ICONS, text=exchange_jobs.RUNNER.label,
                          factor=exchange_jobs.RUNNER.progress, cancel_operator='modeling_workflow.cancel_export')
        else:
            status_banner(layout, context, state.last_report or state.last_message,
                          kind=state.last_report_kind, icon_pack=_ICONS)


CLASSES = (
    MWCandidate,
    MWSettings,
    MW_OT_import_model,
    MW_OT_normalize_candidate,
    MW_OT_compare_candidate,
    MW_OT_copy_candidate,
    MW_OT_read_report,
    MW_OT_adopt,
    MW_OT_reference_stage,
    MW_OT_reference_view,
    MW_OT_mesh_cleanup,
    MW_OT_export_model,
    MW_OT_cancel_export,
    MW_UL_candidates,
    MW_PT_panel,
)


def register():
    if MWSettings.is_registered:
        unregister()
    registered = []
    try:
        _ICONS.register()
        for cls in CLASSES:
            bpy.utils.register_class(cls)
            registered.append(cls)
        setattr(bpy.types.Scene, PROPERTY, PointerProperty(type=MWSettings))
        SidebarDock.register_plugin(DOMAIN, _ICONS.icons_dir)
        bpy.app.handlers.load_pre.append(exchange_jobs.reset)
    except Exception:
        SidebarDock.unregister_plugin(DOMAIN)
        if hasattr(bpy.types.Scene, PROPERTY):
            delattr(bpy.types.Scene, PROPERTY)
        for cls in reversed(registered):
            bpy.utils.unregister_class(cls)
        _ICONS.unregister()
        raise


def unregister():
    exchange_jobs.reset(None)
    if exchange_jobs.reset in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(exchange_jobs.reset)
    SidebarDock.unregister_plugin(DOMAIN)
    if hasattr(bpy.types.Scene, PROPERTY):
        delattr(bpy.types.Scene, PROPERTY)
    for cls in reversed(CLASSES):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
    _ICONS.unregister()
