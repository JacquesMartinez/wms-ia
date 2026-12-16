"""validar_layout (RN-10, P-15): un caso por código, bordes y ancho mínimo (sin BD)."""

import copy
from decimal import Decimal
from typing import Any

from app.schemas.layout import Layout
from app.services.layout_generador import generar_determinista
from app.services.layout_validacion import validar_layout
from tests.layout_helpers import (
    MINIMO,
    con,
    estante,
    estructura_demo,
    layout_demo,
    pasillos_de,
)


def codigos(res: Any) -> tuple[list[str], list[str]]:
    return [p.codigo for p in res.errores], [p.codigo for p in res.advertencias]


def validar(layout: Layout, estructura: dict[str, Any] | None = None, minimo: Decimal = MINIMO):
    return validar_layout(layout, estructura or estructura_demo(), minimo)


def test_ac_43_layout_del_generador_es_valido_sin_advertencias_con_los_54_niveles() -> None:
    layout = layout_demo()
    res = validar(layout)
    assert (res.errores, res.advertencias, res.valido) == ([], [], True)
    niveles = [n.nivel_id for e in layout.estantes for n in e.niveles]
    assert sorted(niveles) == list(range(1, 55))


def test_ac_51_nivel_faltante() -> None:
    layout = con(layout_demo(), lambda d: estante(d, 1)["niveles"].pop())
    res = validar(layout)
    assert codigos(res) == (["NIVEL_FALTANTE"], [])
    assert res.valido is False
    assert res.errores[0].nivel_id == 3
    assert res.errores[0].mensaje == (
        "El nivel 3 (Zona A › Pasillo P1 › Estante E1 › Nivel 3) no aparece en el layout"
    )


def test_ac_51_nivel_duplicado() -> None:
    def duplicar(d: dict[str, Any]) -> None:
        estante(d, 2)["niveles"].append(copy.deepcopy(estante(d, 1)["niveles"][0]))

    res = validar(con(layout_demo(), duplicar))
    assert codigos(res) == (["NIVEL_DUPLICADO"], [])
    assert res.errores[0].estante_id == 2
    assert res.errores[0].mensaje == (
        "El nivel 1 (Zona A › Pasillo P1 › Estante E1 › Nivel 1) aparece 2 veces en el layout"
    )


def test_nivel_desconocido_o_inactivo() -> None:
    def agregar(d: dict[str, Any]) -> None:
        estante(d, 1)["niveles"].append({"nivel_id": 99, "numero": 4, "y": 3, "alto": 1})

    res = validar(con(layout_demo(), agregar))
    assert codigos(res)[0] == ["NIVEL_DESCONOCIDO"]
    assert res.errores[0].mensaje == "El nivel 99 no está registrado o está inactivo"
    assert res.errores[0].estante_id == 1


def test_nivel_en_otro_estante_no_se_acumula_con_faltante() -> None:
    def mover(d: dict[str, Any]) -> None:
        estante(d, 2)["niveles"].append(estante(d, 1)["niveles"].pop(0))

    res = validar(con(layout_demo(), mover))
    assert codigos(res) == (["NIVEL_EN_OTRO_ESTANTE"], [])
    assert res.errores[0].estante_id == 2
    assert res.errores[0].mensaje.endswith("está dibujado en otro estante (id 2)")


def test_ac_43_estante_pasillo_y_zona_desconocidos() -> None:
    def agregar(d: dict[str, Any]) -> None:
        d["estantes"].append(
            {"id": 99, "pasillo_id": 1, "x": 1, "z": 1, "largo": 1, "fondo": 1, "rotacion": 0,
             "niveles": []}
        )  # fmt: skip
        d["pasillos"].append(
            {"id": 98, "zona_id": 1, "x1": 0, "z1": 1, "x2": 1, "z2": 1, "ancho": 3}
        )
        d["zonas"].append({"id": 97, "codigo": "Z", "x": 0, "z": 0, "largo": 1, "ancho": 1})

    res = validar(con(layout_demo(), agregar))
    assert codigos(res)[0] == ["ESTANTE_DESCONOCIDO", "PASILLO_DESCONOCIDO", "ZONA_DESCONOCIDA"]
    assert [m.mensaje for m in res.errores] == [
        "El estante 99 no está registrado",
        "El pasillo 98 no está registrado",
        "La zona 97 no está registrada",
    ]


def test_ac_51_fuera_de_limites_en_planta() -> None:
    res = validar(con(layout_demo(), lambda d: estante(d, 18).update(x=40)))
    assert codigos(res)[0] == ["FUERA_DE_LIMITES"]
    assert res.errores[0].estante_id == 18
    assert res.errores[0].mensaje == (
        "El estante Zona C › Pasillo P2 › Estante E3 sale del almacén en planta: "
        "x de 38.25 a 41.75 m (largo 40 m)"
    )


def test_fuera_de_limites_en_z_y_un_solo_error_por_estante() -> None:
    res = validar(con(layout_demo(), lambda d: estante(d, 18).update(x=40, z=30)))
    assert len(res.errores) == 1
    assert "x de" in res.errores[0].mensaje  # x se informa antes que z
    res = validar(con(layout_demo(), lambda d: estante(d, 18).update(z=25)))
    assert res.errores[0].mensaje.endswith("z de 24.5 a 25.5 m (ancho 25 m)")


def test_estante_exactamente_en_el_borde_es_valido() -> None:
    res = validar(con(layout_demo(), lambda d: estante(d, 18).update(x=38.25)))
    assert res.errores == []


