"""A follow-up about the earlier answer is answered without the course tools
(agent/context/retrieval.py, ResearchRunner about_conversation)."""
import json

import pytest

from backend.app.agent.context.retrieval import (
    ASK_TOKENS, about_conversation, ask_messages, last_answer, parse_reply,
)
from backend.app.agent.model import ModelReply
from backend.app.agent.runner import ABOUT_CONVERSATION_TURN, COURSE_TOOLS, ResearchRunner
from backend.app.agent.tools import code as ct
from backend.app.agent.tools.course import CourseTools
from backend.tests.test_course_tools import ViewFixture
from backend.tests.test_runner import Script

HISTORY = [{'role': 'user', 'content': 'Définition de la convolution ?'},
           {'role': 'assistant', 'content': 'La convolution est donnée par la formule (11) [E4].'}]


def test_the_reply_is_conversation_only_when_it_says_so():
    assert parse_reply('CONVERSATION') and parse_reply(' conversation.') and parse_reply('**CONVERSATION**')
    assert not parse_reply('COURSE') and not parse_reply('') and not parse_reply('I think CONVERSATION')


def test_the_call_sees_the_last_answer_and_the_question():
    assert last_answer(HISTORY) == HISTORY[1]['content'] and last_answer([HISTORY[0]]) == ''
    messages = ask_messages('Comment tu sais ça ?', 'x' * 5000)
    assert 'CONVERSATION or COURSE' in messages[0]['content']
    # A usual answer is read whole: the statement asked about may stand anywhere.
    assert messages[1]['content'].endswith('Comment tu sais ça ?') and 'x' * 5000 in messages[1]['content']
    assert ' […] ' in ask_messages('Comment tu sais ça ?', 'x' * 20000)[1]['content']


@pytest.mark.asyncio
async def test_no_call_without_an_earlier_answer():
    async def model(*_, **__):
        raise AssertionError('no call')
    assert await about_conversation(model, 'Bonjour', None) is False
    assert await about_conversation(model, 'Bonjour', [HISTORY[0]]) is False


@pytest.mark.asyncio
async def test_the_call_is_small_and_billed_as_the_gate():
    seen = []

    async def model(messages, max_output, timeout, *, purpose=''):
        seen.append((max_output, purpose))
        return ModelReply('CONVERSATION', [], 'flash-next', 30, 1)
    assert await about_conversation(model, 'Comment tu sais ça ?', HISTORY) is True
    assert seen == [(ASK_TOKENS, 'retrieval_gate')]


@pytest.mark.asyncio
async def test_a_question_about_the_answer_gets_no_course_tools_and_no_check():
    model = Script('Cette formule vient de la page citée ; le reste est une connaissance générale.')
    result = await ResearchRunner(CourseTools(ViewFixture()), model).run(
        'Comment tu sais ça ?', history=HISTORY, about_conversation=True)
    assert model.with_tools == [False] and model.purposes == ['answer']
    assert model.seen[0][-1]['content'].startswith(ABOUT_CONVERSATION_TURN)
    assert result.stop_reason == 'finished' and 'connaissance générale' in result.answer


@pytest.mark.asyncio
async def test_python_stays_when_the_student_turned_it_on():
    offered = []

    async def model(messages, max_output, timeout, *, tools=None, tool_choice=None, purpose='', **_):
        offered.append([t['function']['name'] for t in tools or []])
        return ModelReply('Plus simplement : on fait glisser un filtre sur l\'image.', [], 'flash-next', 100, 10)
    tools = ct.CodeTools('user', None)
    result = await ResearchRunner(CourseTools(ViewFixture()), model, code_tools=tools).run(
        'Tu peux expliquer plus simplement ?', history=HISTORY, about_conversation=True)
    assert offered == [['execute_code']]
    assert not {t['function']['name'] for t in COURSE_TOOLS} & set(offered[0])
    assert result.stop_reason == 'finished'
