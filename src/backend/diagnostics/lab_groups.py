"""The Lab's groups, models and parameter sets for the view (the operator's 52.a and 53.a, 30 Nov 2026), from the core's
own data and nothing more: a group as the export names it (`index.groups`) with its members, the pages' Lab readings that
carry its id, grouped by their cell; its document, a tracked Markdown file, rendered here by the core's own Markdown
parser with HTML off, and sanitised again by the view before it is shown; and the registry of hosts, models and parameter
sets (`backend.conversion.reading.parameter_sets`), each set with the groups its cells' readings belong to. Every word the
view shows is said here, so the view computes nothing; a host's and a model's fields, which differ from entry to entry,
come as rows of a label and a value.
"""

from pathlib import Path
from typing import Any

from markdown_it import MarkdownIt
from pydantic import BaseModel

from backend.conversion.reading import parameter_sets
from backend.diagnostics.readings import KnowledgeBase

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / 'docs'


class GroupRef(BaseModel):
    knowledge_base: KnowledgeBase
    group_id: str
    name: str


class GroupMember(BaseModel):
    """One reading of the group: its page, by work and number, and its own way onto the page (`?judgement=<key>`)."""

    source_id: str
    title: str
    pdf_page: int
    reading_key: str
    parameter_set: str | None = None
    result_said: str  # its class, "no judge", or the judge's word ("ok", "bad"), as its row in the Lab says it
    same_text_as: str | None = None  # the reading whose text it shares and whose verdict holds for it, by its parameter set


class CellMembers(BaseModel):
    cell: str
    count: int
    members: list[GroupMember]


class GroupPage(BaseModel):
    knowledge_base: KnowledgeBase
    group_id: str
    name: str
    description: str | None = None
    created_by: str | None = None
    created_at: str | None = None
    readings: int | None = None  # the member count the export gives
    document: str | None = None  # the document's path in the repository
    document_by: str | None = None  # "its place" where the group was made without naming it
    document_html: str | None = None  # the document as HTML from the core's Markdown parser, HTML in it off
    document_why_not: str | None = None
    cells: list[CellMembers]


class LabelledRow(BaseModel):
    label: str
    value: str


class HostRow(BaseModel):
    id: str
    kind: str | None = None
    rows: list[LabelledRow]


class ModelRow(BaseModel):
    id: str
    vendor: str | None = None
    licence: str | None = None
    rows: list[LabelledRow]


class StageRow(BaseModel):
    stage: str
    model: str | None = None
    what: str | None = None


class ParameterSetRow(BaseModel):
    version: str
    state: str
    model: str | None = None
    host: str | None = None
    runtime: str | None = None
    parameters: list[LabelledRow]
    stages: list[StageRow]
    limits: list[str]
    used_by_cells: list[str]
    run: str | None = None
    decision: str | None = None
    groups: list[GroupRef]  # the groups its cells' readings belong to, each a link to its page


class ModelsView(BaseModel):
    about: str | None = None
    hosts: list[HostRow]
    models: list[ModelRow]
    parameter_sets: list[ParameterSetRow]


def words(key: str) -> str:
    return key.replace('_', ' ')


def said(value: Any) -> str:
    if isinstance(value, dict):
        return ', '.join(f'{words(key)} {said(inner)}' for key, inner in value.items())
    if isinstance(value, list):
        return '; '.join(said(one) for one in value)
    return str(value)


def labelled(entry: dict, skip: tuple[str, ...]) -> list[LabelledRow]:
    """A registry entry's fields as rows, in its own order, a field without a value left out."""
    return [LabelledRow(label=words(key), value=said(value)) for key, value in entry.items()
            if key not in skip and value not in (None, '', [], {})]


def render_document(path: str | None) -> tuple[str | None, str | None]:
    """A group's document as HTML, and why not where it cannot be read: only a Markdown file under `docs/` is read."""
    if not path:
        return None, 'the group names no document'
    file = (ROOT / path).resolve()
    if file.suffix != '.md' or DOCS.resolve() not in file.parents:
        return None, f'{path} is not a document under docs/'
    if not file.is_file():
        return None, f'{path} is not on this machine'
    parser = MarkdownIt('commonmark', {'html': False}).enable('table')
    return parser.render(file.read_text(encoding='utf-8')), None


def cells_of(attempt: dict) -> list[str]:
    """Every cell that produced a reading (line 1's `cells`, its own first), else its one cell."""
    return list(attempt.get('cells') or [attempt.get('cell') or 'no cell'])


def groups_of(store: Any) -> list[dict]:
    return list(store._index().get('groups') or [])


