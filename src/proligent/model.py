import datetime
from enum import Enum
from pathlib import Path
from dataclasses import dataclass, field
from typing import Any, Iterable, List
from xml.etree import ElementTree as ET
from xsdata.formats.dataclass.context import XmlContext
from xsdata.formats.dataclass.serializers import XmlSerializer


from proligent.datawarehouse.datawarehouse import ProligentDatawarehouse
from proligent.datawarehouse.datawarehouse_assembly_xsd import (
    AssemblyActionKind as _AssemblyActionKind,
    AssemblyContextType,
    AssemblyTraceParentType,
    AssemblyTraceType,
    OperationRunAssemblyContextType,
    SequenceRunAssemblyContextType,
)
from proligent.datawarehouse.datawarehouse_component_unit import (
    ComponentUnitIdentifierType,
    ComponentUnitReferenceType,
)
from proligent.datawarehouse.datawarehouse_process_run import ProcessRunType
from proligent.datawarehouse.datawarehouse_operation_run import OperationRunType
from proligent.datawarehouse.datawarehouse_sequence_run import SequenceRunType
from proligent.datawarehouse.datawarehouse_step_run import StepRunType
from proligent.datawarehouse.datawarehouse_measure import MeasureType
from proligent.datawarehouse.datawarehouse_model import (
    CharacteristicType,
    DocumentType,
    ExecutionStatusKind as _ExecutionStatusKind,
    MeasureKind as _MeasureKind,
    ProductUnitUniqueIdentifierType,
)
from proligent.datawarehouse.datawarehouse_product_unit import ProductUnitType
from proligent.validators import FileNameValidator

# DEPRECATED: import these two items from util.py for backward compatibility
# e.g. from proligent.model import UTIL, Util should be changed
from proligent.util import UTIL, Util


# Re-export ExecutionStatusKind so callers can import it from this namespace.
ExecutionStatusKind = _ExecutionStatusKind
MeasureKind = _MeasureKind
AssemblyActionKind = _AssemblyActionKind

_RESERVED_CHARACTERISTIC_PREFIX = "Proligent."
_RESERVED_CHARACTERISTIC_ERROR = (
    f"Characteristic names starting with '{_RESERVED_CHARACTERISTIC_PREFIX}' "
    "are reserved for internal use."
)


class Buildable:
    """
    Base class for objects that can produce Datawarehouse DTOs and XML payloads.
    """
    def build(self) -> Any:
        """
        Create the xsdata dataclass instance that mirrors the Datawarehouse
        schema element for this object.
        """
        return None

    def to_xml(self) -> str:
        """
        Serialize the built dataclass to an XML string ready for Proligent
        ingestion.
        """
        # Initialize the context, parser, and serializer
        context = XmlContext()
        serializer = XmlSerializer(context=context)

        # Serialize the dataclass instance to an XML string
        return serializer.render(self.build())

    def save_xml(self, destination: str = ''):
        """
        Write the XML representation to disk.

        If ``destination`` is not provided, the file is placed in the default
        Integration Service pickup directory with a generated name.

        The file name must start with prefix "Proligent_", and end with extension ".xml".

        Raises:
            ValueError: If the provided file name does not start with "Proligent_" or does not end with ".xml".
        """
        if destination == '':
            folder = Path(UTIL.destination_dir)
            name = 'Proligent_' + UTIL.uuid() + '.xml'
            destination: Path = folder / name
        else:
            destination = Path(destination)
            # Validate file name when caller provides it
            FileNameValidator.validate_xml_file_name(str(destination))
        xml_string = self.to_xml()
        root = ET.fromstring(xml_string)
        if root.tag.startswith("{"):
            namespace = root.tag.split("}", 1)[0][1:]
            ET.register_namespace("", namespace)
        ET.indent(root, space='  ')
        tree = ET.ElementTree(root)
        with destination.open('wb') as file:
            tree.write(file, encoding='utf-8', xml_declaration=True)


class LimitExpression(Enum):
    """
    Expressions that describe how numeric limits should be interpreted when
    attached to a measurement value in the Datawarehouse model.
    """
    LOWERBOUND_LEQ_X_LEQ_HIGHER_BOUND = "LOWERBOUND <= X <= HIGHERBOUND"
    LOWERBOUND_LE_X_LEQ_HIGHER_BOUND = "LOWERBOUND < X <= HIGHERBOUND"
    LOWERBOUND_LEQ_X_LE_HIGHER_BOUND = "LOWERBOUND <= X < HIGHERBOUND"
    LOWERBOUND_LE_X_LE_HIGHER_BOUND = "LOWERBOUND < X < HIGHERBOUND"
    LOWERBOUND_LEQ_X = "LOWERBOUND <= X"
    LOWERBOUND_LE_X = "LOWERBOUND < X"
    X_LEQ_HIGHER_BOUND = "X <= HIGHERBOUND"
    X_LE_HIGHER_BOUND = "X < HIGHERBOUND"
    X_EQ_HIGHER_BOUND = "X == HIGHERBOUND"
    X_NEQ_HIGHER_BOUND = "X != HIGHERBOUND"
    X_LEQ_LOWERBOUND_OR_HIGHERBOUND_LEQ_X = "X <= LOWERBOUND OR HIGHERBOUND <= X"
    X_LE_LOWERBOUND_or_HIGHERBOUND_LEQ_X = "X < LOWERBOUND or HIGHERBOUND <= X"
    X_LEQ_LOWERBOUND_or_HIGHERBOUND_LE_X = "X <= LOWERBOUND or HIGHERBOUND < X"
    X_LE_LOWERBOUND_or_HIGHERBOUND_LE_X = "X < LOWERBOUND or HIGHERBOUND < X"


