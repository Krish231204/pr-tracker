"""Find out what a repository asks of contributors."""

import re
from typing import Any

# What to look for in the text, most important first. A sentence is shown under the first topic that fits.
TOPICS = {
    'limit': r'(at most|no more than|limit(ed)? (of|to)|maximum).{0,60}\bpull requests?\b',
    'ai': r'\b(AI|LLMs?|Copilot|ChatGPT|Claude)\b.{0,120}\b(draft|write|wrote|generated|assist|tools?|disclos|co-author)'
          r'|\b(generated|written|assisted) (by|with) (an? )?(AI|LLM)',
    'issue': r'\b(open|create|file|raise|start|discuss|reference|link)\b.{0,60}\b(issue|discussion)s?\b.{0,80}\b(first|before)\b'
             r'|\breferences? any related issues?\b|\bbefore\b.{0,60}\b(open|create|start)\w*\b.{0,30}\b(issue|discussion)\b',
    'security': r'\b(do(es)? not|don.t|never)\b.{0,60}\b(public issue|security issue|vulnerabilit)',
    'agreement': r'\bCLA\b|contributor license agreement|\bDCO\b|\bsign(ed)?-?off\b',
    'changelog': r'\b(add|include|update|write)\b.{0,40}\b(changelog|changeset|release notes?|news (entry|fragment))\b',
    'tests': r'\b(includes?|adds?|write|must|should|requires?)\b.{0,40}\btests?\b',
    'format': r'\b(run|use|format)\b.{0,40}\b(pre-commit|ruff|black|prettier|eslint|linters?)\b',
}
PER_TOPIC = {'ai': 2, 'issue': 2}  # one sentence is enough for the others
LONGEST = 280
SHORT_GUIDE = 1500

# GitHub refuses more open pull requests than this from people without write access. The API does not
# tell the number, so these were found by contributing. Drafts don't count.
OPEN_LIMITS = {'prefecthq/prefect': 2, 'zauberzeug/nicegui': 3}


def clean(text: str) -> str:
    """Turn a piece of Markdown into plain text."""
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', text)
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    parts = text.split('`')  # every second part is code, where "<name>" is not a tag
    parts[::2] = [re.sub(r'</?[a-zA-Z][^>]*>|[*\\]', '', part) for part in parts[::2]]
    return re.sub(r'\s+', ' ', ''.join(parts)).strip()


def find_checklist(template: str) -> list[str]:
    """Return the boxes to tick in a pull request template."""
    visible = re.sub(r'<!--.*?-->', '', template, flags=re.DOTALL)
    return [item for line in re.findall(r'^[-*] \[[ xX]\] (.+)$', visible, flags=re.MULTILINE) if (item := clean(line))]


def _sentences(text: str) -> list[str]:
    text = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
    text = re.sub(r'<!--|-->', '\n', text)  # templates often hide their rules in comments
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith('#') or re.match(r'\s*[-*] \[[ xX]\]', line):
            continue  # headings say nothing, and boxes to tick are shown on their own
        lines.append(clean(re.sub(r'^[\s>]*([-*]|\d+\.)?\s+', '', line)))
    paragraphs = re.split(r'\n{2,}', '\n'.join(lines))
    return [sentence.strip() for paragraph in paragraphs for line in paragraph.splitlines()
            for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z])', line) if len(sentence) > 20]


def find_rules(guide: str, template: str) -> list[dict[str, str]]:
    """Return the sentences that tell a contributor what to do, with their topic and where they are written."""
    found: dict[str, list[dict[str, str]]] = {topic: [] for topic in TOPICS}
    seen = set()
    for source, text in (('template', template), ('guide', guide)):
        for sentence in _sentences(text):
            if sentence in seen or len(sentence) > LONGEST:
                continue
            seen.add(sentence)
            for topic, pattern in TOPICS.items():
                if re.search(pattern, sentence, flags=0 if topic in {'ai', 'agreement'} else re.IGNORECASE):
                    if len(found[topic]) < PER_TOPIC.get(topic, 1):
                        found[topic].append({'topic': topic, 'text': sentence.rstrip(':'), 'source': source})
                    break
    return [rule for rules in found.values() for rule in rules]


def find_links(guide: str) -> list[dict[str, str]]:
    """Return the links in a guide that is so short that it only points somewhere else."""
    if len(guide) > SHORT_GUIDE:
        return []
    return [{'text': clean(text), 'url': url} for text, url in re.findall(r'\[([^\]]+)\]\((https://[^)\s]+)\)', guide)]


def pick_template(templates: list[dict[str, Any]] | None) -> str:
    """Return the text of the default pull request template."""
    return next((template['body'] for template in templates or [] if template['body']), '')
