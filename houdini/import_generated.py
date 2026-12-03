# Ejecutar dentro de Houdini/Houdini Apprentice mediante Python Source Editor.
from __future__ import annotations
import json
from pathlib import Path
import hou


def build_network(input_path: str, output_stl: str, hip_path: str | None=None) -> dict:
    source=Path(input_path).resolve(); target=Path(output_stl).resolve(); target.parent.mkdir(parents=True,exist_ok=True)
    obj=hou.node("/obj"); old=obj.node("CH_GENERATED_IMPORT")
    if old: old.destroy()
    geo=obj.createNode("geo","CH_GENERATED_IMPORT");
    for child in geo.children(): child.destroy()
    file_sop=geo.createNode("file","01_IMPORT"); file_sop.parm("file").set(str(source))
    clean=geo.createNode("clean","02_CLEAN"); clean.setInput(0,file_sop)
    try:
        poly=geo.createNode("polydoctor","03_POLYDOCTOR"); poly.setInput(0,clean)
    except hou.OperationFailed:
        poly=clean
    normal=geo.createNode("normal","04_NORMALS"); normal.setInput(0,poly)
    out=geo.createNode("null","OUT_PRINT"); out.setInput(0,normal); out.setDisplayFlag(True); out.setRenderFlag(True)
    rop=geo.createNode("rop_geometry","EXPORT_STL"); rop.setInput(0,out); rop.parm("sopoutput").set(str(target))
    geo.layoutChildren()
    if hip_path: hou.hipFile.save(str(Path(hip_path).resolve()))
    return {"input":str(source),"output_stl":str(target),"node":out.path(),"rop":rop.path()}


def export_now(input_path: str, output_stl: str, hip_path: str | None=None) -> dict:
    result=build_network(input_path,output_stl,hip_path)
    hou.node(result["rop"]).render()
    report=Path(output_stl).with_suffix(".houdini_report.json"); report.write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result
