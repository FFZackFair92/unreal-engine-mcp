"""Fase 16: Data Table, Enhanced Input, mesh, texture, riferimenti, redirector, post process,
grafo materiale. Parità con ChiR24/Unreal_mcp, UEAgent e aadeshrao123/Unreal-MCP."""

import json


async def test_datatable_crea_righe_import_export(tools, unreal, tmp_path):
    unreal.state["assets"]["/Game/Data/S_Item.S_Item"] = object()
    r = await tools.ue_datatable("create", "/Game/Data/DT_Oggetti", row_struct="/Game/Data/S_Item.S_Item")
    assert r["created"] is True
    assert (await tools.ue_datatable("create", "/Game/Data/DT_Oggetti", row_struct="x"))["created"] is False

    await tools.ue_datatable("set_row", "/Game/Data/DT_Oggetti", row="Spada", values={"Damage": 12})
    r = await tools.ue_datatable("set_row", "/Game/Data/DT_Oggetti", row="Spada", values={"Weight": 3})
    assert r["names"] == ["Spada"]
    info = await tools.ue_datatable("info", "/Game/Data/DT_Oggetti")
    assert info["first"][0] == {"Name": "Spada", "Damage": 12, "Weight": 3} and info["columns"] == ["Damage", "Weight"]

    csv = tmp_path / "oggetti.csv"
    csv.write_text("---,Damage\nArco,7\nAscia,15\n", encoding="utf-8")
    r = await tools.ue_datatable("import", "/Game/Data/DT_Oggetti", file=str(csv))
    assert r["names"] == ["Arco", "Ascia"]
    await tools.ue_datatable("remove_row", "/Game/Data/DT_Oggetti", row="Arco")
    out = tmp_path / "dt.json"
    r = await tools.ue_datatable("export", "/Game/Data/DT_Oggetti", file=str(out))
    assert r["rows"] == 1 and json.loads(out.read_text())[0]["Name"] == "Ascia"


async def test_datatable_errori_chiari(tools, unreal):
    import pytest

    with pytest.raises(RuntimeError, match="row_struct non trovata"):
        await tools.ue_datatable("create", "/Game/Data/DT_X", row_struct="/Game/Manca.Manca")
    with pytest.raises(RuntimeError, match="Asset non trovato"):
        await tools.ue_datatable("info", "/Game/Data/DT_Manca")


async def test_enhanced_input_wasd(tools, unreal):
    a = await tools.ue_enhanced_input("create_action", "/Game/Input/IA_Move", value_type="axis2d")
    assert a["created"] and a["value_type"] == "axis2d"
    assert unreal.state["assets"]["/Game/Input/IA_Move"].get_editor_property("value_type") == "AXIS2D"
    await tools.ue_enhanced_input("create_context", "/Game/Input/IMC_Default")
    ctx, ia = "/Game/Input/IMC_Default", "/Game/Input/IA_Move"
    await tools.ue_enhanced_input("map", context=ctx, input_action=ia, key="W")
    await tools.ue_enhanced_input("map", context=ctx, input_action=ia, key="S", modifiers=["negate"])
    r = await tools.ue_enhanced_input("map", context=ctx, input_action=ia, key="A",
                                      modifiers=["swizzle", "negate"], triggers=["down"])
    viste = {m["key"]: m for m in r["mappings"]}
    assert viste["S"]["modifiers"] == ["InputModifierNegate"]
    assert viste["A"]["modifiers"] == ["InputModifierSwizzleAxis", "InputModifierNegate"]
    assert viste["A"]["triggers"] == ["InputTriggerDown"] and viste["W"]["action"] == ia
    r = await tools.ue_enhanced_input("unmap", context=ctx, input_action=ia, key="S")
    assert sorted(m["key"] for m in r["mappings"]) == ["A", "W"]
    assert len((await tools.ue_enhanced_input("info", context=ctx))["mappings"]) == 2


async def test_static_mesh_e_texture(tools, unreal):
    from fake_unreal import FakeObject

    m = unreal.unreal.StaticMesh("/Game/Mesh/SM_Roccia")
    m.set_editor_property("nanite_settings", FakeObject(enabled=False))
    m.set_editor_property("body_setup", FakeObject(collision_trace_flag="CTF_USE_DEFAULT"))
    m.set_editor_property("light_map_resolution", 64)
    unreal.state["assets"]["/Game/Mesh/SM_Roccia"] = m
    r = await tools.ue_static_mesh_settings("/Game/Mesh/SM_Roccia", nanite=True, collision="complex_as_simple",
                                            simple_collision="box", lightmap_resolution=128)
    assert r["nanite"] is True and r["collision"] == "CTF_USE_COMPLEX_AS_SIMPLE"
    assert r["simple_collisions"] == 1 and r["lightmap_resolution"] == 128 and r["lods"] == 1
    r = await tools.ue_static_mesh_settings("/Game/Mesh/SM_Roccia", simple_collision="convex", convex_hulls=6)
    assert r["simple_collisions"] == 6

    unreal.state["assets"]["/Game/Tex/T_Roccia_N"] = unreal.unreal.Texture2D()
    r = await tools.ue_texture_settings(["/Game/Tex/T_Roccia_N"], compression="normal", srgb=False,
                                        max_size=2048, lod_group="world_normal", mips="from_group")
    t = r["textures"][0]
    assert t["compression"] == "TC_NORMALMAP" and t["srgb"] is False and t["max_size"] == 2048
    assert t["lod_group"] == "TEXTUREGROUP_WORLD_NORMAL_MAP"


