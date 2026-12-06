"""A page's readings and verdicts in one form (issue #18, the operator's design, 27 Nov 2026): three tabs, Readings, Lab and
Verdicts, each with its count. The pattern is always the same: one reading, then any number of verdicts on it, a judge's
or a person's; a reading in the pipeline or in the Lab, the difference one flag (`prototype`, a test reading among them).

- **Readings and Lab, one row per reading:** time · model · cost · version (linked to its prompt) · result · show; a row
  folds open to its verdicts in the same columns: time · model · cost · version · verdict · show, a person's a row too,
  newest first (31.a). Readings holds the judgements that count and the person's verdicts; what was tried beside them, a
  prototype's judgement or a judge asked again, stands in the Lab beneath the same reading's own row, beside the test
  readings (37.a), and the Lab's count counts those trials.
- **A judge's word is the result that counts** (32.a): "ok" where code struck the findings that made the judge say "bad",
  its own word beside it, struck (`overruled`); a finding code struck is said "struck by code", never "void".
- **Verdicts: the verdicts as shown** (decision 26, the operator: earlier ones hidden, since "a whole list can come together
  when real people judge and type in every verdict bit by bit"): only those that apply now to the reading the analysis
  shows, the served reading's, or after a recall the recalled reading's (`Recalled.verdicts`): its standing judgement (its
  latest counting one; a Lab reading's latest, not counted) and the person's verdicts on it not archived by a reset, in time
  order: standing · time · verdict · reason · about · the judgement it answered · person or machine, newest first. A
  person's verdict a later one on the same block replaced is left out (34.a), as it is in focus. A recalled trial has no
  verdicts at all (38.a). A recalled pipeline judgement or reading shows the verdicts as then (29.d): at the moment it was
  judged, or for a reading the moment the next pipeline reading replaced it, nothing later. The rest stays a click away.

Every word and count a row shows is said here, so the view computes nothing; the keys and a reading's own bookkeeping (its
reading key, the reader's attempt, its cell, a judgement's key) stand in a row's hover, never in a column. Built from the
page's own parsed readings and verdicts (`readings.attempts_of`, `PersonVerdict`), read by their fields alone, so this
module needs nothing of `readings` and `readings` can name its model.
"""

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel


class HoverRow(BaseModel):
    label: str
    value: str
    at: str | None = None  # a time the card says in a person's words (its ISO 8601 stamp, as every file keeps it)


class FormRule(BaseModel):
    """A rule a judge proposed for the reader (202.a), read-only beneath its verdict, as `ReaderRuleList` shows it."""

    kind: str
    block: str | None = None
    rule: str | None = None
    block_class: str | None = None
    attribute: str | None = None
    value: str | None = None


Kind = Literal['reading', 'judge', 'person', 'review']


class FormVerdict(BaseModel):
    """One verdict on a reading, in the reading's columns: time · model · cost · version · verdict · show."""

    kind: Literal['judge', 'person']
    # what the row is, in front of it, a word and a glyph (the operator, 27 Nov: indentation alone was hard to tell apart):
    # "judge", "person", or "review" for one given by a session on the operator's delegation
    kind_said: Kind
    time: str | None = None
    model: str  # the judge's model; for a person's, "a person" or "an automated review"
    cost_usd: float | None = None
    version: str | None = None  # the judge's version, linked to its prompt; None for a person's
    version_said: str | None = None  # "counts", "prototype", "asked again", "not counted"; a person's "answers judge/1"
    verdict_said: str  # the result, one word (47.a): "ok", "bad", "accept"
    reason_said: str | None = None  # why: a judge's findings in short ("wrong word, struck by code"), a person's reason
    # the judge's own word where it is not the result that counts, code having struck its findings (32.a): shown struck
    overruled: str | None = None
    state: Literal['ok', 'issue', 'note']  # its look: a verdict that passes, one that finds fault, a note
    standing: bool = False
    recall: str | None = None  # a judge's: the page view's `?judgement=`, to show it on the page
    # where showing it would change nothing on the page, why, in words: its "show" stays in place, greyed (decision 25)
    show_why_not: str | None = None
    block: str | None = None  # a person's on a block: the block it names
    rules: list[FormRule] = []  # a judge's proposed rules for the reader (judge/4), beneath its row
    hover: list[HoverRow] = []


class GroupLink(BaseModel):
    """A Lab group a reading belongs to (52.a), its name the export's, its page the view's `#/<kb>/groups/<id>`."""

    group_id: str
    name: str


class Witness(BaseModel):
    """The glyph witness's word on a local reading's row (the operator's 29.a, 6 Dec), beside the judge's: its state in the
    view's own closed set (`unseen` for the core's "not witnessed" and any state it adds), its words, the blocks it marked,
    each a way to that block on the page, and whether it is why a reading the judge passed is not served."""

    state: Literal['clean', 'marked', 'turned', 'unseen']
    said: str  # "witness clean", "witness marked", "witness: text turned", "not witnessed"; "not served: …" where held back
    blocks: list[str] = []  # the blocks it marked, said after its words, each a link
    not_served: bool = False  # a reading the judge passed that serves nothing for the witness's word alone
    hover: list[HoverRow]


