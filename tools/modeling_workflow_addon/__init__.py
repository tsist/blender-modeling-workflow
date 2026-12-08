"""External model workflow with a shared API core and explicit scene handoff."""
bl_info = {
    'name': '建模工作台', 'author': 'Blender AI', 'version': (1, 0, 0),
    'blender': (5, 3, 0), 'location': '3D 视口 > 侧栏 > M·建模',
    'description': '导入、比选与整理模型，并导出可交换资产',
    'category': 'Object',
}


def register():
    from . import ui
    ui.register()


def unregister():
    from . import ui
    ui.unregister()
