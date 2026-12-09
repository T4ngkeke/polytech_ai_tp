"""Whether a follow-up needs the course: one small model call before the run.

A question about the assistant's own earlier answer ("how do you know
that?", "say it more simply") is answered from the conversation. With the
course tools offered, the model searched the course again anyway: on dev
(2026-11-30, the 81-page course) the PI's follow-up "comment tu sais qu'il
existe une convolution continue ?" took about 22 tool calls and 60 s, though
the answer was that the statement was general knowledge. The prompt alone
did not stop it: the question can also be read as "is it in the course?".

So, as retrieval gating does in conversational RAG (RAGate, arXiv
2407.21712; TA-ARE, arXiv 2402.16457), a small call that sees only the last
answer and the student's message decides first. CONVERSATION: the run gets
no course tools (agent/runner.py, about_conversation). COURSE, an unclear
reply or a failed call: the run is as before. Only a question with an
earlier answer is asked about.
"""

from __future__ import annotations

ASK_PROMPT = (
    "You decide whether a course assistant must look in the course files before answering the "
    "student's last message. Reply with one word: CONVERSATION or COURSE.\n"
    "- CONVERSATION: the course files are NOT needed to answer the message: it is about the "
    "assistant's previous answer (a doubt, objection, or how the assistant knows a statement "
    "that was NOT claimed to be in the course, e.g. when the message says the assistant only "
    "has the course), what a word or sentence of the answer means, a request to rephrase, "
    "simplify, shorten, translate, compute/plot with Python or search the web using what is "
    "already in the conversation (Python and web tools remain available in CONVERSATION), "
    "thanks or a greeting.\n"
    "- COURSE: the course files ARE needed: a new course notion or question, a request for the "
    "page or place in the course, a request to look up or verify whether a specific term, "
    "option, parameter, formula or statement actually appears in the course/TP files (even if "
    "it also asks how the assistant knows it), a question about a specific function or bug in "
    "the course material, an exercise, or an answer accepting the assistant's offer to cover "
    "another course topic.")
# The whole answer as a rule (answers are mostly under 5000 characters): a
# statement the student asks about may stand anywhere in it.
ANSWER_HEAD, ANSWER_TAIL = 8000, 2000
QUESTION_CHARS = 1500
ASK_TOKENS = 4
ASK_SECONDS = 15


def _clip(text: str, head: int, tail: int = 0) -> str:
    text = (text or '').strip()
    if len(text) <= head + tail:
        return text
    return text[:head] + ' […] ' + (text[-tail:] if tail else '')


def last_answer(history: list[dict] | None) -> str:
    """The assistant's last answer in the history; '' when there is none."""
    for message in reversed(history or []):
        if message.get('role') == 'assistant' and isinstance(message.get('content'), str):
            return message['content']
    return ''


def ask_messages(question: str, answer: str) -> list[dict]:
    lines = ["Assistant's previous answer:", _clip(answer, ANSWER_HEAD, ANSWER_TAIL), '',
             "Student's last message:", _clip(question, QUESTION_CHARS)]
    return [{'role': 'system', 'content': ASK_PROMPT}, {'role': 'user', 'content': '\n'.join(lines)}]


def parse_reply(reply: str) -> bool:
    """True when the reply says CONVERSATION; anything else means the course."""
    word = (reply or '').strip().strip(' .*_`"\'').upper()
    return word.startswith('CONVERSATION')


async def about_conversation(model, question: str, history: list[dict] | None) -> bool:
    """Whether the question is answered from the conversation, without the
    course. False without an earlier answer. model: a ResearchModel-like
    call; errors are raised to the caller."""
    answer = last_answer(history)
    if not answer.strip():
        return False
    reply = await model(ask_messages(question, answer), ASK_TOKENS, ASK_SECONDS, purpose='retrieval_gate')
    return parse_reply(reply.content)
