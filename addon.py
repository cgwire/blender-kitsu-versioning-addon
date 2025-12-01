bl_info = {
    "name": "Model Versioning",
    "author": "cgwire",
    "version": (1, 0, 0),
    "blender": (2, 80, 0),
    "location": "View3D > Sidebar > ModelVersioning",
    "description": "Browse productions, tasks, assets and manage revisions (list/create/load)",
    "category": "3D View",
}

import sys

sys.path.append("/home/bazamel/.local/lib/python3.11/site-packages")

import os
import tempfile

import bpy
import gazu
from bpy.props import EnumProperty, PointerProperty
from bpy.types import Operator, Panel, PropertyGroup

gazu.set_host("http://localhost/api")

user = gazu.log_in("admin@example.com", "mysecretpassword")

temp_dir_path = tempfile.gettempdir()


def find_project(name):
    return gazu.project.get_project_by_name(name)


def find_asset(project, name):
    return gazu.asset.get_asset_by_name(project, name)


def find_task(asset, type_id):
    return gazu.task.get_task_by_name(asset, type_id, "main")


def enum_projects(self, context):
    items = []
    projects = gazu.project.all_projects()
    for p in projects:
        items.append((p["name"], p["name"], ""))
    if not items:
        items.append(("NONE", "--- no productions ---", ""))
    return items


def enum_assets(self, context):
    project = find_project(context.scene.mv_state.project)
    items = []
    if project:
        assets = gazu.asset.all_assets_for_project(project)
        for t in assets:
            items.append((t["name"], t["name"], ""))
    if not items:
        items.append(("NONE", "--- no tasks ---", ""))
    return items


def enum_tasks(self, context):
    project = find_project(context.scene.mv_state.project)
    asset = find_asset(project, context.scene.mv_state.asset)
    items = []
    if asset:
        tasks = gazu.task.all_tasks_for_asset(asset)
        for t in tasks:
            items.append((t["task_type_id"], t["task_type_name"], ""))
    if not items:
        items.append(("NONE", "--- no tasks ---", ""))
    return items


def enum_revisions(self, context):
    project = find_project(context.scene.mv_state.project)
    asset = find_asset(project, context.scene.mv_state.asset)
    task = find_task(asset, context.scene.mv_state.task)
    items = []
    if task:
        revisions = gazu.files.get_all_preview_files_for_task(task)
        for r in revisions:
            items.append((str(r["revision"]), str(r["revision"]), ""))
    if not items:
        items.append(("NONE", "--- no revisions ---", ""))
    return items


class MV_State(PropertyGroup):
    project: EnumProperty(
        name="Project", description="Select project", items=enum_projects
    )
    asset: EnumProperty(name="Asset", description="Select asset", items=enum_assets)
    task: EnumProperty(name="Task", description="Select task", items=enum_tasks)
    revision: EnumProperty(
        name="Revision", description="Select revision", items=enum_revisions
    )


class MV_OT_create_revision(Operator):
    bl_idname = "mv.create_revision"
    bl_label = "Create Revision"

    def invoke(self, context, event):
        wm = context.window_manager
        return wm.invoke_props_dialog(self, width=400)

    def execute(self, context):
        project = find_project(context.scene.mv_state.project)
        asset = find_asset(project, context.scene.mv_state.asset)
        task = find_task(asset, context.scene.mv_state.task)
        revision = context.scene.mv_state.revision
        new_revision = int(revision) + 1

        task_status = gazu.task.get_task_status_by_name("todo")

        temp_file_path = os.path.join(temp_dir_path, "new_version.glb")

        bpy.ops.export_scene.gltf(filepath=temp_file_path, export_format="GLB")

        (comment, preview_file) = gazu.task.publish_preview(
            task,
            task_status,
            revision=new_revision,
            comment="increment revision",
            preview_file_path=temp_file_path,
        )

        os.remove(temp_file_path)

        self.report({"INFO"}, "Revision created")
        return {"FINISHED"}


class MV_OT_load_revision(Operator):
    bl_idname = "mv.load_revision"
    bl_label = "Load Revision"

    def execute(self, context):
        project = find_project(context.scene.mv_state.project)
        asset = find_asset(project, context.scene.mv_state.asset)
        task = find_task(asset, context.scene.mv_state.task)
        revision = context.scene.mv_state.revision
        preview_files = gazu.files.get_all_preview_files_for_task(task)

        temp_file_path = os.path.join(temp_dir_path, "new_version.glb")

        preview_file = preview_files[int(revision) - 1]
        gazu.files.download_preview_file(preview_file, temp_file_path)
        bpy.ops.import_scene.gltf(filepath=temp_file_path)

        os.remove(temp_file_path)

        self.report({"INFO"}, "Opened Revision")
        return {"FINISHED"}


class MV_PT_panel(Panel):
    bl_label = "Model Versioning"
    bl_idname = "MV_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ModelVersion"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        mv = scene.mv_state

        # row = layout.row()
        # row.operator("mv.refresh", icon="FILE_REFRESH")

        layout.label(text="Project")
        layout.prop(mv, "project", text="")
        row = layout.row(align=True)

        layout.separator()
        layout.label(text="Asset")
        layout.prop(mv, "asset", text="")
        row = layout.row(align=True)

        layout.separator()
        layout.label(text="Task")
        layout.prop(mv, "task", text="")
        row = layout.row(align=True)

        layout.separator()
        layout.label(text="Revision")
        layout.prop(mv, "revision", text="")
        row = layout.row(align=True)

        row.operator("mv.create_revision", text="Create Revision", icon="ADD")
        layout.operator(
            "mv.load_revision", text="Load Selected Revision", icon="IMPORT"
        )


classes = (
    MV_State,
    MV_OT_create_revision,
    MV_OT_load_revision,
    MV_PT_panel,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.mv_state = PointerProperty(type=MV_State)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    if hasattr(bpy.types.Scene, "mv_state"):
        del bpy.types.Scene.mv_state


if __name__ == "__main__":
    register()