@dataclass
class Limit:
    """
    Numeric boundaries that accompany a measurement in the Datawarehouse model.

    Field-level docstrings explain each constructor parameter.
    """
    expression: LimitExpression
    """String expression stored as the Measure ``LimitExpression`` attribute."""

    lower_bound: Any = field(default='')
    """Value substituted for the ``LOWERBOUND`` token when present in expression."""

    higher_bound: Any = field(default='')
    """Value substituted for the ``HIGHERBOUND`` token when present in expression."""

    def __str__(self) -> str:
        """Render the expression string with the current bounds inserted."""
        return self.expression.value.replace('LOWERBOUND', str(self.lower_bound)).replace('HIGHERBOUND', str(self.higher_bound))


@dataclass
class Measure(Buildable):
    """
    Measurement captured during a step run, mapped to the ``Measure`` element
    described in ``Datawarehouse.Measure.xsd``.

    Field-level docstrings describe each constructor parameter.
    """
    value: bool | str | int | float | datetime.datetime
    """Recorded value stored in the ``Value`` element."""

    id: str = field(default_factory=UTIL.uuid)
    """Unique identifier written to ``MeasureId`` (unique per step run)."""

    limit: Limit | None = field(default=None)
    """Optional ``Limit`` block honoring supported expressions."""

    time: datetime.datetime = field(default_factory=datetime.datetime.now)
    """Timestamp mapped to ``MeasureTime`` describing when the value was acquired."""

    comments: str = field(default='')
    """Free-form note written to the ``Comments`` attribute."""

    unit: str = field(default='')
    """Engineering unit name persisted to ``Unit`` (required when ``symbol`` is set)."""

    symbol: str = field(default='')
    """Unit symbol stored in ``Symbol`` (required when ``unit`` is set)."""

    status: ExecutionStatusKind | None = field(default=None)
    """Execution status emitted as ``MeasureExecutionStatus``."""

    precision: int | None = field(default=None)
    """Optional numeric precision of the measure value written to the ``Precision`` attribute on ``Value``. Only valid for values of type REAL."""

    @staticmethod
    def _init_value(value: bool | str | int | float | datetime.datetime) -> MeasureType.Value:
        """Create a MeasureType.Value object based on the type of ``value``."""
        if type(value) is str:
            kind = MeasureKind.STRING
        elif type(value) is bool:
            kind = MeasureKind.BOOL
        elif type(value) is int:
            kind = MeasureKind.INTEGER
        elif type(value) is float:
            kind = MeasureKind.REAL
        elif type(value) is datetime.datetime:
            kind = MeasureKind.DATETIME
        else:
            raise ValueError('Incompatible value type.')
        return MeasureType.Value(str(value), kind)

    def build(self) -> MeasureType:
        """
        Build the Measure into the XML-ready ``MeasureType`` with value,
        timestamps, limits, and metadata populated.
        """
        measure_type = MeasureType(value=Measure._init_value(self.value),
                                   measure_id=self.id,
                                   measure_time=UTIL.format_datetime(self.time))
        if self.limit is not None:
            measure_type.limit = MeasureType.Limit(limit_expression=str(self.limit))
        if self.comments != '':
            measure_type.comments = self.comments
        if self.unit != '':
            measure_type.unit = self.unit
        if self.symbol != '':
            measure_type.symbol = self.symbol
        if self.status is not None:
            measure_type.measure_execution_status = self.status
        if self.precision is not None:
            measure_type.value.precision = self.precision
        return measure_type


@dataclass
class Characteristic(Buildable):
    """
    Arbitrary key/value metadata serialized to ``Characteristic`` elements in
    the Datawarehouse model.
    """
    full_name: str
    """``FullName`` attribute; must be unique per owning element."""

    value: str = field(default='')
    """Optional ``Value`` attribute (up to 2000 characters)."""

    def build(self) -> CharacteristicType:
        characteristic = CharacteristicType(full_name=self.full_name)
        if self.value != '':
            characteristic.value = self.value
        return characteristic