class FormReading(BaseModel):
    """One reading of the page, in the Readings or the Lab tab: time · model · cost · version · result · show."""

    kind_said: Kind = 'reading'
    key: str  # its reading key: the row's name and its hover, never a column
    time: str
    model: str
    cost_usd: float | None = None
    version: str | None = None  # the reader's version ("page/1", "paddleocr-vl/ocr"), linked to its prompt
    result_state: Literal['ok', 'none', 'issue']
    result_said: str  # the result, one word (47.a): "ok", "no judge", "3 issues", "malformed"
    reason_said: str | None = None  # what it adds: "1 finding" beneath an ok; None where there is nothing to add
    shown: bool = False  # the reading the page shows and serves
    # its mark, in the head's word (41.a): "served", where "shown" read wrong while another reading or a judge is recalled
    served_said: str | None = None
    test_reading: bool = False  # a local model's test reading (#17), the Lab's
    promoted_said: str | None = None  # "promoted from the Lab: better", where a person made it the page's reading (#18)
    # where a Lab reading serves the page because the judge passed it (21.b), that in words: "served from the Lab: judge/1
    # passed it", or the reading of the same text it passed; it stands in Readings, and its words keep it a Lab reading
    served_from_lab_said: str | None = None
    witness: Witness | None = None  # the glyph witness's word (29.a), on a reading of a cell that serves when judged
    promotable: bool = False  # a page/1 Lab reading nobody promoted: the one kind the core promotes
    recall: str | None = None  # its own "show": the reading alone on the page, by its key; None for the reading shown
    # where judges beneath it in the same tab show the same reading with their findings (42.a), why its own show is greyed, in
    # words: two or more, to choose among by opening the row (23.a); where exactly one does, its show is that judge's
    # (`show_judge_recall`), so it is never greyed for one way in
    show_why_not: str | None = None
    # the one active judge's show, taken as the reading's own (the operator's 23.a, 6 Dec: "unfolding always costs one more
    # action"): the judge's recall and the word the reading's show says; None where none or more than one judge shows it
    show_judge_recall: str | None = None
    show_judge_said: str | None = None
    verdicts: list[FormVerdict] = []
    hover: list[HoverRow] = []
    # what tells two readings of one model apart (52.a, 53.a): the cell that bought it, the registry's parameter set it was
    # read with (its runtime, stages and limits in its card), the groups it belongs to, and for a text another reading's
    # verdict holds for, that reading by its parameter set
    cell: str | None = None
    cells: list[str] | None = None  # every cell that produced it, its own first, where several did alike (F1)
    parameter_set: str | None = None
    parameter_set_hover: list[HoverRow] | None = None
    groups: list[GroupLink] | None = None
    same_text_as: str | None = None


class AnsweredJudgement(BaseModel):
    """The judgement a person's verdict answered (#17), by its version, model and date; `derived` where the core assigned
    it by time rather than recorded it."""

    version: str | None = None
    model: str | None = None
    stored_at: str | None = None
    derived: bool = False


class VerdictRow(BaseModel):
    """One verdict as shown, in the Verdicts tab: standing · time · verdict · reason · about · judge · person or machine."""

    kind: Literal['judge', 'person']
    kind_said: Kind
    standing: bool
    # "standing"; in focus (29.d) "recalled" for the judgement recalled, "counted then" for the one that counted at that moment
    standing_said: Literal['standing', 'recalled', 'counted then']
    recalled: bool = False  # the judgement the page shows recalled: marked ↺ and framed
    time: str | None = None
    verdict: str  # the short word, a judge's the result that counts: "ok", "bad", "accept", "reject", "note"
    overruled: str | None = None  # the judge's own word where code struck its findings (32.a): shown struck
    state: Literal['ok', 'issue', 'note']
    # the short label (33.a): a person's reason ("false alarm"), a judge's finding ("wrong word, struck by code",
    # "invented, minor") or findings ("2 findings: 1 major, 1 struck by code")
    reason: str | None = None
    about: str  # the blocks a judge's findings name ("b09, b12") or a person's verdict names; "the page" where none
    judge_said: str = '—'  # a person's: the judge it answers, in short ("judge/1"); "—" for a judge's own row
    recall: str | None = None  # a judge's: its `?judgement=`, so the row the page shows can be framed as such (27.a)
    answered: AnsweredJudgement | None = None
    who: Literal['person', 'review', 'machine']
    who_said: str  # "a person", "an automated review", "judge/1 · claude-sonnet-5-5"
    hover: list[HoverRow] = []