def group_page(store: Any, knowledge_base: str, group_id: str, title_of) -> GroupPage | None:
    """A group's page: what the export says of it, its document, and its members by cell, each with its page."""
    group = next((one for one in groups_of(store) if one.get('group_id') == group_id), None)
    if group is None:
        return None
    by_cell: dict[str, list[GroupMember]] = {}
    for row in store.rows():
        attempts = row.get('attempts') or []
        sets = {one['reading_key']: (one.get('parameter_set') or {}).get('version') for one in attempts}
        for attempt in attempts:
            if group_id not in (attempt.get('groups') or []):
                continue
            judgements = attempt.get('judgements') or []
            latest = judgements[-1] if judgements else None
            if attempt.get('class_now') and attempt['class_now'] != 'ok':
                result = attempt['class_now']
            elif latest is not None:
                # the judge's word as its row says it (32.a): the result that counts
                result = 'ok' if latest.get('outcome') == 'ok' else latest.get('verdict') or latest.get('outcome') or 'judged'
            else:
                result = 'no judge'
            same = attempt.get('same_text_as') or {}
            member = GroupMember(
                source_id=row['source_id'], title=title_of(knowledge_base, row['source_id']), pdf_page=row['pdf_page'],
                reading_key=attempt['reading_key'], parameter_set=(attempt.get('parameter_set') or {}).get('version'),
                result_said='same text' if same and not judgements else result,
                same_text_as=sets.get(same.get('reading_key')) or same.get('cell') if same else None)
            # a reading several cells produced alike stands under each of them (F1)
            for cell in cells_of(attempt):
                by_cell.setdefault(cell, []).append(member)
    html, why_not = render_document(group.get('document'))
    cells = [CellMembers(cell=cell, count=len(members), members=sorted(members, key=lambda one: (one.title, one.pdf_page)))
             for cell, members in sorted(by_cell.items())]
    return GroupPage(knowledge_base=knowledge_base, group_id=group_id, name=group.get('name') or group_id,
                     description=group.get('description'), created_by=group.get('created_by'), created_at=group.get('created_at'),
                     readings=group.get('readings'), document=group.get('document'), document_by=group.get('document_by'),
                     document_html=html, document_why_not=why_not, cells=cells)


def cell_groups(stores: dict[str, Any]) -> dict[str, list[GroupRef]]:
    """Which groups each cell's readings belong to, over every knowledge base served, from the readings themselves."""
    found: dict[str, dict[tuple[str, str], GroupRef]] = {}
    for knowledge_base, store in stores.items():
        names = {one.get('group_id'): one.get('name') or one.get('group_id') for one in groups_of(store)}
        for row in store.rows():
            for attempt in row.get('attempts') or []:
                for group_id in attempt.get('groups') or []:
                    for cell in cells_of(attempt):
                        found.setdefault(cell, {})[(knowledge_base, group_id)] = GroupRef(
                            knowledge_base=knowledge_base, group_id=group_id, name=names.get(group_id) or group_id)
    return {cell: list(refs.values()) for cell, refs in found.items()}


def models_view(stores: dict[str, Any]) -> ModelsView:
    """The registry as the Models tab shows it: hosts, models, and every parameter set with its state, stages, limits,
    cells and decision, each set linked to the groups its cells' readings belong to."""
    registry = parameter_sets.registry()
    by_cell = cell_groups(stores)
    rows = []
    for entry in registry.get('parameter_sets') or []:
        groups: dict[tuple[str, str], GroupRef] = {}
        for cell in entry.get('used_by_cells') or []:
            for ref in by_cell.get(cell, []):
                groups[(ref.knowledge_base, ref.group_id)] = ref
        rows.append(ParameterSetRow(
            version=entry['version'], state=entry.get('state') or 'unknown', model=entry.get('model'), host=entry.get('host'),
            runtime=entry.get('runtime'), parameters=labelled(entry.get('parameters') or {}, ()),
            stages=[StageRow(stage=stage.get('stage') or 'stage', model=stage.get('model'), what=stage.get('what'))
                    for stage in entry.get('stages') or []],
            limits=list(entry.get('limits') or []), used_by_cells=list(entry.get('used_by_cells') or []),
            run=entry.get('run'), decision=entry.get('decision'), groups=list(groups.values())))
    return ModelsView(about=registry.get('about'),
                      hosts=[HostRow(id=host['id'], kind=host.get('kind'), rows=labelled(host, ('id', 'kind')))
                             for host in registry.get('hosts') or []],
                      models=[ModelRow(id=model['id'], vendor=model.get('vendor'), licence=model.get('licence'),
                                       rows=labelled(model, ('id', 'vendor', 'licence'))) for model in registry.get('models') or []],
                      parameter_sets=rows)