def _ensure_characteristic_allowed(characteristic: Characteristic) -> None:
    if characteristic.full_name.startswith(_RESERVED_CHARACTERISTIC_PREFIX):
        raise ValueError(_RESERVED_CHARACTERISTIC_ERROR)


def _ensure_characteristics_allowed(characteristics: Iterable[Characteristic]) -> None:
    for characteristic in characteristics:
        _ensure_characteristic_allowed(characteristic)


@dataclass
class Document(Buildable):
    """
    Reference to a document attached to a run or product unit.

    Field docstrings detail the constructor parameters.

    IMPORTANT: the document referenced by this item needs to be renamed to
    include the valid prefix and the file's identifier.

    See property `suggested_document_file_name` for details.
    """

    file_name: str
    """
    Filename of the document. Can be any filename.
    """

    identifier: str = field(default_factory=UTIL.uuid)
    """
    Optional GUID identifier. If not provided, a UUID will be auto-generated.
    """

    name: str = field(default='')
    """Optional human-readable identifier stored in ``Name``."""

    description: str = field(default='')
    """Optional description persisted to ``Description``."""

    @property
    def suggested_document_file_name(self) -> str:
        """
        Generate a suggested full document filename by concatenating
        'Document_' + identifier + file_name.

        Returns:
            A suggested filename in the format: Document_<guid>_<file_name>
        """
        return f"Document_{self.identifier}_{self.file_name}"

    def build(self) -> DocumentType:
        """
        Build the Document instance into the Proligent DocumentType.

        If identifier is not provided, a UUID will be auto-generated.
        """
        document_type = DocumentType(identifier=self.identifier, file_name=self.file_name)
        if self.name != '':
            document_type.name = self.name
        if self.description != '':
            document_type.description = self.description
        return document_type


@dataclass
class ManufacturingStep(Buildable):
    """
    Common attributes shared by the process/operation/sequence/step run types in
    the Datawarehouse model. Field docstrings document each constructor
    argument.
    """
    id: str = field(default_factory=UTIL.uuid)
    """
    Identifier persisted to the relevant ``*_Id`` attribute.
    Auto-generated with random value if omitted (recommended).
    """

    name: str = field(default='')
    """Display name serialized to ``StepName``/``SequenceFullName``/``OperationName``/etc."""

    status: ExecutionStatusKind = field(default=ExecutionStatusKind.NOT_COMPLETED)
    """Execution status value stored in the respective ``*_Status`` attribute."""

    start_time: datetime.datetime = field(default_factory=datetime.datetime.now)
    """Start timestamp persisted to ``StartDate`` or ``*_StartTime``."""

    end_time: datetime.datetime = field(default_factory=datetime.datetime.now)
    """Completion timestamp persisted to ``EndDate`` or ``*_EndTime``."""

    def complete(self,
                 status: ExecutionStatusKind,
                 end_time: datetime.datetime | None = None) -> None:
        """
        Mark the step as finished and set the execution status and end time that
        will be serialized to the Datawarehouse payload.
        """
        self.status = status
        self.end_time = end_time or datetime.datetime.now()


@dataclass
class VersionedManufacturingStep(ManufacturingStep):
    """
    Extension of ``ManufacturingStep`` that carries the process/sequence version
    number written to the ``*_Version`` attribute. Field docstrings describe
    both the inherited parameters and the ``version`` attribute.
    """
    version: str = field(default='')
    """Version string written to ``SequenceVersion`` or ``ProcessVersion``."""


@dataclass
class StepRun(ManufacturingStep):
    """
    Execution of a single manufacturing step, serialized to ``StepRun`` with
    measures, characteristics, and attached documents. Field docstrings describe
    each constructor parameter.
    """
    measure: Measure | None = field(default=None, repr=False)
    """Optional initial measurement seeded into the ``Measure`` collection."""

    characteristics: List[Characteristic] = field(default_factory=list)
    """Metadata entries serialized under ``Characteristic``."""

    documents: List[Document] = field(default_factory=list)
    """Document references serialized under ``Document``."""

    _measures: List[Measure] = field(default_factory=list, init=False)
    """Internal accumulator of measurements attached to the run."""

    def __post_init__(self):
        # Initialize the internal list and seed it with the provided measure (if any).
        self._measures = []
        if self.measure is not None:
            self._measures.append(self.measure)
        # Drop the constructor-only attribute to discourage direct access later on.
        self.measure = None
        _ensure_characteristics_allowed(self.characteristics)

    def build(self) -> StepRunType:
        """
        Build the step run into the XML-ready ``StepRunType`` including measures,
        execution timestamps, status, characteristics, and documents.
        """
        step_run_type = StepRunType(step_run_id=self.id)
        step_run_type.measure = [measure.build() for measure in self._measures]
        step_run_type.start_date = UTIL.format_datetime(self.start_time)
        if self.status != ExecutionStatusKind.NOT_COMPLETED:
            step_run_type.end_date = UTIL.format_datetime(self.end_time)
        if self.name != '':
            step_run_type.step_name = self.name
        if self.status is not None:
            step_run_type.step_execution_status = self.status
        if self.characteristics:
            step_run_type.characteristic = [
                characteristic.build() for characteristic in self.characteristics
            ]
        if self.documents:
            step_run_type.document = [document.build() for document in self.documents]
        return step_run_type

    def add_measure(self, measure: Measure) -> Measure:
        """
        Attach a measurement that will be emitted inside this ``StepRun``'s
        ``measure`` collection.

        We don't recommend having more than one measure per ``StepRun``; some
        downstream reports may not handle multiples.
        """
        self._measures.append(measure)
        return measure

    def add_characteristic(self, characteristic: Characteristic) -> Characteristic:
        """Attach metadata that will be serialized under this step run."""
        _ensure_characteristic_allowed(characteristic)
        self.characteristics.append(characteristic)
        return characteristic

    def add_document(self, document: Document) -> Document:
        """Associate a document reference with this step run."""
        self.documents.append(document)
        return document

    AddMeasure = add_measure
    AddCharacteristic = add_characteristic
    AddDocument = add_document