class ShownVerdicts(BaseModel):
    """The Verdicts tab's rows (decision 26): the verdicts that apply to the reading the analysis shows, what that reading
    is said in a caption above them, and their count, the tab's; for a recalled trial none, and why (38.a)."""

    # "as shown: the verdicts on the served reading"; in focus "as then: the verdicts on reading 2 on", `said_at` its moment
    said: str
    said_at: str | None = None
    recalled: bool = False  # on a recalled reading: the tab is framed as the analysis is
    count: int | None  # None where no verdict applies (a trial): the tab says "–", greyed
    rows: list[VerdictRow]
    why_not: str | None = None  # why no verdict applies, in the tab's card


class PageForm(BaseModel):
    # the judgement the page shows, the served reading's standing one, by its key: what a person's verdict answers (#17)
    shown_judgement: str | None = None
    readings_count: int
    lab_count: int
    readings: list[FormReading]
    lab: list[FormReading]
    verdicts: ShownVerdicts  # in the standing view: the served reading's


def counted(count: int, word: str, words: str | None = None) -> str:
    return f"{count:,} {word if count == 1 else words or word + 's'}"


def standing_findings(judgement: Any) -> list[Any]:
    return [finding for finding in judgement.findings or [] if not finding.void]


STRUCK = 'struck by code'  # a finding the core voided as naming no difference (146.a), in the view's words (32.a)


def findings_said(judgement: Any) -> str | None:
    """A judgement's findings in a few words: "1 finding: minor", "2 findings: 1 major, 1 minor", "1 finding struck by
    code", "2 findings: 1 major, 1 struck by code"."""
    every = judgement.findings or []
    if not every:
        return None
    standing = standing_findings(judgement)
    if len(every) == 1 and not standing:
        return f'1 finding {STRUCK}'
    severities: dict[str, int] = {}
    for finding in standing:
        severities[finding.severity or 'unrated'] = severities.get(finding.severity or 'unrated', 0) + 1
    struck = len(every) - len(standing)
    parts = [(severity if len(every) == 1 else f'{count} {severity}') for severity, count in severities.items()]
    if struck:
        parts.append(f'{struck} {STRUCK}')
    return f"{counted(len(every), 'finding')}: {', '.join(parts)}"


def finding_reason(judgement: Any) -> str | None:
    """A judge's findings as the Verdicts tab's reason (33.a): one by its kind and its severity, or as struck by code
    ("wrong word, struck by code", "invented, minor"); several as `findings_said` says them; None where it found nothing."""
    every = judgement.findings or []
    if len(every) != 1:
        return findings_said(judgement)
    finding = every[0]
    kind = (finding.kind or 'a finding').replace('_', ' ')
    return f'{kind}, {STRUCK if finding.void else finding.severity or "unrated"}'


def finding_blocks(judgement: Any) -> str:
    """What a judge's findings are about (33.a): the blocks they name ("b09, b12"), the page where one names none;
    "the page" where it found nothing."""
    every = judgement.findings or []
    blocks = sorted({finding.block for finding in every if finding.block})
    if any(not finding.block for finding in every) or not blocks:
        blocks.append('the page')
    return ', '.join(blocks)


def judge_word(judgement: Any) -> tuple[str, str | None]:
    """A judgement's word, the result that counts (32.a): "ok" where its outcome is, else its own verdict; and its own
    word beside it where that differs, code having struck the findings it rested on."""
    own = judgement.verdict or judgement.outcome or 'judged'
    word = 'ok' if judgement.outcome == 'ok' else own
    return word, own if own != word else None


def judge_role(judgement: Any) -> str:
    """A judgement's place in a word, from the core's own fields: the one that counts, a judge asked again, a prototype's, or
    one that does not count (the core sets `counts` false on every judgement of a Lab reading nobody promoted)."""
    if judgement.counts:
        return 'counts'
    if judgement.again:
        return 'asked again'
    return 'prototype' if judgement.version_state == 'prototype' else 'not counted'


def judge_state(judgement: Any) -> Literal['ok', 'issue']:
    """A judgement's look by the outcome that counts: an ok with minor findings is an ok, its findings said beside it."""
    return 'ok' if judgement.outcome == 'ok' else 'issue'


def agent_prompt_said(prompt: Any) -> str | None:
    """A session's agent prompt in a few words: its version, the start of its hash, and how the core tied it where it did."""
    if prompt is None:
        return None
    derived = prompt.derived if isinstance(prompt.derived, str) else ('tied by its transcript' if prompt.derived else None)
    return ' · '.join(part for part in (prompt.version, prompt.sha256[:12] if prompt.sha256 else None, derived) if part) or None


def judge_hover(judgement: Any) -> list[HoverRow]:
    rows = [('judgement key', judgement.judgement_key), ('version state', judgement.version_state),
            ('mode', judgement.mode), ('asked again', str(judgement.again) if judgement.again else None),
            ('outcome', f'{judgement.verdict} → {judgement.outcome}' if judgement.verdict else judgement.outcome),
            ("the judge's own", judgement.judge_outcome if judgement.judge_outcome and judgement.judge_outcome != judgement.outcome
             else None),
            ('findings', findings_said(judgement)),
            ('agent prompt', agent_prompt_said(judgement.agent_prompt))]
    return [HoverRow(label=label, value=value) for label, value in rows if value]


