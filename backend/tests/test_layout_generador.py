"""Generador determinista en grilla (almacen-3d.md, sección 6.4)."""

from app.services.layout_generador import generar_determinista
from app.services.layout_validacion import validar_layout
from tests.layout_helpers import MINIMO, estructura_demo, layout_demo, pasillos_de


def test_ac_43_geometria_del_seed_segun_la_spec() -> None:
    layout = layout_demo()
    assert [z.x for z in layout.zonas] == [2, 14.5, 27]
    assert [(z.largo, z.ancho, z.z) for z in layout.zonas] == [(12.5, 8, 8.5)] * 3
    assert [(p.z1, p.z2) for p in layout.pasillos][:2] == [(11, 11), (15, 15)]
    primeros = [e for e in layout.estantes if e.pasillo_id == 1]
    assert [e.x for e in primeros] == [4.25, 8.25, 12.25]
    assert {e.z for e in primeros} == {9}
    assert {e.z for e in layout.estantes if e.pasillo_id == 2} == {13}
    assert all(e.rotacion == 0 for e in layout.estantes)
    assert max(e.x + e.largo / 2 for e in layout.estantes) == 39
    assert [(n.numero, n.y, n.alto) for n in layout.estantes[0].niveles] == [
        (1, 0, 1),
        (2, 1, 1),
        (3, 2, 1),
    ]


def test_ac_43_siempre_valido_con_54_niveles_y_sin_advertencias() -> None:
    layout = layout_demo()
    res = validar_layout(layout, estructura_demo(), MINIMO)
    assert (res.errores, res.advertencias) == ([], [])
    assert sum(len(e.niveles) for e in layout.estantes) == 54


def test_es_determinista_aunque_las_listas_vengan_en_otro_orden() -> None:
    estructura = estructura_demo()
    revuelta = estructura_demo()
    revuelta["zonas"].reverse()
    for pasillo in pasillos_de(revuelta):
        pasillo["estantes"].reverse()
    assert generar_determinista(revuelta) == generar_determinista(estructura)


def test_estructura_que_no_cabe_se_genera_igual_y_la_validacion_lo_informa() -> None:
    estructura = estructura_demo()
    estructura["almacen"]["largo"] = 30  # la zona C pasa de 39,5 m
    res = validar_layout(generar_determinista(estructura), estructura, MINIMO)
    assert "FUERA_DE_LIMITES" in [e.codigo for e in res.errores]


def test_zona_sin_pasillos_y_pasillo_sin_estantes() -> None:
    estructura = estructura_demo()
    estructura["zonas"].append({"id": 9, "codigo": "Z", "nombre": "Vacía", "pasillos": []})
    estructura["zonas"][0]["pasillos"][0]["estantes"] = []
    layout = generar_determinista(estructura)
    assert {z.id for z in layout.zonas} == {1, 2, 3, 9}
    res = validar_layout(layout, estructura, MINIMO)
    assert res.errores == [] or all(e.codigo == "FUERA_DE_LIMITES" for e in res.errores)