@dataclass
class SequenceRun(VersionedManufacturingStep):
    """
    Ordered collection of step runs executed on a station/user, mapped to the
    ``SequenceRun`` element in the Datawarehouse model. Field docstrings describe
    every constructor parameter.
    """
    steps: List[StepRun] = field(default_factory=list)
    """Step runs executed within this sequence (``StepRun`` children)."""

    user: str = field(default='')
    """Operator stored in the ``User`` attribute (non-updatable)."""

    characteristics: List[Characteristic] = field(default_factory=list)
    """Metadata entries serialized under ``Characteristic``."""

    documents: List[Document] = field(default_factory=list)
    """Document references serialized under ``Document``."""

    _station: str = field(default='', init=False, repr=False)
    """Station context applied internally from the owning ``OperationRun``."""

    def __post_init__(self) -> None:
        _ensure_characteristics_allowed(self.characteristics)

    @property
    def station(self) -> str:
        """Return the station assigned by the enclosing ``OperationRun``."""
        return self._station

    @station.setter
    def station(self, value: str) -> None:
        raise AttributeError("SequenceRun.station is managed by the parent OperationRun; set station on OperationRun instead.")

    def _assign_station(self, station: str) -> None:
        """Internal helper used by OperationRun to propagate its station."""
        if station == '':
            raise ValueError("Station cannot be empty when applied to SequenceRun.")
        if self._station not in ('', station):
            raise ValueError("SequenceRun is already associated with a different station.")
        self._station = station

    def build(self) -> SequenceRunType:
        """
        Build the sequence run into ``SequenceRunType`` with timing, execution
        status, station/user context, characteristics, documents, and nested
        step runs.
        """
        seq_run = SequenceRunType(sequence_run_id=self.id)
        seq_run.step_run = [step.build() for step in self.steps]
        seq_run.start_date = UTIL.format_datetime(self.start_time)
        if self.status != ExecutionStatusKind.NOT_COMPLETED:
            seq_run.end_date = UTIL.format_datetime(self.end_time)
        if self.name != '':
            seq_run.sequence_full_name = self.name
        if self.status is not None:
            seq_run.sequence_execution_status = self.status
        if self.version != '':
            seq_run.sequence_version = self.version
        if self._station == '':
            raise ValueError("SequenceRun must be added to an OperationRun with a station before building.")
        seq_run.station_full_name = self._station
        if self.user != '':
            seq_run.user = self.user
        if self.characteristics:
            seq_run.characteristic = [
                characteristic.build() for characteristic in self.characteristics
            ]
        if self.documents:
            seq_run.document = [document.build() for document in self.documents]
        return seq_run

    def add_step_run(self, step_run: StepRun) -> StepRun:
        """Append a step run that will be serialized within ``sequence_run``."""
        self.steps.append(step_run)
        return step_run

    def add_characteristic(self, characteristic: Characteristic) -> Characteristic:
        """Attach metadata that will be serialized under this sequence run."""
        _ensure_characteristic_allowed(characteristic)
        self.characteristics.append(characteristic)
        return characteristic

    def add_document(self, document: Document) -> Document:
        """Associate a document reference with this sequence run."""
        self.documents.append(document)
        return document

    AddStepRun = add_step_run
    AddCharacteristic = add_characteristic
    AddDocument = add_document