NOTHING_TO_SHOW = 'no difference: this judgement found nothing; use show on its reading'
# 46.a: the standing judgement's moment on the served reading, where nothing came after it, is the page as it stands now
SAME_AS_NOW = 'no difference: this is what the page shows now'


def judge_verdict(judgement: Any) -> FormVerdict:
    """A judge's verdict as its row says it; its "show" is active only where its findings change what the page shows
    (decision 25, the operator: a judgement that found nothing shows its reading alone, which the reading's own row shows).
    A void finding counts: the recall draws it beneath its block, receding (178.a)."""
    word, overruled = judge_word(judgement)
    return FormVerdict(kind='judge', kind_said='judge', time=judgement.stored_at, model=judgement.model or 'a judge', cost_usd=judgement.cost_usd,
                       version=judgement.version, version_said=judge_role(judgement),
                       verdict_said=word, reason_said=finding_reason(judgement), overruled=overruled,
                       state=judge_state(judgement), standing=bool(judgement.standing), recall=judgement.recall,
                       show_why_not=None if judgement.findings else NOTHING_TO_SHOW,
                       rules=[FormRule(kind=rule.kind, block=rule.block, rule=rule.rule, block_class=rule.block_class,
                                       attribute=rule.attribute, value=rule.value) for rule in judgement.reader_rules or []],
                       hover=judge_hover(judgement))


def who_of(person: Any) -> tuple[Literal['person', 'review'], str]:
    return ('person', 'a person') if person.by_a_person else ('review', 'an automated review')


def person_state(person: Any) -> Literal['ok', 'issue', 'note']:
    return {'accept': 'ok', 'reject': 'issue'}.get(person.verdict, 'note')


def person_reason(person: Any) -> str | None:
    return person.reason_short or person.reason


def person_hover(person: Any) -> list[HoverRow]:
    """A person's verdict under the pointer: who gave it and why, and the judge it answers by its model and its moment,
    "assigned by time" where the core tied it so rather than recorded it (36.a)."""
    answered = person.answers
    rows = [HoverRow(label=label, value=value) for label, value in [
        ('given by', person.given_by), ('reason', person.reason_text),
        ('judge assessment', ' — '.join(part for part in (person.judge_assessment_short, person.judge_assessment_text) if part)
         or None),
        ('answers', ' · '.join(part for part in (answered.version, answered.model) if part) or None if answered else None)] if value]
    if answered and answered.stored_at:
        rows.append(HoverRow(label='judged', value=answered.stored_at, at=answered.stored_at))
    rows += [HoverRow(label=label, value=value) for label, value in [
        ('assigned', 'by time, not recorded' if answered and person.answers_derived else None),
        ('judgement key', answered.judgement_key if answered else None),
        ('note', person.note), ('applies', None if person.applies else 'not to the reading shown'),
        ('archived', 'given before the page was reset' if person.archived else None)] if value]
    return rows


def answers_said(person: Any) -> str | None:
    """The judge a person's verdict answers, in short: "judge/1"; None where it answers none."""
    return person.answers.version if person.answers and person.answers.version else None


def person_verdict(person: Any) -> FormVerdict:
    who, said = who_of(person)
    reason = person_reason(person)
    answers = answers_said(person)
    return FormVerdict(kind='person', kind_said=who, time=person.given_at, model=said,
                       version_said=f'answers {answers}' if answers else 'verdict',
                       verdict_said=person.verdict, reason_said=reason, state=person_state(person),
                       standing=bool(person.standing), block=person.block, hover=person_hover(person))


def result_of(attempt: Any, prototype: bool) -> tuple[Literal['ok', 'none', 'issue'], str, str | None]:
    """What the reading came to, in a word (47.a): its class where its format failed, "no judge" where none judged it, else
    the standing judgement's (on a Lab reading the latest one's): "ok", or how many of its findings stand; and beside it,
    as its reason, how many findings stand beneath an ok, else nothing."""
    if attempt.class_now and attempt.class_now != 'ok':
        return 'issue', attempt.class_now, None
    judgements = list(attempt.judgements or [])
    if not judgements:
        return 'none', 'no judge', None
    standing = [judgement for judgement in judgements if judgement.standing]
    counting = [judgement for judgement in judgements if judgement.counts]
    latest = sorted(standing or counting or (judgements if prototype else []), key=lambda one: one.stored_at or '')
    if not latest:
        return 'none', 'no judge', None
    judgement = latest[-1]
    issues = len(standing_findings(judgement))
    if judgement.outcome == 'ok':  # by the outcome that counts; minor findings under an ok are said beside it
        return 'ok', 'ok', counted(issues, 'finding') if issues else None
    return 'issue', counted(issues, 'issue') if issues else (judgement.outcome or judgement.verdict or 'judged'), None


