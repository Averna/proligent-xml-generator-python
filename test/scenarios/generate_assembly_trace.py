from __future__ import annotations

import datetime
from pathlib import Path

from proligent import model
from proligent.model import (
    AssemblyActionKind,
    AssemblyTrace,
    ComponentUnit,
    DataWareHouse,
    ExecutionStatusKind,
    OperationRun,
    ProcessRun,
    ProductUnit,
    SequenceRun,
    Util,
)


def _at(start: datetime.datetime, minutes: int) -> datetime.datetime:
    return start + datetime.timedelta(minutes=minutes)


def generate_assembly_trace(
        output_path: Path,
        start_timestamp: datetime.datetime | None = None) -> Path:
    default_start = start_timestamp or datetime.datetime(2025, 4, 1, 8, 0, 0)
    generation_time = start_timestamp or _at(default_start, 60)
    start_timestamp = start_timestamp or default_start

    util_original = model.UTIL
    model.UTIL = Util(timezone="America/New_York")
    try:
        warehouse = DataWareHouse(generation_time=generation_time)
        parent = warehouse.set_product_unit(ProductUnit(
            product_unit_identifier="PU-ASM-001",
            product_full_name="XmlGenerator/Product/assembly_trace",
        ))
        subassembly = warehouse.add_product_unit(ProductUnit(
            product_unit_identifier="PU-SUB-001",
            product_full_name="XmlGenerator/Product/assembly_trace/subassembly",
        ))

        process = warehouse.set_process_run(ProcessRun(
            name="XmlGenerator/Process/assembly_trace",
            version="1.0",
            process_mode="PROD",
            product_unit_identifier=parent.product_unit_identifier,
            product_full_name=parent.product_full_name,
            start_time=start_timestamp,
        ))
        operation = process.add_operation_run(OperationRun(
            name="Operation/AssemblyTrace",
            station="XmlGenerator/Station/assembly_trace",
            user="scenario.operator",
            start_time=start_timestamp,
        ))
        sequence = operation.add_sequence_run(SequenceRun(
            name="Sequence/AssemblyTrace",
            start_time=_at(start_timestamp, 1),
        ))
        sequence.complete(ExecutionStatusKind.PASS, _at(start_timestamp, 10))
        operation.complete(ExecutionStatusKind.PASS, _at(start_timestamp, 11))
        process.complete(ExecutionStatusKind.PASS, _at(start_timestamp, 12))

        component = ComponentUnit(
            manufacturer="Acme Components",
            manufacturer_part_number="CAP-100",
            component_full_name="Parts/Capacitor",
            manufacturer_lot="LOT-42",
            manufacturer_serial_number="CAP-0007",
        )
        warehouse.add_assembly_trace(AssemblyTrace(
            parent=parent,
            child=subassembly,
            action=AssemblyActionKind.ASSEMBLE,
            action_time=_at(start_timestamp, 2),
            reference_designator="U1",
            context=operation,
            station_full_name=operation.station,
            operator=operation.user,
        ))
        warehouse.add_assembly_trace(AssemblyTrace(
            parent=parent,
            child=component,
            action=AssemblyActionKind.SET_CURRENT,
            action_time=_at(start_timestamp, 3),
            reference_designator="C1",
            context=sequence,
            station_full_name=operation.station,
            operator=operation.user,
        ))
        warehouse.add_assembly_trace(AssemblyTrace(
            parent=parent,
            child=component,
            action=AssemblyActionKind.DISASSEMBLE,
            action_time=_at(start_timestamp, 4),
            reference_designator="C1",
            context=sequence,
            failure_id="11111111-2222-3333-4444-555555555555",
            station_full_name=operation.station,
            operator=operation.user,
        ))

        warehouse.save_xml(output_path)
    finally:
        model.UTIL = util_original

    return output_path