@dataclass
class OperationRun(ManufacturingStep):
    """
    Group of sequence runs executed within a process operation, mapped to the
    ``OperationRun`` element. Field-level docstrings describe every parameter.
    """
    station: str = field(default='')
    """Full Station Name, ideally in a hierarchy that allows meaningful grouping. e.g. Country/ManufacturerName/ProductionLine/StationName"""

    sequences: List[SequenceRun] = field(default_factory=list)
    """Sequence runs executed within the operation and emitted as ``SequenceRun``."""

    user: str = field(default='')
    """Operator stored in the ``User`` attribute (non-updatable)."""

    process_name: str = field(default='')
    """Parent process name serialized as ``ProcessFullName``."""

    characteristics: List[Characteristic] = field(default_factory=list)
    """Metadata entries serialized under ``Characteristic``."""

    documents: List[Document] = field(default_factory=list)
    """Document references serialized under ``Document``."""

    test_position_name: str = field(default='')
    """
    Optional test position identifier serialized as the
    ``Proligent.TestPositionName`` characteristic when provided.
    For stations that can test multiple units in parallel. It is not good
    practice to save this information as part of the station full name.
    """

    def __post_init__(self) -> None:
        if self.station == '':
            raise ValueError("OperationRun.station is required and cannot be empty.")
        _ensure_characteristics_allowed(self.characteristics)
        self._propagate_station_to_sequences()

    def _propagate_station_to_sequences(self) -> None:
        for sequence in self.sequences:
            sequence._assign_station(self.station)

    def build(self) -> OperationRunType:
        """
        Build the operation run into ``OperationRunType`` with timing, execution
        status, process name, station/user context, characteristics, documents,
        and nested sequence runs.
        """
        self._propagate_station_to_sequences()
        operation_run = OperationRunType(operation_run_id=self.id)
        operation_run.sequence_run = [sequence.build() for sequence in self.sequences]
        operation_run.operation_run_start_time = UTIL.format_datetime(self.start_time)
        if self.status != ExecutionStatusKind.NOT_COMPLETED:
            operation_run.operation_run_end_time = UTIL.format_datetime(self.end_time)
        if self.name != '':
            operation_run.operation_name = self.name
        if self.status is not None:
            operation_run.operation_status = self.status
        operation_run.station_full_name = self.station
        if self.user != '':
            operation_run.user = self.user
        if self.process_name != '':
            operation_run.process_full_name = self.process_name
        characteristics = list(self.characteristics)
        if self.test_position_name != '':
            characteristics.append(Characteristic(
                full_name="Proligent.TestPositionName",
                value=self.test_position_name,
            ))
        if characteristics:
            operation_run.characteristic = [
                characteristic.build() for characteristic in characteristics
            ]
        if self.documents:
            operation_run.document = [document.build() for document in self.documents]
        return operation_run

    def add_sequence_run(self, sequence_run: SequenceRun) -> SequenceRun:
        """Append a sequence run that will be serialized within ``operation_run``."""
        sequence_run._assign_station(self.station)
        self.sequences.append(sequence_run)
        return sequence_run

    def add_characteristic(self, characteristic: Characteristic) -> Characteristic:
        """Attach metadata that will be serialized under this operation run."""
        _ensure_characteristic_allowed(characteristic)
        self.characteristics.append(characteristic)
        return characteristic

    def add_document(self, document: Document) -> Document:
        """Associate a document reference with this operation run."""
        self.documents.append(document)
        return document

    AddSequenceRun = add_sequence_run
    AddCharacteristic = add_characteristic
    AddDocument = add_document