def reading_hover(attempt: Any, chosen: Any = None) -> list[HoverRow]:
    rows = [('reading key', attempt.reading_key), ("the reader's attempt", str(attempt.attempt)), ('cell', attempt.cell),
            ('purpose', attempt.purpose), ('mode', attempt.mode), ('class', attempt.class_now),
            ('re-read of', attempt.retry_of),
            ('deviation', attempt.deviation), ('why', ' · '.join(attempt.check.reasons) if attempt.check and attempt.check.reasons else None),
            ('format check', ' · '.join(attempt.format_errors) if attempt.format_errors else None),
            ('agent prompt', agent_prompt_said(getattr(attempt, 'agent_prompt', None))),
            ('chosen', f'by run {chosen.run_id}: {chosen.why}' if chosen is not None and attempt.shown else None)]
    return [HoverRow(label=label, value=value) for label, value in rows if value]


def promoted_said(attempt: Any) -> str | None:
    promoted = getattr(attempt, 'promoted', None)
    if promoted is None:
        return None
    return 'promoted from the Lab' + (f': {promoted.reason_short or promoted.reason}' if promoted.reason_short or promoted.reason else '')


def served_from_lab_said(attempt: Any, by_key: dict[str, Any] | None = None) -> str | None:
    """A Lab reading serving the page because the judge passed it (21.b), in words: "served from the Lab: judge/1 passed
    it"; where the judge passed a reading of the same text, byte for byte, that reading by its number ("judge/1 passed
    reading 1, the same text"); None for any other reading."""
    served = getattr(attempt, 'served_from_lab', None)
    if served is None:
        return None
    judge = served.judge or 'the judge'
    if not served.same_text_as:
        return f'served from the Lab: {judge} passed it'
    twin = (by_key or {}).get(served.same_text_as)
    return f"served from the Lab: {judge} passed {f'reading {twin.number}' if twin is not None else 'a reading'}, the same text"


# where a local reading the judge passed serves (29.a): the witness saw it clean, or could not see a page turned sideways
SERVES_WHEN_SEEN = ('clean', 'turned')
WITNESS_WORDS = {'clean': 'witness clean', 'marked': 'witness marked', 'turned': 'witness: text turned', 'unseen': 'not witnessed'}


def held_back(attempt: Any, attempts: list[Any]) -> bool:
    """Whether a local reading the judge passed serves nothing for the witness's word alone (29.a): its witness's state is
    neither clean nor turned, no reading serves the page, it is the latest valid reading of its cell on the page (the one
    the core would serve), and its judge passed it."""
    seen = getattr(attempt, 'glyph_witness', None)
    if seen is None or seen.state in SERVES_WHEN_SEEN or attempt.shown or getattr(attempt, 'served_from_lab', None) is not None:
        return False
    if any(one.shown for one in attempts):
        return False
    valid = [one for one in attempts if one.cell == attempt.cell and (one.class_now or 'ok') == 'ok']
    if not valid or max(valid, key=lambda one: one.stored_at or '') is not attempt:
        return False
    return result_of(attempt, True)[0] == 'ok'


def witness_of(attempt: Any, attempts: list[Any]) -> Witness | None:
    """The glyph witness's word on a reading's row (29.a); None on a reading it did not witness."""
    seen = getattr(attempt, 'glyph_witness', None)
    if seen is None:
        return None
    state = seen.state if seen.state in ('clean', 'marked', 'turned') else 'unseen'
    said = WITNESS_WORDS[state] if state != 'unseen' or seen.state == 'not witnessed' else f'witness: {seen.state}'
    blocked = held_back(attempt, attempts)
    rows = [('state', seen.state), ('marked', ', '.join(seen.marked) if seen.marked else None),
            ('served', 'no: its judge passed it, but a local reading serves only where the witness saw it clean or turned'
             if blocked else None)]
    return Witness(state=state, said=f'not served: {said}' if blocked else said, blocks=list(seen.marked) if state == 'marked' else [],
                   not_served=blocked, hover=[HoverRow(label=label, value=value) for label, value in rows if value])


def set_hover(reference: Any, entry: dict | None) -> list[HoverRow]:
    """A parameter set in a card (53.a): its state, model, host and runtime, each stage with its model and what it does,
    its limits, and how the core named it where it derived it; the registry's words."""
    rows = [HoverRow(label='version', value=reference.version)]
    named = [HoverRow(label='named', value=reference.derived)] if getattr(reference, 'derived', None) else []
    if entry is None:
        return [*rows, HoverRow(label='registry', value='not in the registry on this machine'), *named]
    rows += [HoverRow(label=label, value=str(value)) for label, value in (
        ('state', entry.get('state')), ('model', entry.get('model')), ('host', entry.get('host')), ('runtime', entry.get('runtime')))
        if value]
    rows += [HoverRow(label=f"stage: {stage.get('stage') or 'stage'}",
                      value=' · '.join(part for part in (stage.get('model') or 'code', stage.get('what')) if part))
             for stage in entry.get('stages') or []]
    rows += [HoverRow(label='limit', value=limit) for limit in entry.get('limits') or []]
    return [*rows, *named]