def test_rotacion_90_que_hace_salir_al_estante() -> None:
    base = con(layout_demo(), lambda d: estante(d, 18).update(x=38, z=24.5))
    assert validar(base).errores == []  # rotación 0: caja 36.25-39.75 x 24-25
    girado = con(base, lambda d: estante(d, 18).update(rotacion=90))
    res = validar(girado)
    assert codigos(res)[0] == ["FUERA_DE_LIMITES"]
    assert "z de 22.75 a 26.25 m" in res.errores[0].mensaje


def test_fuera_de_limites_en_altura() -> None:
    res = validar(con(layout_demo(), lambda d: estante(d, 1)["niveles"][2].update(alto=9)))
    assert codigos(res)[0] == ["FUERA_DE_LIMITES"]
    assert res.errores[0].mensaje == (
        "El estante Zona A › Pasillo P1 › Estante E1 mide 11 m de alto y el almacén 8 m"
    )


def test_ac_51_solape_de_estantes() -> None:
    res = validar(con(layout_demo(), lambda d: estante(d, 2).update(x=5.6)))
    assert codigos(res)[0] == ["SOLAPE_ESTANTES"]
    assert res.errores[0].estante_id == 1
    assert res.errores[0].mensaje == (
        "Los estantes Zona A › Pasillo P1 › Estante E1 y Zona A › Pasillo P1 › Estante E2 "
        "se solapan (2.15 × 1 m)"
    )


def test_estantes_que_se_tocan_sin_solaparse_son_validos() -> None:
    res = validar(con(layout_demo(), lambda d: estante(d, 2).update(x=7.75)))  # 6.0 a 9.5
    assert res.errores == []


def test_ac_68_estante_sin_pasillo_es_advertencia_y_no_bloquea() -> None:
    res = validar(con(layout_demo(), lambda d: estante(d, 1).update(z=1)))
    assert codigos(res) == ([], ["ESTANTE_SIN_PASILLO"])
    assert res.valido is True
    adv = res.advertencias[0]
    assert (adv.estante_id, adv.pasillo_id) == (1, 1)
    assert adv.mensaje == "El estante Zona A › Pasillo P1 › Estante E1 no toca su pasillo P1"


def test_ac_69_pasillo_angosto_depende_del_minimo_configurado() -> None:
    estructura = estructura_demo()
    pasillos_de(estructura)[0]["ancho_m"] = 1.2
    layout = generar_determinista(estructura)
    res = validar(layout, estructura, Decimal("2.5"))
    assert codigos(res) == ([], ["PASILLO_ANGOSTO"])
    assert res.valido is True
    assert res.advertencias[0].mensaje == (
        "El pasillo P1 de la Zona A mide 1.2 m de ancho, menos que el mínimo configurado de 2.5 m"
    )
    assert (res.advertencias[0].pasillo_id, res.advertencias[0].zona_id) == (1, 1)
    assert validar(layout, estructura, Decimal("1.2")).advertencias == []


def test_entrada_fuera_del_perimetro_es_advertencia() -> None:
    estructura = estructura_demo()
    estructura["almacen"]["entrada"] = {"x": 5, "z": 12}
    res = validar(layout_demo(), estructura)
    assert codigos(res) == ([], ["ENTRADA_FUERA_DE_PERIMETRO"])
    assert res.advertencias[0].mensaje == (
        "La entrada (5, 12) no está en el borde del almacén; revise la entrada registrada"
    )


def test_pasillo_y_zona_fuera_de_la_planta_son_advertencias() -> None:
    def sacar(d: dict[str, Any]) -> None:
        d["pasillos"][0]["x2"] = 45
        d["zonas"][2]["largo"] = 20

    res = validar(con(layout_demo(), sacar))
    assert codigos(res) == ([], ["PASILLO_FUERA_DE_LIMITES", "ZONA_FUERA_DE_LIMITES"])
    assert res.advertencias[0].mensaje == "El pasillo P1 de la Zona A sale del almacén en planta"
    assert res.advertencias[1].mensaje == "La zona C sale del almacén en planta"


def test_una_esquina_sola_no_cuenta_como_tocar_el_pasillo() -> None:
    # el estante 1 queda con su esquina apoyada en la del rectángulo del pasillo (z 9.5-12.5)
    layout = con(layout_demo(), lambda d: estante(d, 1).update(x=1.75, z=9.0))  # x 0 - 3.5
    layout = con(layout, lambda d: d["pasillos"][0].update(x1=3.5, x2=14.5))
    res = validar(layout)
    assert "ESTANTE_SIN_PASILLO" in codigos(res)[1]


def test_layout_con_la_estructura_que_no_cabe_informa_fuera_de_limites() -> None:
    estructura = estructura_demo()
    estructura["almacen"]["largo"] = 20
    res = validar(generar_determinista(estructura), estructura)
    assert "FUERA_DE_LIMITES" in codigos(res)[0]
    assert res.valido is False


def test_orden_de_errores_por_codigo_e_id() -> None:
    def romper(d: dict[str, Any]) -> None:
        estante(d, 1)["niveles"].pop()
        estante(d, 5)["niveles"].pop()
        estante(d, 18).update(x=40)

    res = validar(con(layout_demo(), romper))
    assert codigos(res)[0] == ["NIVEL_FALTANTE", "NIVEL_FALTANTE", "FUERA_DE_LIMITES"]
    assert [e.nivel_id for e in res.errores[:2]] == [3, 15]