@dataclass
class ProcessRun(VersionedManufacturingStep):
    """
    Top-level execution of a process, mapped to ``ProcessRun`` with nested
    operation runs. Field docstrings describe the constructor parameters.
    """
    id: str = field(default=None)
    """
    Optional explicit process run ID written to ``ProcessRunId``.

    When ``None`` (the default), ``build()`` automatically uses ``id_deterministic``,
    which is recomputed fresh from the current field values each time. Set this only
    when you need to force a fixed ID regardless of ``product_full_name``,
    ``product_unit_identifier``, or ``process_mode``.

    Unlike ``ManufacturingStep.id``, this field does NOT default to a random UUID.

    Using a deterministic ID by default ensures that operation runs all refer to the
    same process run, which allows for accurate reports generation in Proligent.
    """

    product_unit_identifier: str = field(default_factory=UTIL.uuid)
    """Identifier stored in ``ProductUnitIdentifier`` (immutable once set)."""

    product_full_name: str = field(default='DUT')
    """Full Product Name, ideally in a hierarchy that allows meaningful grouping. e.g. ProductFamily/ProductName/PartNumber"""

    operations: List[OperationRun] = field(default_factory=list)
    """Operation runs serialized inside ``OperationRun``."""

    process_mode: str = field(default='')
    """Optional process mode string persisted to ``ProcessMode`` (e.g. Production, RMA, Debug, GageRNR)."""

    @property
    def id_deterministic(self) -> str:
        """
        Deterministic process run ID computed from the current field values.

        Recomputed every time it is accessed, so it always reflects the latest
        values of ``product_full_name``, ``product_unit_identifier``, ``name``,
        ``version``, and ``process_mode``. Used automatically by ``build()`` when
        ``id`` is ``None``.
        """
        return ProcessRun.build_deterministic_process_run_id(
            self.product_full_name,
            self.product_unit_identifier,
            self.name,
            self.version,
            self.process_mode
        )

    def build(self) -> ProcessRunType:
        """
        Build the process run into ``ProcessRunType`` with execution timing,
        status, process metadata, and nested operation runs.
        """
        process_run_id = self.id if self.id is not None else self.id_deterministic
        process_run = ProcessRunType(process_run_id=process_run_id,
                                     product_unit_identifier=self.product_unit_identifier,
                                     product_full_name=self.product_full_name)
        for operation in self.operations:
            if operation.process_name == '':
                operation.process_name = self.name
        process_run.operation_run = [operation.build() for operation in self.operations]
        process_run.process_run_start_time = UTIL.format_datetime(self.start_time)
        if self.status != ExecutionStatusKind.NOT_COMPLETED:
            process_run.process_run_end_time = UTIL.format_datetime(self.end_time)
        if self.name != '':
            process_run.process_full_name = self.name
        if self.status is not None:
            process_run.process_run_status = self.status
        if self.version != '':
            process_run.process_version = self.version
        if self.process_mode != '':
            process_run.process_mode = self.process_mode
        return process_run

    def add_operation_run(self, operation_run: OperationRun) -> OperationRun:
        """Append an operation run that will be serialized within ``operation_run``."""
        if operation_run.process_name == '' and self.name != '':
            operation_run.process_name = self.name
        self.operations.append(operation_run)
        return operation_run

    AddOperationRun = add_operation_run

    @staticmethod
    def build_deterministic_process_run_id(
            product_full_name: str | None,
            identifier: str | None,
            process_full_name: str | None,
            process_version: str | None,
            process_mode: str | None) -> str:
        """
        Build a deterministic process ID from product/process fields and process mode.

        Combines all parameters to create a deterministic GUID.

        Args:
            product_full_name: Full product name (e.g., ProductFamily/ProductName/PartNumber)
            identifier: Product unit identifier
            process_full_name: Process full name (e.g., ProductFamily/ProcessName)
            process_version: Process version string
            process_mode: Process mode string (e.g., Production, RMA, Debug)

        Returns:
            A deterministic GUID string derived from the combined parameters.
        """
        normalized_product_full_name = '' if product_full_name is None else str(product_full_name)
        normalized_identifier = '' if identifier is None else str(identifier)
        normalized_process_full_name = '' if process_full_name is None else str(process_full_name)
        normalized_process_version = '' if process_version is None else str(process_version)
        normalized_process_mode = '' if process_mode is None else str(process_mode)

        input_text = (
            f"{normalized_product_full_name}-{normalized_identifier}-"
            f"{normalized_process_full_name}-{normalized_process_version}-{normalized_process_mode}"
        )
        return Util.get_deterministic_guid(input_text)


@dataclass
class ProductUnit(Buildable):
    """
    Description of the product unit involved in a process, mapped to the
    ``ProductUnit`` element. Field docstrings describe each constructor
    parameter.
    """
    product_unit_identifier: str = field(default_factory=UTIL.uuid)
    """Unique identifier stored in ``ProductUnitIdentifier`` (per product name)."""

    product_full_name: str = field(default='')
    """Full Product Name, ideally in a hierarchy that allows meaningful grouping. e.g. ProductFamily/ProductName/PartNumber"""

    characteristics: List[Characteristic] = field(default_factory=list)
    """Metadata entries serialized under ``Characteristic``."""

    documents: List[Document] = field(default_factory=list)
    """Document references serialized under ``Document``."""

    manufacturer: str = field(default=None)
    """Manufacturer/site stored in ``ByManufacturer`` (immutable once sent)."""

    creation_time: datetime.datetime = field(default=None)
    """Creation timestamp emitted as ``CreationTime`` (immutable once sent)."""

    manufacturing_time: datetime.datetime = field(default=None)
    """Manufacturing timestamp emitted as ``ManufacturingTime`` (immutable once sent)."""

    scrapped: bool = field(default=None)
    """Flag stored in ``Scrapped``; omitted implies ``False``."""

    scrap_time: datetime.datetime = field(default=None)
    """Timestamp stored in ``ScrappedTime``; required when ``scrapped`` is true."""

    def __post_init__(self) -> None:
        _ensure_characteristics_allowed(self.characteristics)

    def build(self) -> ProductUnitType:
        """
        Build the product unit into ``ProductUnitType`` with identifiers,
        timestamps, manufacturer information, characteristics, and documents.
        """
        product_unit_type = ProductUnitType(
            product_unit_identifier=self.product_unit_identifier,
            product_full_name=self.product_full_name,
        )
        if self.manufacturer:
            product_unit_type.by_manufacturer = self.manufacturer
        if self.creation_time:
            product_unit_type.creation_time = UTIL.format_datetime(self.creation_time)
        if self.manufacturing_time:
            product_unit_type.manufacturing_time = UTIL.format_datetime(self.manufacturing_time)
        if self.scrapped:
            product_unit_type.scrapped = self.scrapped
        if self.scrap_time:
            product_unit_type.scrapped_time = UTIL.format_datetime(self.scrap_time)
        if self.characteristics:
            product_unit_type.characteristic = [
                characteristic.build() for characteristic in self.characteristics
            ]
        if self.documents:
            product_unit_type.document = [document.build() for document in self.documents]
        return product_unit_type

    def add_characteristic(self, characteristic: Characteristic) -> Characteristic:
        """Attach metadata that will be serialized under this product unit."""
        _ensure_characteristic_allowed(characteristic)
        self.characteristics.append(characteristic)
        return characteristic

    def add_document(self, document: Document) -> Document:
        """Associate a document reference with this product unit."""
        self.documents.append(document)
        return document

    AddCharacteristic = add_characteristic
    AddDocument = add_document