def reading_row(attempt: Any, people: list[Any], chosen: Any = None, trials: bool = False, lab: dict | None = None,
                by_key: dict[str, Any] | None = None) -> FormReading:
    """A reading's row and its verdicts, newest first (31.a): a pipeline reading's judgements that count and the person's
    verdicts in Readings; in the Lab its trials alone (`trials`, 37.a); a Lab reading's every judgement and verdict."""
    prototype = bool(attempt.prototype)
    state, said, why = result_of(attempt, prototype)
    # a text another reading's verdict holds for, never a verdict of its own: said as that reading's, by its parameter set
    same = getattr(attempt, 'same_text_as', None)
    other = (by_key or {}).get(same.reading_key) if same is not None else None
    named = None
    if same is not None and not attempt.judgements:
        named = (other.parameter_set.version if other is not None and getattr(other, 'parameter_set', None) else None) or same.cell
        word = result_of(other, bool(other.prototype))[1] if other is not None else None
        state, said, why = 'none', 'same text', f'judged as {named}' + (f': {word}' if word else '')
    judgements = attempt.judgements or []
    if trials:
        judgements = [judgement for judgement in judgements if not judgement.counts]
    elif not in_lab(attempt):
        judgements = [judgement for judgement in judgements if judgement.counts]
    verdicts = [judge_verdict(judgement) for judgement in judgements]
    if not trials:
        verdicts += [person_verdict(person) for person in people if person.reading_key == attempt.reading_key]
    verdicts.sort(key=lambda one: moment(one.time) or EARLIEST, reverse=True)
    if attempt.shown and not trials:
        standing = next((judgement for judgement in judgements if judgement.standing), None)
        if standing is not None and not changed_since(people, attempt.reading_key, moment(standing.stored_at)):
            for verdict in verdicts:
                if verdict.kind == 'judge' and verdict.recall == standing.recall and verdict.show_why_not is None:
                    verdict.show_why_not = SAME_AS_NOW
    return FormReading(key=attempt.reading_key, time=attempt.stored_at, model=attempt.model, cost_usd=attempt.cost_usd,
                       version=attempt.reader_version, result_state=state, result_said=said, reason_said=why, shown=bool(attempt.shown),
                       test_reading=bool(getattr(attempt, 'test_reading', False)),
                       promoted_said=promoted_said(attempt),
                       served_from_lab_said=served_from_lab_said(attempt, by_key),
                       witness=witness_of(attempt, list((by_key or {}).values())),
                       promotable=in_lab(attempt) and attempt.reader_version == 'page/1',
                       recall=None if attempt.shown else attempt.reading_key,
                       served_said='served' if attempt.shown else None,
                       cell=getattr(attempt, 'cell', None),
                       cells=getattr(attempt, 'cells', None) or None,
                       parameter_set=reference.version if (reference := getattr(attempt, 'parameter_set', None)) else None,
                       parameter_set_hover=set_hover(reference, (lab or {}).get('sets', {}).get(reference.version)) if reference else None,
                       groups=[GroupLink(group_id=group, name=(lab or {}).get('groups', {}).get(group) or group)
                               for group in getattr(attempt, 'groups', None) or []] or None,
                       same_text_as=named,
                       show_why_not=reading_why_not(verdicts) if not attempt.shown else None,
                       show_judge_recall=(only.recall if (only := judge_shown(verdicts)) else None) if not attempt.shown else None,
                       show_judge_said='show judge' if not attempt.shown and judge_shown(verdicts) else None,
                       verdicts=verdicts,
                       hover=reading_hover(attempt, chosen))


def changed_since(people: list[Any], reading_key: str, then: datetime | None) -> bool:
    """Whether a reading's verdicts by people changed after a moment (46.a): one given later, a correction among them, or
    one archived by a reset later; where none did, the page as then (29.d, 39.a) is the page as now."""
    if then is None:
        return True
    mine = [person for person in people if person.reading_key == reading_key]
    return any((moment(person.given_at) or EARLIEST) > then
               or (person.archived and (moment(getattr(person, 'archived_at', None)) or EARLIEST) > then) for person in mine)


def active_judges(verdicts: list[FormVerdict]) -> list[FormVerdict]:
    """The judges beneath a reading whose show is active: each shows the same reading with its findings (42.a)."""
    return [verdict for verdict in verdicts if verdict.kind == 'judge' and verdict.recall and not verdict.show_why_not]


def judge_shown(verdicts: list[FormVerdict]) -> FormVerdict | None:
    """The one judge whose show the reading's own show takes (23.a): exactly one active judge beneath it, else None."""
    active = active_judges(verdicts)
    return active[0] if len(active) == 1 else None