async def test_riferimenti_e_redirector(tools, unreal):
    unreal.state["dependencies"] = {"/Game/M_Roccia": ["/Game/T_Roccia", "/Script/Engine", "/Engine/X"]}
    unreal.state["referencers"]["/Game/M_Roccia"] = ["/Game/Maps/L_Grotta"]
    r = await tools.ue_asset_references("/Game/M_Roccia")
    assert r["dependencies"] == ["/Game/T_Roccia"] and r["referencers"] == ["/Game/Maps/L_Grotta"]
    assert r["safe_to_delete"] is False
    r = await tools.ue_asset_references("/Game/M_Roccia", include_engine=True)
    assert "/Script/Engine" in r["dependencies"]

    unreal.state["assets"]["/Game/Vecchio/M_Roccia"] = object()
    unreal.state["asset_classes"]["/Game/Vecchio/M_Roccia"] = "ObjectRedirector"
    unreal.state["assets"]["/Game/Vecchio/T_Ok"] = object()
    r = await tools.ue_fix_redirectors("/Game/Vecchio")
    assert r["fixed"] == 1 and r["redirectors"] == ["/Game/Vecchio/M_Roccia"]
    assert "/Game/Vecchio/M_Roccia" not in unreal.state["assets"]


async def test_post_process_crea_e_aggiorna(tools, unreal):
    r = await tools.ue_post_process({"exposure": 1.5, "bloom": 0.3, "saturation": 1.2, "nonesiste": 1})
    assert r["created"] is True and r["set"] == {"exposure": "auto_exposure_bias", "bloom": "bloom_intensity",
                                                 "saturation": "color_saturation"}
    assert "nonesiste" in r["failed"]
    pp = next(a for a in unreal.state["actors"] if a.get_actor_label() == "MCP_PostProcess")
    s = pp.get_editor_property("settings")
    assert s.get_editor_property("override_bloom_intensity") is True and pp.get_editor_property("unbound") is True
    assert s.get_editor_property("color_saturation").x == 1.2
    r = await tools.ue_post_process({"vignette": 0.6})
    assert r["created"] is False and len([a for a in unreal.state["actors"] if a.get_actor_label() == "MCP_PostProcess"]) == 1


async def test_grafo_materiale_nodo_per_nodo(tools, unreal):
    import pytest

    await tools.ue_create_material("/Game/Mat", "M_Lava")
    mat = "/Game/Mat/M_Lava"
    await tools.ue_material_graph("add_node", mat, node="colore", node_class="Constant3Vector",
                                  params={"constant": [1, 0.2, 0, 1]})
    await tools.ue_material_graph("add_node", mat, node="tempo", node_class="Time")
    await tools.ue_material_graph("add_node", mat, node="per", node_class="Multiply")
    await tools.ue_material_graph("connect", mat, from_node="colore", to_node="per", to_input="A")
    await tools.ue_material_graph("connect", mat, from_node="tempo", to_node="per", to_input="B")
    r = await tools.ue_material_graph("connect_property", mat, from_node="per", property="emissive_color")
    assert r["nodes"] == ["colore", "per", "tempo"]
    assert ("mcp:colore", "", "mcp:per", "A") in unreal.state["material_node_links"]
    assert "MP_EMISSIVE_COLOR" in unreal.state["material_links"]
    info = await tools.ue_material_graph("info", mat)
    assert {n["node"]: n["class"] for n in info["nodes"]}["per"] == "MaterialExpressionMultiply"
    await tools.ue_material_graph("remove", mat, node="tempo")
    assert (await tools.ue_material_graph("info", mat))["nodes"][-1]["node"] == "per"
    with pytest.raises(RuntimeError, match="non trovato"):
        await tools.ue_material_graph("connect", mat, from_node="manca", to_node="per")
    with pytest.raises(RuntimeError, match="sconosciuta"):
        await tools.ue_material_graph("add_node", mat, node="x", node_class="Nebulosa")