class AssemblyTraceContextKind(Enum):
    """Kind of run referenced by an ``AssemblyTraceContext``."""
    OPERATION_RUN = "OperationRun"
    SEQUENCE_RUN = "SequenceRun"


@dataclass
class AssemblyTraceContext:
    """
    Execution context of an assembly trace: the ID of the operation run or
    sequence run in which the action was performed. The run is only
    referenced; it is not built or exported by the trace.

    An ``OperationRun`` or ``SequenceRun`` object can also be given directly
    as the ``context`` of an ``AssemblyTrace``.
    """
    id: str
    """GUID of the referenced run."""

    kind: AssemblyTraceContextKind
    """Whether ``id`` is an operation run or a sequence run."""

    def build(self) -> AssemblyContextType:
        """Build the context into the XML-ready ``AssemblyContextType``."""
        if self.kind == AssemblyTraceContextKind.OPERATION_RUN:
            return AssemblyContextType(operation_run=OperationRunAssemblyContextType(id=self.id))
        return AssemblyContextType(sequence_run=SequenceRunAssemblyContextType(id=self.id))


@dataclass
class ComponentUnit(Buildable):
    """
    Component manufactured by a supplier, mapped to the
    ``ComponentUnitIdentifier`` described in ``Datawarehouse.ComponentUnit.xsd``.
    Use it as the child of an ``AssemblyTrace``; internally manufactured
    subassemblies are ``ProductUnit`` objects instead.
    """
    manufacturer: str
    """Original manufacturer of the component (full name)."""

    manufacturer_part_number: str
    """Part number defined by the supplier."""

    component_full_name: str
    """Component full name in your process (or the part number if none exists)."""

    manufacturer_lot: str = field(default='')
    """Optional lot number defined by the supplier."""

    manufacturer_serial_number: str = field(default='')
    """Optional serial number defined by the supplier."""

    def build(self) -> ComponentUnitIdentifierType:
        """Build the component into ``ComponentUnitIdentifierType``."""
        component = ComponentUnitIdentifierType(
            manufacturer=self.manufacturer,
            manufacturer_part_number=self.manufacturer_part_number,
            component_full_name=self.component_full_name,
        )
        if self.manufacturer_lot != '':
            component.manufacturer_lot = self.manufacturer_lot
        if self.manufacturer_serial_number != '':
            component.manufacturer_serial_number = self.manufacturer_serial_number
        return component