def reading_why_not(verdicts: list[FormVerdict]) -> str | None:
    """Why a reading's own show is greyed (42.a, 23.a): two or more judges beneath it whose shows are active, each with its
    findings on the same reading, to choose among by opening the row; None where one does, whose show the reading's takes
    (`judge_shown`), or none does, so the judges' shows are the greyed ones (decision 25) and never both."""
    active = active_judges(verdicts)
    return f'{len(active)} judges show it with their findings: open the row to choose one' if len(active) > 1 else None


def in_lab(attempt: Any) -> bool:
    """A Lab reading that is not the page's: a prototype's or a test reading, neither promoted by a person (#18) nor serving
    the page because the judge passed it (21.b)."""
    return (bool(attempt.prototype) and not getattr(attempt, 'promoted', None)
            and getattr(attempt, 'served_from_lab', None) is None)


EARLIEST = datetime.min.replace(tzinfo=timezone.utc)
TRIAL = 'a trial in the Lab: no verdict applies to it; a person judges only what counts'


def moment(text: str | None) -> datetime | None:
    """An ISO 8601 stamp as a moment, a date alone or a stamp without its zone taken as UTC; None where there is none."""
    if not text:
        return None
    try:
        at = datetime.fromisoformat(text)
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def superseded_at(attempts: list[Any], attempt: Any) -> datetime | None:
    """When a pipeline reading was replaced (29.d): the moment the next pipeline reading was read; None for the latest."""
    own = moment(attempt.stored_at)
    later = sorted(at for at in (moment(one.stored_at) for one in attempts if not in_lab(one) and one is not attempt)
                   if at and own and at > own)
    return later[0] if later else None


def then_of(attempts: list[Any], attempt: Any, judgement: Any = None) -> datetime | None:
    """The moment a recall shows (29.d, 39.a): a judgement's own, a reading's until the next pipeline reading replaced
    it; None for now."""
    return moment(judgement.stored_at) if judgement is not None else superseded_at(attempts, attempt)


def at_then(people: list[Any], then: datetime | None) -> list[Any]:
    """The person's verdicts as they stood at a moment (29.d, 39.a): given by then, and not archived by a reset by then;
    every one not archived where the moment is now."""
    if then is None:
        return [person for person in people if not person.archived]
    return [person for person in people if (moment(person.given_at) or EARLIEST) <= then
            and not (person.archived and (moment(getattr(person, 'archived_at', None)) or EARLIEST) <= then)]


def latest_per_block(people: list[Any]) -> list[Any]:
    """Of a reading's verdicts, the latest per block, or per page where the block is none: the ones that stand (#17)."""
    ordered = sorted(enumerate(people), key=lambda one: (moment(one[1].given_at) or EARLIEST, one[0]))
    latest = {person.block: person for _, person in ordered}
    return [person for _, person in ordered if latest[person.block] is person]


def judgement_standing_for(attempt: Any) -> Any:
    """The judgement that stands for a reading (decision 26): the core's standing one on the served reading, else its
    latest counting one; on a Lab reading, whose judgements never count, its latest. None where none judged it."""
    judgements = sorted(attempt.judgements or [], key=lambda one: one.stored_at or '')
    if in_lab(attempt):
        return judgements[-1] if judgements else None
    standing = [judgement for judgement in judgements if judgement.standing]
    counting = [judgement for judgement in judgements if judgement.counts]
    return (standing or counting or [None])[-1]


def judge_row(attempt: Any, judgement: Any, standing_said: Literal['standing', 'recalled', 'counted then'] = 'standing') -> VerdictRow:
    said = findings_said(judgement)
    word, overruled = judge_word(judgement)
    return VerdictRow(kind='judge', kind_said='judge', standing=True, standing_said=standing_said,
                      recalled=standing_said == 'recalled', time=judgement.stored_at, verdict=word, overruled=overruled,
                      state=judge_state(judgement), reason=finding_reason(judgement), about=finding_blocks(judgement),
                      recall=judgement.recall, who='machine',
                      who_said=' · '.join(part for part in (judgement.version, judgement.model) if part) or 'a judge',
                      hover=[HoverRow(label='reading key', value=attempt.reading_key), *judge_hover(judgement),
                             *([HoverRow(label='all findings', value=said)] if said else [])])


def person_row(person: Any) -> VerdictRow:
    who, said = who_of(person)
    answered = person.answers
    return VerdictRow(kind='person', kind_said=who, standing=True, standing_said='standing',
                      time=person.given_at, verdict=person.verdict, state=person_state(person), reason=person_reason(person),
                      about=person.block or 'the page', judge_said=answers_said(person) or '—',
                      answered=AnsweredJudgement(version=answered.version, model=answered.model, stored_at=answered.stored_at,
                                                 derived=bool(person.answers_derived)) if answered else None,
                      who=who, who_said=said, hover=person_hover(person))


