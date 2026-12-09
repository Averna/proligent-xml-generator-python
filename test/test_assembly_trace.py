from __future__ import annotations

import datetime
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from proligent.model import (
    AssemblyActionKind,
    AssemblyTrace,
    AssemblyTraceContext,
    AssemblyTraceContextKind,
    ComponentUnit,
    DataWareHouse,
    OperationRun,
    ProcessRun,
    ProductUnit,
    SequenceRun,
)
from proligent.xml_validate import validate_xml

NS = {"p": "http://www.averna.com/products/proligent/analytics/DIT/6.85"}
GUID = "11111111-2222-3333-4444-555555555555"
TIME = datetime.datetime(2024, 5, 1, 10, 30, 0, tzinfo=datetime.timezone.utc)

PARENT = ProductUnit("SN-P1", "Product/Parent")
CHILD = ProductUnit("SN-C1", "Product/Child")


def _trace(**kwargs) -> AssemblyTrace:
    values = dict(parent=PARENT, child=CHILD, action=AssemblyActionKind.ASSEMBLE, action_time=TIME)
    values.update(kwargs)
    return AssemblyTrace(**values)


def _save_and_parse(warehouse: DataWareHouse, tmp_path: Path) -> ET.Element:
    path = tmp_path / "Proligent_assembly.xml"
    warehouse.save_xml(str(path))
    validate_xml(path)
    return ET.parse(path).getroot()


@pytest.mark.parametrize("action", list(AssemblyActionKind))
def test_each_action_serializes_and_validates(action, tmp_path):
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace(action=action))
    trace = _save_and_parse(warehouse, tmp_path).find("p:AssemblyTrace", NS)
    assert trace.get("Action") == action.value
    assert trace.get("ActionTime").endswith("+00:00")
    assert trace.get("ChildComponentCount") == "1"
    parent = trace.find("p:Parent", NS)
    assert parent.get("ProductFullName") == "Product/Parent"
    assert parent.get("ProductUnitIdentifier") == "SN-P1"


def test_positional_arguments():
    trace = AssemblyTrace(PARENT, CHILD, AssemblyActionKind.ASSEMBLE, TIME, "U1").build()
    assert trace.parent.reference_designator == "U1"


def test_reference_designator_serialized_or_omitted(tmp_path):
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace(reference_designator="U22"))
    warehouse.add_assembly_trace(_trace())
    root = _save_and_parse(warehouse, tmp_path)
    parents = root.findall("p:AssemblyTrace/p:Parent", NS)
    assert [p.get("ReferenceDesignator") for p in parents] == ["U22", None]


def test_product_unit_child(tmp_path):
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace())
    child = _save_and_parse(warehouse, tmp_path).find("p:AssemblyTrace/p:Child", NS)
    assert len(child) == 1
    unique = child.find("p:ProductUnitUniqueIdentifier", NS)
    assert unique.get("ProductFullName") == "Product/Child"
    assert unique.get("ProductUnitIdentifier") == "SN-C1"


def test_component_unit_child_with_lot_and_serial(tmp_path):
    component = ComponentUnit("Acme", "PN-1", "Parts/Resistor",
                              manufacturer_lot="LOT1", manufacturer_serial_number="S9")
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace(child=component))
    child = _save_and_parse(warehouse, tmp_path).find("p:AssemblyTrace/p:Child", NS)
    assert len(child) == 1
    identifier = child.find("p:ComponentUnitIdentifier", NS)
    assert identifier.get("Manufacturer") == "Acme"
    assert identifier.get("ManufacturerPartNumber") == "PN-1"
    assert identifier.get("ComponentFullName") == "Parts/Resistor"
    assert identifier.get("ManufacturerLot") == "LOT1"
    assert identifier.get("ManufacturerSerialNumber") == "S9"


def test_component_unit_lot_and_serial_are_optional():
    identifier = ComponentUnit("Acme", "PN-1", "Parts/Resistor").build()
    assert identifier.manufacturer_lot is None
    assert identifier.manufacturer_serial_number is None


def test_no_context_by_default():
    assert _trace().build().assembly_context is None


@pytest.mark.parametrize("kind, tag", [
    (AssemblyTraceContextKind.OPERATION_RUN, "OperationRun"),
    (AssemblyTraceContextKind.SEQUENCE_RUN, "SequenceRun"),
])
def test_context_from_id_and_kind(kind, tag, tmp_path):
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace(context=AssemblyTraceContext(GUID, kind)))
    root = _save_and_parse(warehouse, tmp_path)
    node = root.find(f"p:AssemblyTrace/p:AssemblyContext/p:{tag}", NS)
    assert node.get("Id") == GUID