@dataclass
class AssemblyTrace(Buildable):
    """
    Assembly, disassembly, or "set current" event, mapped to a top-level
    ``AssemblyTrace``.

    In Proligent a trace is an immutable fact, identified by the parent
    (including the reference designator), the child, the action, and the
    action time. It cannot be updated or deleted. Adding a trace to a warehouse
    does not create product records for the parent or child.
    """
    parent: ProductUnit
    """Parent product unit that contains the child."""

    child: ProductUnit | ComponentUnit
    """Child that was assembled: a ``ProductUnit`` or a supplier ``ComponentUnit``."""

    action: AssemblyActionKind
    """``ASSEMBLE``, ``DISASSEMBLE`` or ``SET_CURRENT``."""

    action_time: datetime.datetime
    """
    Time of the action; there is no default. For ``SET_CURRENT`` it is when the
    existing assembly was observed and entered in the system, not necessarily
    when it was physically assembled.
    """

    reference_designator: str = field(default='')
    """Optional location/instance name of the child on the parent."""

    context: AssemblyTraceContext | OperationRun | SequenceRun | None = field(default=None)
    """Optional context: an ``AssemblyTraceContext``, or an operation/sequence run object."""

    failure_id: str = field(default='')
    """Optional GUID of the failure that motivated the action."""

    station_full_name: str = field(default='')
    """Optional full name of the station where the action was performed."""

    operator: str = field(default='')
    """Optional operator who performed the action."""

    child_component_count: int = field(default=1)
    """Number of identical child components; defaults to 1."""

    def _context(self) -> AssemblyTraceContext | None:
        if isinstance(self.context, OperationRun):
            return AssemblyTraceContext(self.context.id, AssemblyTraceContextKind.OPERATION_RUN)
        if isinstance(self.context, SequenceRun):
            return AssemblyTraceContext(self.context.id, AssemblyTraceContextKind.SEQUENCE_RUN)
        return self.context

    def build(self) -> AssemblyTraceType:
        """Build the trace into the XML-ready ``AssemblyTraceType``."""
        parent = AssemblyTraceParentType(
            product_full_name=self.parent.product_full_name,
            product_unit_identifier=self.parent.product_unit_identifier,
        )
        if self.reference_designator != '':
            parent.reference_designator = self.reference_designator

        if isinstance(self.child, ComponentUnit):
            child = ComponentUnitReferenceType(component_unit_identifier=self.child.build())
        else:
            child = ComponentUnitReferenceType(
                product_unit_unique_identifier=ProductUnitUniqueIdentifierType(
                    product_full_name=self.child.product_full_name,
                    product_unit_identifier=self.child.product_unit_identifier,
                )
            )

        trace = AssemblyTraceType(
            parent=parent,
            child=child,
            action=self.action,
            action_time=UTIL.format_datetime(self.action_time),
            child_component_count=self.child_component_count,
        )
        context = self._context()
        if context is not None:
            trace.assembly_context = context.build()
        if self.failure_id != '':
            trace.failure_id = self.failure_id
        if self.station_full_name != '':
            trace.station_full_name = self.station_full_name
        if self.operator != '':
            trace.operator = self.operator
        return trace



@dataclass
class DataWareHouse(Buildable):
    """
    Container for the full Datawarehouse payload, including the top process run,
    product units, and assembly traces. Field docstrings describe constructor
    parameters.
    """
    top_process: ProcessRun | None = field(default=None)
    """Primary ``ProcessRun`` serialized to ``TopProcessRun``."""

    product_unit: ProductUnit | None = field(default=None)
    """Optional primary ``ProductUnit`` serialized to ``ProductUnit`` (exported first)."""

    generation_time: datetime.datetime = field(default_factory=datetime.datetime.now)
    """Timestamp emitted as ``GenerationTime`` for ordering/conflict resolution."""

    source_fingerprint: str = field(default_factory=UTIL.uuid)
    """Identifier stored in ``DataSourceFingerprint`` to prevent replays."""

    additional_product_units: List[ProductUnit] = field(default_factory=list)
    """Extra ``ProductUnit`` records, exported after the primary one in insertion order."""

    assembly_traces: List[AssemblyTrace] = field(default_factory=list)
    """Assembly traces serialized as top-level ``AssemblyTrace`` elements."""

    def build(self) -> ProligentDatawarehouse:
        """
        Build the warehouse into ``ProligentDatawarehouse`` with generation
        time, data source fingerprint, and nested process/product information.
        """
        warehouse = ProligentDatawarehouse(generation_time=UTIL.format_datetime(self.generation_time),
                                           data_source_fingerprint=self.source_fingerprint)
        if self.top_process is not None:
            warehouse.top_process_run = [self.top_process.build()]
        products = ([self.product_unit] if self.product_unit is not None else []) + self.additional_product_units
        if products:
            warehouse.product_unit = [product.build() for product in products]
        if self.assembly_traces:
            warehouse.assembly_trace = [trace.build() for trace in self.assembly_traces]
        return warehouse

    def set_process_run(self, process_run: ProcessRun) -> ProcessRun:
        """Assign the ``ProcessRun`` that will populate ``top_process_run``."""
        self.top_process = process_run
        return process_run

    def set_product_unit(self, product_unit: ProductUnit) -> ProductUnit:
        """Assign the ``ProductUnit`` that will populate ``product_unit``."""
        self.product_unit = product_unit
        return product_unit

    def add_product_unit(self, product_unit: ProductUnit) -> ProductUnit:
        """
        Append an additional ``ProductUnit`` record without replacing the
        primary product set by ``product_unit``/``set_product_unit``.
        """
        self.additional_product_units.append(product_unit)
        return product_unit

    def add_assembly_trace(self, assembly_trace: "AssemblyTrace") -> "AssemblyTrace":
        """Append an ``AssemblyTrace``; no product records are created for it."""
        self.assembly_traces.append(assembly_trace)
        return assembly_trace

    SetProcessRun = set_process_run
    SetProductUnit = set_product_unit
    AddProductUnit = add_product_unit
    AddAssemblyTrace = add_assembly_trace