def shown_verdicts(attempts: list[Any], people: list[Any], reading_key: str | None, number: int | None = None,
                   judgement: Any = None) -> ShownVerdicts:
    """The verdicts as shown (decision 26), newest first (31.a). On the served reading (no `number`): the judgement that
    stands for it and the person's verdicts on it that stand now (a replaced one left out, 34.a). On a recalled trial, a
    Lab reading or a judgement that does not count: none, and why (38.a). On a recalled pipeline judgement or reading, the
    verdicts as then (29.d): the judgement recalled, the one that counted at that moment where another, and the person's
    verdicts given by then and not archived by then, the latest per block."""
    attempt = next((one for one in attempts if one.reading_key == reading_key), None)
    if attempt is None:
        return ShownVerdicts(said='as shown: no reading is served, so no verdict applies', count=0, rows=[])
    mine = [person for person in people if person.reading_key in (reading_key, None)]
    if number is None:
        standing = judgement_standing_for(attempt)
        rows = [judge_row(attempt, standing)] if standing is not None else []
        rows += [person_row(person) for person in mine if person.applies and not person.archived and person.standing]
        said, said_at = 'as shown: the verdicts on the served reading', None
        # a served reading never judged whose text another reading's verdict holds for (21.b's twin): where that verdict stands
        same = getattr(attempt, 'same_text_as', None)
        twin = next((one for one in attempts if same is not None and one.reading_key == same.reading_key), None)
        if not rows and twin is not None:
            return ShownVerdicts(said=said, count=0, rows=[], why_not=f'its verdict stands on reading {twin.number}, the same text')
    elif in_lab(attempt) or (judgement is not None and not judgement.counts):
        return ShownVerdicts(said='in the Lab: no verdict applies', recalled=True, count=None, rows=[], why_not=TRIAL)
    else:
        then = then_of(attempts, attempt, judgement)
        counting = sorted((one for one in attempt.judgements or [] if one.counts
                           and (then is None or (moment(one.stored_at) or EARLIEST) <= then)),
                          key=lambda one: moment(one.stored_at) or EARLIEST)
        rows = [judge_row(attempt, judgement, 'recalled')] if judgement is not None else []
        if counting and (judgement is None or counting[-1].recall != judgement.recall):
            rows.append(judge_row(attempt, counting[-1], 'counted then'))
        rows += [person_row(person) for person in latest_per_block(at_then(mine, then))]
        said = (f'as then: the verdicts on reading {number} on' if then is not None
                else f'as shown: the verdicts on reading {number} (recalled)')
        said_at = then.isoformat() if then is not None else None
    rows.sort(key=lambda one: moment(one.time) or EARLIEST, reverse=True)
    return ShownVerdicts(said=said, said_at=said_at, recalled=number is not None, count=len(rows), rows=rows)


def form_of(attempts: list[Any] | None, people: list[Any], chosen: Any = None, context: dict | None = None) -> PageForm | None:
    """A read page's form: its pipeline readings (the one shown first, the earlier ones newest first), the Lab (its test
    readings and the trials on pipeline readings, newest first, counted by its trials) and the verdicts on the served
    reading as shown; None for a page no reader has read."""
    if attempts is None:
        return None
    # the page's readings: the pipeline's, a promoted one (#18) and a Lab reading serving the page (21.b); the rest is the Lab
    pipeline = [attempt for attempt in attempts if not in_lab(attempt)]
    pipeline = [*[attempt for attempt in pipeline if attempt.shown], *reversed([attempt for attempt in pipeline if not attempt.shown])]
    lab = sorted((attempt for attempt in attempts if in_lab(attempt)), key=lambda one: one.stored_at or '', reverse=True)
    by_key = {attempt.reading_key: attempt for attempt in attempts}
    readings = [reading_row(attempt, people, chosen, lab=context, by_key=by_key) for attempt in pipeline]
    # the Lab (37.a): the test readings, and beside them each pipeline reading's own row holding what was tried on it
    tried = [(attempt, reading_row(attempt, people, lab=context, by_key=by_key)) for attempt in lab]
    tried += [(attempt, reading_row(attempt, people, chosen, trials=True, lab=context, by_key=by_key)) for attempt in pipeline
              if any(not judgement.counts for judgement in attempt.judgements or [])]
    trials = len(lab) + sum(1 for attempt in pipeline for judgement in attempt.judgements or [] if not judgement.counts)

    def latest(row: FormReading) -> datetime:
        return max([moment(row.time) or EARLIEST, *(moment(verdict.time) or EARLIEST for verdict in row.verdicts)])

    served = next((attempt for attempt in attempts if attempt.shown), None)
    standing = [judgement for judgement in (served.judgements or [] if served else []) if judgement.standing]
    return PageForm(shown_judgement=standing[-1].judgement_key if standing else None,
                    readings_count=len(readings), lab_count=trials, readings=readings,
                    lab=sorted((row for _, row in tried), key=latest, reverse=True),
                    verdicts=shown_verdicts(attempts, people, served.reading_key if served else None))