def test_context_from_run_objects_does_not_export_runs(tmp_path):
    operation = OperationRun(station="Station/A")
    sequence = SequenceRun()
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace(context=operation))
    warehouse.add_assembly_trace(_trace(context=sequence))
    root = _save_and_parse(warehouse, tmp_path)
    contexts = root.findall("p:AssemblyTrace/p:AssemblyContext/*", NS)
    assert [c.tag.split("}")[1] for c in contexts] == ["OperationRun", "SequenceRun"]
    assert [c.get("Id") for c in contexts] == [operation.id, sequence.id]
    assert root.find("p:TopProcessRun", NS) is None


def test_optional_attributes_serialized(tmp_path):
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace(failure_id=GUID, station_full_name="Site/Station", operator="jdoe"))
    trace = _save_and_parse(warehouse, tmp_path).find("p:AssemblyTrace", NS)
    assert trace.get("FailureId") == GUID
    assert trace.get("StationFullName") == "Site/Station"
    assert trace.get("Operator") == "jdoe"


def test_optional_attributes_omitted_when_absent(tmp_path):
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace())
    trace = _save_and_parse(warehouse, tmp_path).find("p:AssemblyTrace", NS)
    for name in ("FailureId", "StationFullName", "Operator"):
        assert trace.get(name) is None


@pytest.mark.parametrize("count", [0, 1, 5])
def test_child_component_count(count, tmp_path):
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace(child_component_count=count))
    trace = _save_and_parse(warehouse, tmp_path).find("p:AssemblyTrace", NS)
    assert trace.get("ChildComponentCount") == str(count)


def test_naive_action_time_gets_timezone_offset(tmp_path):
    warehouse = DataWareHouse()
    warehouse.add_assembly_trace(_trace(action_time=datetime.datetime(2024, 5, 1, 8, 0, 0)))
    value = _save_and_parse(warehouse, tmp_path).find("p:AssemblyTrace", NS).get("ActionTime")
    assert value[-6] in "+-" and value[-3] == ":"


def test_action_time_has_no_default():
    with pytest.raises(TypeError):
        AssemblyTrace(PARENT, CHILD, AssemblyActionKind.ASSEMBLE)


def test_multiple_traces_and_no_automatic_product_records(tmp_path):
    warehouse = DataWareHouse()
    for action in AssemblyActionKind:
        warehouse.add_assembly_trace(_trace(action=action))
    root = _save_and_parse(warehouse, tmp_path)
    actions = [t.get("Action") for t in root.findall("p:AssemblyTrace", NS)]
    assert actions == ["ASSEMBLE", "DISASSEMBLE", "SET_CURRENT"]
    assert root.findall("p:ProductUnit", NS) == []


def test_add_product_unit_keeps_primary_first(tmp_path):
    warehouse = DataWareHouse(product_unit=ProductUnit("SN-1", "Prod/A"))
    warehouse.add_product_unit(ProductUnit("SN-2", "Prod/B"))
    warehouse.add_product_unit(ProductUnit("SN-3", "Prod/C"))
    root = _save_and_parse(warehouse, tmp_path)
    ids = [p.get("ProductUnitIdentifier") for p in root.findall("p:ProductUnit", NS)]
    assert ids == ["SN-1", "SN-2", "SN-3"]


def test_set_product_unit_does_not_remove_additional_products():
    warehouse = DataWareHouse()
    warehouse.add_product_unit(ProductUnit("SN-2", "Prod/B"))
    warehouse.set_product_unit(ProductUnit("SN-1", "Prod/A"))
    assert [p.product_unit_identifier for p in warehouse.build().product_unit] == ["SN-1", "SN-2"]


def test_add_product_unit_without_primary():
    warehouse = DataWareHouse()
    warehouse.add_product_unit(ProductUnit("SN-2", "Prod/B"))
    assert [p.product_unit_identifier for p in warehouse.build().product_unit] == ["SN-2"]


def test_backward_compatibility_single_product_and_process(tmp_path):
    process = ProcessRun(product_unit_identifier="SN-1", product_full_name="Prod/A", name="Proc/A")
    warehouse = DataWareHouse(top_process=process, product_unit=ProductUnit("SN-1", "Prod/A"))
    built = warehouse.build()
    assert len(built.product_unit) == 1
    assert len(built.top_process_run) == 1
    assert built.assembly_trace == []
    _save_and_parse(warehouse, tmp_path)


def test_full_document_validates(tmp_path):
    warehouse = DataWareHouse(product_unit=PARENT)
    warehouse.add_product_unit(CHILD)
    warehouse.add_assembly_trace(_trace(reference_designator="U1", child_component_count=2, operator="jdoe",
                                        context=AssemblyTraceContext(GUID, AssemblyTraceContextKind.OPERATION_RUN)))
    warehouse.add_assembly_trace(_trace(action=AssemblyActionKind.SET_CURRENT,
                                        child=ComponentUnit("Acme", "PN-1", "Parts/Cap"),
                                        context=AssemblyTraceContext(GUID, AssemblyTraceContextKind.SEQUENCE_RUN)))
    _save_and_parse(warehouse, tmp_path)

