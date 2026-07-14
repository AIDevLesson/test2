"""Conservative, bounded anti-fabrication checks for structured drafts."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from patentpilot.domain.drafts import DraftBlock, DraftBundle, TechnicalAssertion
from patentpilot.domain.enums import (
    AssertionKind,
    DraftSection,
    PerformanceMetric,
    ProvenanceStatus,
)
from patentpilot.domain.findings import ValidationFinding, blocking_finding
from patentpilot.domain.inputs import InputSnapshot, PerformanceDatum
from patentpilot.domain.provenance import InputFieldReference, Provenance

MAX_CANDIDATES_PER_BLOCK = 200
MAX_SOURCE_TEXT_FOR_VALIDATION = 500_000
MAX_SOURCE_CLAUSES_FOR_VALIDATION = 5_000
MAX_QUANTITATIVE_SUPPORT_OPERATIONS_PER_BLOCK = 10_000
MAX_RAW_PERFORMANCE_REFERENCE_SCANS_PER_BUNDLE = 20_000
_REQUIRED_SECTION_INPUTS: dict[DraftSection, str | None] = {
    DraftSection.INVENTION_TITLE: None,
    DraftSection.TECHNICAL_FIELD: "technical_field",
    DraftSection.PROBLEM: "problem",
    DraftSection.SOLUTION: "solution",
}
_DASH_TRANSLATION = str.maketrans(
    {character: "-" for character in "\u2010\u2011\u2012\u2013\u2014\u2212"}
)

_COUNTRY_IDENTIFIER = re.compile(
    r"""
    (?<![A-Z0-9])
    (?:
      KR\s*(?:10|20|30)[- ]?(?:\d{4}[- ]?\d{6,7}|\d{6,7})(?:\s*[A-Z]\d?)?
     |WO\s*\d{4}[/\-]\d{4,6}(?:\s*[A-Z]\d?)?
     |PCT[/\-][A-Z]{2}\d{4}[/\-]\d{4,7}
     |US\s*(?:\d{4}[/\-]\d{6,8}|\d{7,11}|\d{1,3}(?:,\d{3}){2,})(?:\s*[A-Z]\d?)?
     |EP\s*\d{7,9}(?:\s*[A-Z]\d?)?
     |JP\s*(?:\d{4}[- ]\d{5,7}|\d{7,10})(?:\s*[A-Z]\d?)?
     |CN\s*\d{8,13}(?:\s*[A-Z]\d?)?
    )
    (?![A-Z0-9])
    """,
    re.IGNORECASE | re.VERBOSE,
)

_KOREAN_LABELED_IDENTIFIER = re.compile(
    r"(?:공개\s*특허(?:\s*공보)?|등록\s*특허(?:\s*공보)?|특허\s*공보|"
    r"특허|출원|공개|등록)\s*(?:번호)?\s*제?\s*"
    r"(?P<number>(?:10|20|30)[- ]?(?:\d{4}[- ]?\d{6,7}|\d{6,7}))\s*호?",
    re.IGNORECASE,
)

_PERFORMED_STEMS = (
    r"실시|수행|합성|제조|제작|측정|평가|확인|입증|검증|관찰|분석|정제|수득|분리|증착"
)
_PERFORMED_WORK = re.compile(
    rf"(?:(?:{_PERFORMED_STEMS})(?:하였(?:다|으며|고|음)|했(?:다|으며|고|음)|함|"
    rf"되었(?:다|으며|고|음)|됨|한\s*결과)|"
    r"반응시켰(?:다|으며|고)|반응시킴|얻었(?:다|으며|고|음)|"
    r"나타났(?:다|으며|고|음)|나타남|"
    r"\b(?:synthesized|manufactured|prepared|fabricated|measured|tested|"
    r"evaluated|confirmed|verified|analyzed|obtained|observed|demonstrated)\b|"
    r"\b(?:was|were)\s+found\b)",
    re.IGNORECASE,
)
_UNCERTAIN_SOURCE_CLAUSE = re.compile(
    rf"(?:가정|추정|예상|불확실|"
    rf"(?:{_PERFORMED_STEMS})\s*(?:계획|예정)"
    rf"(?!\s*(?:을|를)?\s*(?:변경|폐기|취소|대체))|"
    rf"(?:{_PERFORMED_STEMS})(?:한다|된다|할\s*것(?:이다|임)|될\s*것(?:이다|임)|"
    rf"할\s*수\s*있|하겠(?:다|음)|(?:해|하여)\s*볼\s*것(?:이다|임)|"
    rf"하기로\s*(?:하였|했|함)|"
    rf"하고자\s*(?:한|한다)|하려\s*(?:한|한다)|하려고\s*(?:한|한다)|"
    rf"해야\s*(?:한|한다)|(?:할|될)\s*예정|(?:할|될)\s*계획)|"
    rf"(?:{_PERFORMED_STEMS})(?:을|를)\s*(?:(?:추진|시도|검토|고려)"
    rf"(?:한다|중(?:이다|임)|할\s*것(?:이다|임)|할\s*예정|할\s*계획)|"
    rf"희망(?:한다|하며|함|한\s*상태)|보류(?:한다|한\s*채|중(?:이다|임))|"
    rf"염두에\s*(?:둔다|두고|둔\s*채)|"
    rf"목표로\s*(?:한다|삼는다|설정한다)|(?:진행|준비)\s*"
    rf"(?:한다|중(?:이다|임)|할\s*것(?:이다|임)|할\s*예정|할\s*계획))|"
    r"\bassum(?:e|ed|ption)\b|\bhypothetical\b|"
    r"\b(?:proposed|planned|future)\s+"
    r"(?:synthesis|preparation|manufacturing|fabrication|measurement|testing|evaluation)\b|"
    r"\b(?:will|shall|may|might|can|could|should|would)\s+be\s+"
    r"(?:synthesized|manufactured|prepared|fabricated|measured|tested|"
    r"evaluated|confirmed|verified|analyzed|obtained|observed|demonstrated)\b|"
    r"\b(?:will|shall|may|might|can|could|should|would)\s+"
    r"(?:synthesize|manufacture|prepare|fabricate|measure|test|evaluate|"
    r"confirm|verify|analyze|obtain|observe|demonstrate)\b|"
    r"\b(?:am|is|are|was|were)\s+going\s+to\s+"
    r"(?:synthesize|manufacture|prepare|fabricate|measure|test|evaluate|"
    r"confirm|verify|analyze|obtain|observe|demonstrate)\b|"
    r"\b(?:am|is|are|was|were)\s+to\s+be\s+"
    r"(?:synthesized|manufactured|prepared|fabricated|measured|tested|"
    r"evaluated|confirmed|verified|analyzed|obtained|observed|demonstrated)\b|"
    r"\b(?:plan(?:s|ned|ning)?|intend(?:s|ed|ing)?|propose(?:s|d|ing)?|"
    r"expect(?:s|ed|ing)?|aim(?:s|ed|ing)?|hope(?:s|d|ing)?|"
    r"seek(?:s|ing)?|sought)\s+to\s+"
    r"(?:synthesize|manufacture|prepare|fabricate|measure|test|evaluate|"
    r"confirm|verify|analyze|obtain|observe|demonstrate)\b|"
    r"\b(?:planned|proposed|expected|intended|scheduled|slated)\s+to\s+be\s+"
    r"(?:synthesized|manufactured|prepared|fabricated|measured|tested|"
    r"evaluated|confirmed|verified|analyzed|obtained|observed|demonstrated)\b|"
    r"\b(?:plan(?:s|ned|ning)?|intend(?:s|ed|ing)?|aim(?:s|ed|ing)?|"
    r"propose(?:s|d|ing)?|contemplate(?:s|d|ing)?)\s+(?:on\s+)?"
    r"(?:synthesizing|manufacturing|preparing|fabricating|measuring|testing|"
    r"evaluating|confirming|verifying|analyzing|obtaining|observing|demonstrating)\b|"
    r"\b(?:synthesis|preparation|manufacturing|fabrication|measurement|testing|"
    r"evaluation)\s+(?:is|are|was|were)\s+"
    r"(?:planned|scheduled|proposed|intended|expected|being\s+considered|"
    r"under\s+(?:consideration|review))\b|"
    r"\b(?:synthesis|preparation|manufacturing|fabrication|measurement|testing|"
    r"evaluation)\s+of\s+[^\n.!?]{1,60}\s+(?:is|are|was|were)\s+"
    r"(?:planned|scheduled|proposed|intended|expected|being\s+considered|"
    r"under\s+(?:consideration|review))\b|"
    r"\b(?:is|are|was|were)\s+slated\s+for\s+"
    r"(?:synthesis|preparation|manufacturing|fabrication|measurement|testing|evaluation)\b|"
    r"\bconsider(?:s|ed|ing)?\s+(?:the\s+)?"
    r"(?:synthesis|preparation|manufacturing|fabrication|measurement|testing|evaluation)\b|"
    r"\b(?:propose(?:s|d|ing)?|contemplate(?:s|d|ing)?)\s+(?:the\s+)?"
    r"(?:synthesis|preparation|manufacturing|fabrication|measurement|testing|evaluation)\b|"
    r"\b(?:synthesis|preparation|manufacturing|fabrication|measurement|testing|"
    r"evaluation)\s+(?:will|shall|may|might|can|could|should|would)\s+"
    r"(?:occur|proceed|commence|begin|take\s+place|be\s+performed)\b|"
    r"\b(?:synthesis|preparation|manufacturing|fabrication|measurement|testing|"
    r"evaluation)\s+(?:(?:is|are|was|were|remains?)\s+)?"
    r"(?:pending|deferred|on\s+hold)\b|"
    r"\b(?:goal|objective|aim|purpose)\s+(?:is|was)\s+to\s+"
    r"(?:synthesize|manufacture|prepare|fabricate|measure|test|evaluate|"
    r"confirm|verify|analyze|obtain|observe|demonstrate)\b)",
    re.IGNORECASE,
)
_COMPLETED_RESULT_CLAUSE = re.compile(
    r"(?:(?:향상|개선)(?:되었|됐|된\s*것으로\s*(?:확인|관찰|나타남))|"
    r"(?:효율|수명|전압|색좌표|수율|성능)(?:은|는|이|가|의)?[^\n.!?]{0,30}"
    r"(?:향상|개선|증가|감소|연장|단축|상승|하락|저하)(?:이|가|을|를)?\s*"
    r"(?:확인|검증|입증|관찰)(?:하였|했|함|되었|됐|됨)|"
    r"(?:효율|수명|전압|색좌표|수율|성능|구동\s*전압)(?:은|는|이|가)?"
    r"[^\n.!?]{0,20}(?:증가|감소|향상|개선|연장|단축|상승|하락|저하)"
    r"(?:하였|했|되었|됐|됨|함|한\s*것으로\s*(?:나타났|확인됐|관찰됐)|"
    r"된\s*것으로\s*(?:나타났|확인됐|관찰됐))|"
    r"(?:효율|수명|전압|색좌표|수율|성능|구동\s*전압)(?:은|는|이|가)?"
    r"[^\n.!?]{0,20}(?:올랐|내렸|좋아졌|나빠졌|늘어났|줄어들었|증대됐|저감됐)|"
    r"(?:효율|수명|전압|색좌표|수율|성능|구동\s*전압)(?:은|는|이|가)?"
    r"[^\n.!?]{0,30}(?:\d+(?:\.\d+)?|한|두|세|네)\s*배"
    r"[^\n.!?]{0,20}(?:되었|됐|됨)|"
    r"(?:효율|수명|전압|색좌표|수율|성능|구동\s*전압)(?:은|는|이|가)?"
    r"[^\n.!?]{0,30}(?:기준|대조군|참조)(?:보다|을|를)?[^\n.!?]{0,20}"
    r"(?:오래|짧게|높게|낮게|우수하게)[^\n.!?]{0,10}"
    r"(?:유지되었|나타났|측정되었|확인되었)|"
    r"(?:효율|수명|전압|색좌표|수율|성능)(?:은|는|이|가)?[^\n.!?]{0,30}"
    r"(?:높았|낮았|길었|짧았)|"
    r"\b(?:the\s+)?(?:experiments?|tests?|measurements?|analyses)\s+"
    r"(?:show(?:s|ed)?|demonstrat(?:e|es|ed)|confirm(?:s|ed)?|verif(?:y|ies|ied)|"
    r"establish(?:es|ed)?|indicat(?:e|es|ed)|reveal(?:s|ed)?|document(?:s|ed)?|"
    r"find(?:s)?|found|yield(?:s|ed)?)\s+(?:an?\s+)?"
    r"(?:higher|lower|improved|increased|decreased|longer|shorter)\s+"
    r"(?:efficiency|lifetime|voltage|yield|performance)\b|"
    r"\b(?:the\s+)?(?:experiments?|tests?|measurements?|analyses)\s+"
    r"(?:show(?:s|ed)?|demonstrat(?:e|es|ed)|confirm(?:s|ed)?|verif(?:y|ies|ied)|"
    r"establish(?:es|ed)?|indicat(?:e|es|ed)|reveal(?:s|ed)?|document(?:s|ed)?|"
    r"find(?:s)?|found|yield(?:s|ed)?)\s+(?:an?\s+)?"
    r"(?:efficiency|lifetime|voltage|yield|performance)\s+"
    r"(?:improvement|increase|decrease|extension|reduction)\b|"
    r"\b(?:experiment|test|measurement|analysis)\s+results?\s+"
    r"(?:showed|demonstrated|confirmed)|"
    r"\b(?:the\s+)?(?:experiment|test|measurement|analysis)\s+"
    r"(?:showed|demonstrated|confirmed|verified|established)\b|"
    r"\b(?:the\s+)?(?:experiment|test|measurement|analysis)\s+"
    r"(?:yielded|produced|showed|demonstrated|confirmed)\s+"
    r"(?:higher|lower|improved|increased|decreased|longer|shorter)\s+"
    r"(?:efficiency|lifetime|voltage|yield|performance)\b|"
    r"\b(?:the\s+)?(?:efficiency|lifetime|voltage|yield|performance)\s+"
    r"(?:increased|decreased|improved|declined|rose|fell)\b|"
    r"\b(?:the\s+)?(?:efficiency|lifetime|voltage|yield|performance)\s+"
    r"(?:was|were)\s+(?:higher|lower|longer|shorter|improved|reduced)\b|"
    r"\b(?:the\s+)?(?:efficiency|lifetime|voltage|yield|performance)\s+"
    r"(?:became|grew|got)\s+(?:higher|lower|longer|shorter|better|worse)\b|"
    r"\b(?:the\s+)?(?:measured\s+)?"
    r"(?:efficiency|lifetime|voltage|yield|performance)\s+"
    r"(?:exceeded|surpassed|outperformed|beat|dropped\s+below|rose\s+above)\s+"
    r"(?:the\s+)?(?:baseline|reference|control)\b|"
    r"\b(?:the\s+)?(?:efficiency|lifetime|voltage|yield|performance)\s+"
    r"proved\s+(?:superior|inferior|better|worse)|"
    r"\b(?:the\s+)?(?:device|sample|compound|composition|material)\s+"
    r"(?:showed|demonstrated|exhibited|achieved|delivered|had)\s+"
    r"(?:superior|inferior|better|worse|higher|lower|improved|increased|decreased|"
    r"longer|shorter)\s+"
    r"(?:efficiency|lifetime|voltage|yield|performance)\b|"
    r"\b(?:was|were)\s+(?:improved|increased|decreased|measured|observed|confirmed)\b)",
    re.IGNORECASE,
)

_PRIOR_ART_CLAIM = re.compile(
    r"(?:선행기술\s*조사를?\s*(?:완료|마쳤)|"
    r"(?:검색|조사)(?:을|를)?\s*통해[^\n.!?]{0,40}(?:확인|발견|검토)|"
    r"(?:선행기술|특허|문헌)\s*(?:조사|검색)[^\n.!?]{0,40}(?:완료|마쳤|수행|실시)|"
    r"조사\s*결과[^\n.!?]{0,40}(?:없|발견되지|존재하지)|"
    r"검색\s*결과[^\n.!?]{0,40}(?:없|발견되지|존재하지)|"
    r"(?:선행기술|선행문헌|유사\s*(?:특허|문헌)|관련\s*특허)[^\n.!?]{0,30}"
    r"(?:없|전무|발견되지\s*않|존재하지\s*않|찾을\s*수\s*없|확인하지\s*못)|"
    r"선행기술\s*조사[^\n.!?]{0,40}(?:확인하지\s*못|찾지\s*못)|"
    r"no\s+(?:relevant\s+)?prior\s+art(?:\s+exists)?|"
    r"prior\s+art[^\n.!?]{0,30}(?:not\s+found|does\s+not\s+exist)|"
    r"prior\s+art\s+search\s+(?:was\s+)?completed|"
    r"(?:search|review)[^\n.!?]{0,80}(?:found|established|confirmed|identified|"
    r"revealed|completed)|"
    r"(?:found|established|confirmed|identified|revealed|uncovered)[^\n.!?]{0,80}"
    r"(?:search|review|investigation)|"
    r"(?=[^\n.!?]{0,120}(?:search|review|investigation|database\s+check\w*|"
    r"patent\s+landscape|landscape\s+analysis|clearance\s+stud(?:y|ies)|prior\s+art|"
    r"patents?|documents?|similar\s+patents?|comparable\s+patents?|"
    r"analogous\s+documents?))"
    r"(?=[^\n.!?]{0,120}(?:completed?|found|returned|established|confirmed|"
    r"identified|revealed|uncovered|located|yielded|showed|turned\s+up|"
    r"did\s+not\s+find|\bno\b|\bnone\b|\bnothing\b|"
    r"\bzero\b|\bclear\b|"
    r"\bempty\b|\babsent\b))[^\n.!?]{1,120}|"
    r"(?=[^\n.!?]{0,120}(?:검색|조사|데이터베이스|특허\s*랜드스케이프|"
    r"선행기술|선행문헌|관련\s*(?:문헌|특허)|유사\s*(?:문헌|특허)))"
    r"(?=[^\n.!?]{0,120}(?:완료|결과|확인되|확인하였|발견되|발견하였|"
    r"미검출|미확인|없|비어|전무|아무것도\s*나오지|찾지\s*못|"
    r"검색되지\s*않|발견되지\s*않|확인하지\s*못))[^\n.!?]{1,120})",
    re.IGNORECASE,
)

_LEGAL_REVIEW_CONTEXT = re.compile(
    r"(?:있는지|없는지|가능한지|충족하는지|해당하는지|침해하는지|"
    r"인정되는지|보장되는지|유효한지|"
    r"(?:가능성|여부)(?:을|를|은|는|이|가)?\s*"
    r"(?:검토|평가|확인|판단)(?:한다|함|할\s*필요|이\s*필요)|"
    r"(?:신규성|진보성|특허성|등록\s*가능성|비침해|침해|권리화|특허\s*취득)"
    r"[^\n.!?]{0,30}(?:검토|평가|확인|판단)(?:가|이|은|는)?\s*"
    r"(?:필요|예정|대상)|"
    r"(?:novelty|non[- ]obviousness|inventive\s+step|patentability|"
    r"patent\s+eligibility|infringement|freedom[- ]to[- ]operate)"
    r"[^\n.!?]{0,40}(?:review|assessment|evaluation|analysis)\s+"
    r"(?:is\s+)?(?:required|needed|pending)|"
    r"(?:must|should|needs?\s+to)\s+be\s+(?:reviewed|assessed|evaluated|determined))",
    re.IGNORECASE,
)

_SUBSTANTIVE_PATTERNS = {
    AssertionKind.MECHANISM: re.compile(
        r"(?:메커니즘|에\s*기인(?:한다|함)|에\s*의해|mechanism|due\s+to)",
        re.IGNORECASE,
    ),
    AssertionKind.CAUSAL: re.compile(
        r"(?:때문에[^\n.!?]{0,30}(?:향상|개선)|그\s*결과|이에\s*따라|thereby|as\s+a\s+result)",
        re.IGNORECASE,
    ),
    AssertionKind.QUALITATIVE_PERFORMANCE: re.compile(
        r"(?:우수(?:하다|한|함)|뛰어나|향상(?:이|은|을|의|되|하|시키)?|"
        r"개선(?:이|은|을|의|되|하|시키)?|"
        r"효율이\s*높|수명이\s*길|고효율|높은\s*효율|장수명|긴\s*수명|"
        r"superior|improved|high\s+efficiency|long\s+lifetime)",
        re.IGNORECASE,
    ),
    AssertionKind.LEGAL: re.compile(
        r"(?:특허성이?\s*있|등록\s*가능(?:하다|함)|특허(?:를)?\s*받을\s*수\s*있|"
        r"등록(?:이|은|는)?[^\n.!?]{0,20}(?:보장(?:되|된|될)|될\s*것)|"
        r"출원(?:은|이|는)?[^\n.!?]{0,30}(?:등록|허여|승인)(?:될|되)"
        r"[^\n.!?]{0,10}(?:것|예정|가능)|"
        r"청구항\s*\d+[^\n.!?]{0,30}(?:범위[^\n.!?]{0,10}(?:포함|속)|에\s*속)|"
        r"[^\n.!?]{0,20}청구항\s*\d+\s*에\s*속|"
        r"특허\s*보호[^\n.!?]{0,20}받을\s*수\s*있|"
        r"특허\s*취득[^\n.!?]{0,20}(?:가능|할\s*수\s*있)|"
        r"특허\s*(?:취득|등록|허여)(?:은|는|이|가)?[^\n.!?]{0,20}"
        r"(?:확실(?:하다|함)|확정(?:되었|됐|됨)|확정적(?:이다|임)|보장(?:되|된다|됨))|"
        r"권리화[^\n.!?]{0,20}(?:가능(?:하다|함)|할\s*수\s*있|"
        r"확실(?:하다|함)|유력(?:하다|함)|보장(?:되|된다|됨))|"
        r"특허\s*등록[^\n.!?]{0,20}(?:받을\s*수\s*있|가능)|"
        r"특허권[^\n.!?]{0,20}(?:확보|취득)[^\n.!?]{0,10}(?:할\s*수\s*있|가능)|"
        r"신규성이?[^\n.!?]{0,20}(?:인정|확인되|충족|존재|있(?:다|음))|"
        r"진보성이?[^\n.!?]{0,20}(?:인정|확인되|충족|존재|가진|있(?:다|음))|"
        r"특허\s*요건[^\n.!?]{0,20}(?:충족|만족)|"
        r"침해하지\s*않|등록될\s*수\s*있|권리범위[^\n.!?]{0,20}(?:포함|속)|"
        r"(?:특허|특허권|청구항|출원)(?:은|는|이|가)?[^\n.!?]{0,20}유효(?:하다|함)|"
        r"patentable|registrable|non[- ]infringing|"
        r"(?:this|the)\s+invention\s+(?:is\s+novel|satisf(?:y|ies)\s+novelty)|"
        r"inventive\s+step\s+(?:exists|is\s+(?:present|satisfied|established))|"
        r"(?:there\s+is\s+)?no\s+(?:risk\s+of\s+)?infringement|"
        r"(?:eligible|qualifies)\s+for\s+patent\s+protection|"
        r"(?:novelty|patentability)(?:\s+requirement)?\s+(?:is\s+)?"
        r"(?:satisfied|established|confirmed|fulfilled|proven|exists)|"
        r"(?:(?:this|the)\s+)?"
        r"(?:compound|composition|device|method|material|technology|structure|product)"
        r"\s+(?:constitutes?|represents?)\s+(?:an?\s+)?"
        r"(?:novel|inventive|non[- ]obvious|patentable)\s+invention|"
        r"(?:(?:this|the)\s+)?"
        r"(?:compound|composition|device|method|material|technology|structure|product)"
        r"\s+(?:avoids?|precludes?)\s+(?:patent\s+)?infringement|"
        r"(?:(?:this|the)\s+)?"
        r"(?:compound|composition|device|method|material|technology|structure|product)"
        r"\s+(?:is|are)\s+free\s+(?:from|of)\s+(?:patent\s+)?infringement|"
        r"(?:the\s+)?(?:compound|composition|device|method|material|technology|structure)"
        r"\s+(?:is|are)\s+(?:novel|inventive|non[- ]obvious|patentable|patent[- ]eligible)|"
        r"(?:the\s+)?(?:compound|composition|device|method|material|technology|structure)"
        r"\s+(?:meets|satisfies|fulfills)\s+(?:the\s+)?"
        r"(?:novelty|inventive\s+step|non[- ]obviousness|patent\s+eligibility|patentability)"
        r"(?:\s+requirements?)?|"
        r"(?:the\s+)?(?:compound|composition|device|method|material|technology|structure)"
        r"\s+(?:has|possesses|demonstrates)\s+"
        r"(?:novelty|an\s+inventive\s+step|non[- ]obviousness|patent\s+eligibility)|"
        r"patent\s+requirements?\s+(?:are\s+)?satisfied|"
        r"(?:이|본)\s*발명(?:은|이)?[^\n.!?]{0,20}신규(?:하다|함|한)|"
        r"침해[^\n.!?]{0,20}(?:우려|위험|가능성)?(?:가|이)?\s*없|"
        r"(?:the\s+)?invention[^\n.!?]{0,30}(?:has|is|does\s+not)"
        r"[^\n.!?]{0,30}(?:novel(?:ty)?|non[- ]obvious|infring\w*|patentable|eligible)|"
        r"(?:novelty(?:\s+requirement)?|non[- ]obviousness|patent\s+eligibility|"
        r"patentability|infringement)[^\n.!?]{0,30}(?:met|satisfied|present|"
        r"absent|established|confirmed|exists|does\s+not)|"
        r"(?:신규성|진보성|특허성|등록\s*가능성|비침해|침해)[^\n.!?]{0,30}"
        r"(?:갖|확보|충족|만족|인정|확인|있|없|이다|아니다|가능)|"
        r"신규성이?[^\n.!?]{0,20}(?:충분(?:하다|함)|명백(?:하다|함))|"
        r"(?:본|이|상기)?\s*(?:화합물|조성물|소자|방법|기술|재료|구조)"
        r"(?:은|는|이|가)?[^\n.!?]{0,20}신규(?:하다|함)|"
        r"(?:본|이|상기)?\s*(?:화합물|조성물|소자|방법|기술|재료|구조)"
        r"(?:은|는|이|가)?[^\n.!?]{0,20}(?:진보적|비자명)(?:이다|임|하다)|"
        r"(?:본|이|상기)?\s*(?:화합물|조성물|소자|방법|기술|재료|구조)"
        r"(?:은|는|이|가)?[^\n.!?]{0,20}특허\s*적격(?:이다|임|하다)|"
        r"(?:본|이|상기)?\s*(?:화합물|조성물|소자|방법|기술|재료|구조)"
        r"(?:은|는|이|가)?[^\n.!?]{0,20}특허\s*대상(?:이다|임)|"
        r"(?:본|이|상기)?\s*발명(?:은|이)?[^\n.!?]{0,30}"
        r"특허\s*보호(?:를|을)?\s*받을\s*자격(?:이|은)?\s*있|"
        r"(?:이|본|상기)?\s*출원(?:은|이|는)?[^\n.!?]{0,30}"
        r"허여될\s*만(?:하다|함)|"
        r"(?:본|이|상기)?\s*(?:화합물|조성물|소자|방법|기술|재료|구조)"
        r"(?:은|는|이|가)?[^\n.!?]{0,20}새롭(?:다|음)|"
        r"신규한[^\n.!?]{0,20}발명(?:이다|임)|"
        r"\bnovel\s+and\s+inventive\b|\bnon[- ]obvious(?:ness)?\b|"
        r"\bpatent[^\n.!?]{0,20}\bvalid(?:ity)?\b|\benforceable\b|"
        r"\bfreedom[- ]to[- ]operate\b[^\n.!?]{0,30}\b(?:clear|assured|confirmed|secured)\b|"
        r"\bdoes\s+not\s+infringe\b|"
        r"\bdoes\s+not\s+(?:infringe|violate)\b[^\n.!?]{0,30}\bpatent\s+rights?\b|"
        r"\b(?:eligible|eligibility)\b[^\n.!?]{0,20}\bpatent(?:ing|\s+protection)?\b|"
        r"\bcan\s+be\s+patented\b|\bpatented\b|"
        r"\b(?:a\s+)?patent\s+can\s+be\s+(?:obtained|secured|acquired)\b|"
        r"등록\s*가능성(?:은|이|가)?[^\n.!?]{0,20}높(?:다|음|다고\s*판단)|"
        r"특허\s*(?:등록|허여|취득)(?:은|는|이|가)?[^\n.!?]{0,20}"
        r"(?:유력(?:하다|함)|확실(?:하다|함))|"
        r"\bpatentability\s+(?:is|has\s+been|was)\s+"
        r"(?:proven|established|confirmed|demonstrated)\b|"
        r"\b(?:this|the)\s+invention\s+qualifies\s+for\s+"
        r"(?:patenting|a\s+patent|patent\s+protection)\b|"
        r"\b(?:this|the)\s+invention\s+deserves\s+patent\s+protection\b|"
        r"\b(?:the\s+)?claims?\s+(?:is|are)\s+patent[- ]worthy\b|"
        r"\b(?:the\s+)?application\s+(?:is|appears)\s+grantable\b|"
        r"\b(?:patent\s+)?grant\s+(?:is|will\s+be)\s+"
        r"(?:certain|assured|guaranteed|expected)\b|"
        r"\bclaims?\s+(?:comply|complies)\s+with\s+"
        r"(?:patentability|novelty|inventive\s+step)\s+(?:criteria|requirements?)\b|"
        r"\bpatent\s+rights?[^\n.!?]{0,20}(?:can\s+be\s+)?(?:secured|obtained|acquired)\b|"
        r"\b(?:application|claims?)\b[^\n.!?]{0,30}\bwill\s+be\s+"
        r"(?:granted|allowed|issued)\b|"
        r"\b(?:claims?|applications?|patents?|grant|prosecution|patent\s+protection)\b"
        r"[^\n.!?]{0,40}\b(?:valid|allowable|available|guaranteed|succeed|"
        r"granted|issue)\w*\b|"
        r"\bclaim\s*\d*[^\n.!?]{0,20}\bcovers?\b|"
        r"\bfalls?\s+within\s+claim\b)",
        re.IGNORECASE,
    ),
}

_NUMBER_TEXT = r"-?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+)?"
_UNIT_TEXT = r"cd/A|lm/W|m/z|MHz|Hz|시간|ppm|V|h|%"
_RANGE_WITH_UNIT = re.compile(
    rf"(?P<first>{_NUMBER_TEXT})\s*(?:~|내지|to|-)\s*(?P<second>{_NUMBER_TEXT})\s*"
    rf"(?P<unit>{_UNIT_TEXT})(?![A-Za-z/])",
    re.IGNORECASE,
)
_PLUS_MINUS_WITH_UNIT = re.compile(
    rf"(?P<first>{_NUMBER_TEXT})\s*(?:±|\+/-)\s*(?P<second>{_NUMBER_TEXT})\s*"
    rf"(?P<unit>{_UNIT_TEXT})(?![A-Za-z/])",
    re.IGNORECASE,
)
_NUMBER_WITH_UNIT = re.compile(
    rf"(?P<value>{_NUMBER_TEXT})\s*(?P<unit>{_UNIT_TEXT})(?![A-Za-z/])",
    re.IGNORECASE,
)
_NUMBER_TOKEN = re.compile(_NUMBER_TEXT)
_UNIT_TOKEN = re.compile(rf"(?:{_UNIT_TEXT})(?![A-Za-z/])", re.IGNORECASE)
_CIE_LABELED_PAIR = re.compile(
    rf"\bx\s*[:=]\s*(?P<x>{_NUMBER_TEXT})\s*"
    rf"(?:(?:[,;/]|\band\b|및)\s*)?"
    rf"\by\s*[:=]\s*(?P<y>{_NUMBER_TEXT})",
    re.IGNORECASE,
)
_CIE_POSITIONAL_PAIR = re.compile(
    rf"\(\s*(?P<x>{_NUMBER_TEXT})\s*[,/]\s*(?P<y>{_NUMBER_TEXT})\s*\)"
)
_MS_VALUE = re.compile(rf"\bm/z\s*[:=]?\s*(?P<value>{_NUMBER_TEXT})", re.IGNORECASE)
_NMR_DELTA_VALUE = re.compile(
    rf"(?:δ|\bdelta\b)\s*[:=]?\s*(?P<value>{_NUMBER_TEXT})", re.IGNORECASE
)
_SAMPLE_CONTEXT = re.compile(
    r"\b(?:SYNTHETIC[-_])?SAMPLE(?:[-_: ]+[A-Z0-9_-]+)?\b",
    re.IGNORECASE,
)
_CONDITION_CONTEXT = re.compile(
    r"(?:-?\d+(?:\.\d+)?\s*(?:°C|℃|K|mA/cm(?:²|\^2)|cd/m(?:²|\^2))|측정\s*조건)",
    re.IGNORECASE,
)
_ROLE_ANNOTATION = re.compile(
    r"\[\s*(?:시료|sample|측정\s*조건|condition)\s*:[^\]\n]*\]",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class MetricRule:
    pattern: re.Pattern[str]
    metric: PerformanceMetric
    units: frozenset[str]


_METRIC_RULES = (
    MetricRule(
        re.compile(
            r"(?:(?:OLED\s*)?소자(?:의)?\s*)?"
            r"(?:(?:전류|전력|외부\s*양자)\s*)?효율(?:\s*\(EQE\))?"
            r"(?:은|는|이|가)?|EQE(?:은|는|이|가)?|efficiency",
            re.IGNORECASE,
        ),
        PerformanceMetric.EFFICIENCY,
        frozenset({"%", "cd/A", "lm/W"}),
    ),
    MetricRule(
        re.compile(
            r"(?:(?:OLED\s*)?소자(?:의)?\s*)?(?:구동\s*전압|전압)(?:은|는|이|가)?|"
            r"driving\s+voltage|voltage",
            re.IGNORECASE,
        ),
        PerformanceMetric.DRIVING_VOLTAGE,
        frozenset({"V"}),
    ),
    MetricRule(
        re.compile(
            r"(?:(?:OLED\s*)?소자(?:의)?\s*)?(?:수명|LT\d+)(?:은|는|이|가)?|"
            r"lifetime",
            re.IGNORECASE,
        ),
        PerformanceMetric.LIFETIME,
        frozenset({"h", "시간"}),
    ),
    MetricRule(
        re.compile(r"(?:(?:합성|반응)\s*)?수율(?:은|는|이|가)?|yield", re.IGNORECASE),
        PerformanceMetric.YIELD,
        frozenset({"%"}),
    ),
    MetricRule(
        re.compile(
            r"(?:(?:1H|13C|19F|31P)\s*)?NMR|핵자기\s*공명(?:\s*\(NMR\))?",
            re.IGNORECASE,
        ),
        PerformanceMetric.NMR,
        frozenset({"ppm", "MHz", "Hz"}),
    ),
    MetricRule(
        re.compile(
            r"(?:HRMS|LC[- ]?MS|GC[- ]?MS|MS|m/z|mass\s+spectrometry|"
            r"(?:고해상도\s*)?질량\s*분석)",
            re.IGNORECASE,
        ),
        PerformanceMetric.MASS_SPECTROMETRY,
        frozenset({"m/z"}),
    ),
)
_COLOR_METRIC = re.compile(
    r"(?:(?:(?:OLED\s*)?소자(?:의)?\s*)?색좌표(?:은|는|이|가)?|"
    r"CIE(?:\s*\(\s*x\s*,\s*y\s*\)\s*=?)?|"
    r"color\s+coordinate)",
    re.IGNORECASE,
)
_QUANTITATIVE_GRAMMAR_SUFFIX = re.compile(
    r"\s*(?P<suffix>입니다|이었다|이다|였다|이고|이며)(?=$|[\s.,;])"
)


@dataclass(frozen=True)
class QuantitativeCandidate:
    metric: PerformanceMetric
    value: Decimal
    unit: str | None
    clause: str
    local_context: str
    local_start: int
    value_span: tuple[int, int]
    coverage_spans: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class ClauseSpan:
    text: str
    start: int
    end: int
    terminator: str | None


@dataclass(frozen=True)
class ReferenceEntry:
    reference: InputFieldReference
    value: object
    text: str
    identifiers: frozenset[str]
    exact_clauses: frozenset[str]
    normalized_clauses: frozenset[str]


type ReferenceKey = tuple[str, str]
type ReferenceIndex = dict[ReferenceKey, ReferenceEntry]


def _scan_text(value: str) -> str:
    return unicodedata.normalize("NFKC", value).translate(_DASH_TRANSLATION)


def _normalize_identifier(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", _scan_text(value).upper())


def _valid_identifier_token(value: str) -> bool:
    return bool(value) and any(character.isascii() and character.isdigit() for character in value)


def _identifier_tokens(text: str) -> frozenset[str]:
    scan_text = _scan_text(text)
    tokens = [
        _normalize_identifier(match.group(0)) for match in _COUNTRY_IDENTIFIER.finditer(scan_text)
    ]
    tokens.extend(
        f"KR{re.sub(r'[^0-9]', '', match.group('number'))}"
        for match in _KOREAN_LABELED_IDENTIFIER.finditer(scan_text)
    )
    return frozenset(token for token in tokens if _valid_identifier_token(token))


def _reference_key(reference: InputFieldReference) -> ReferenceKey:
    return (reference.field_path, reference.value_sha256)


def _build_reference_index(snapshot: InputSnapshot) -> tuple[ReferenceIndex, bool]:
    index: ReferenceIndex = {}
    total_text_length = 0
    total_clause_count = 0
    for reference in snapshot.input_references():
        if not snapshot.reference_is_current(reference):
            continue
        value = snapshot.value_for_reference(reference)
        if value is None:
            continue
        text = snapshot.reference_text(reference)
        total_text_length += len(text)
        if total_text_length > MAX_SOURCE_TEXT_FOR_VALIDATION:
            return index, True
        source_clauses = _clause_spans(text)
        total_clause_count += len(source_clauses)
        if total_clause_count > MAX_SOURCE_CLAUSES_FOR_VALIDATION:
            return index, True
        index[_reference_key(reference)] = ReferenceEntry(
            reference=reference,
            value=value,
            text=text,
            identifiers=_identifier_tokens(text),
            exact_clauses=frozenset(
                clause.text for clause in source_clauses if clause.terminator not in {"?", ";"}
            ),
            normalized_clauses=frozenset(
                _normalized_phrase(clause.text)
                for clause in source_clauses
                if clause.terminator not in {"?", ";"}
            ),
        )
    return index, False


def _reference_entries(provenance: Provenance, index: ReferenceIndex) -> tuple[ReferenceEntry, ...]:
    return tuple(
        index[key]
        for reference in provenance.source_references
        if isinstance(reference, InputFieldReference)
        and (key := _reference_key(reference)) in index
    )


def _patent_supported(
    assertions: tuple[TechnicalAssertion, ...],
    identifier: str,
    index: ReferenceIndex,
) -> bool:
    for assertion in assertions:
        if assertion.kind is not AssertionKind.PATENT_IDENTIFIER:
            continue
        if assertion.provenance.status is not ProvenanceStatus.USER_CONFIRMED:
            continue
        if identifier not in _identifier_tokens(assertion.text):
            continue
        if any(
            identifier in entry.identifiers
            for entry in _reference_entries(assertion.provenance, index)
        ):
            return True
    return False


def _normalize_unit(value: str) -> str:
    return re.sub(r"\s+", "", value)


def _candidate_core_spans(candidate: QuantitativeCandidate) -> tuple[tuple[int, int], ...]:
    role_spans = tuple(match.span() for match in _ROLE_ANNOTATION.finditer(candidate.local_context))

    def outside_role(span: tuple[int, int]) -> bool:
        start, end = span
        return all(end <= role_start or start >= role_end for role_start, role_end in role_spans)

    metric_patterns = (
        (_COLOR_METRIC,)
        if candidate.metric
        in {
            PerformanceMetric.COLOR_COORDINATE_X,
            PerformanceMetric.COLOR_COORDINATE_Y,
        }
        else tuple(rule.pattern for rule in _METRIC_RULES if rule.metric is candidate.metric)
    )
    spans = [
        match.span()
        for pattern in metric_patterns
        for match in pattern.finditer(candidate.local_context)
        if outside_role(match.span())
    ]
    spans.extend(
        match.span()
        for match in _NUMBER_TOKEN.finditer(candidate.local_context)
        if _decimal(match.group(0)) == candidate.value and outside_role(match.span())
    )
    if candidate.unit is not None:
        spans.extend(
            match.span()
            for match in _UNIT_TOKEN.finditer(candidate.local_context)
            if _normalize_unit(match.group(0)) == candidate.unit and outside_role(match.span())
        )
    return tuple(spans)


def _mask_role_annotations(text: str) -> str:
    characters = list(text)
    for match in _ROLE_ANNOTATION.finditer(text):
        characters[match.start() : match.end()] = " " * (match.end() - match.start())
    return "".join(characters)


def _labeled_value_matches(
    text: str,
    expected: str,
    role_pattern: str,
) -> tuple[tuple[tuple[int, int], tuple[int, int], str], ...]:
    scan_text = _scan_text(text)
    expected_pattern = r"\s+".join(
        re.escape(part) for part in re.split(r"\s+", _scan_text(expected).strip()) if part
    )
    if not expected_pattern:
        return ()
    pattern = re.compile(
        rf"\[\s*(?i:{role_pattern})\s*:\s*(?P<value>{expected_pattern})(?!\w)\s*\]",
    )
    return tuple(
        (match.span(), match.span("value"), match.group(0)) for match in pattern.finditer(scan_text)
    )


def _has_disjoint_labeled_value(
    text: str,
    expected: str,
    role_pattern: str,
    reserved_spans: tuple[tuple[int, int], ...],
) -> bool:
    return any(
        all(
            value_end <= reserved_start or value_start >= reserved_end
            for reserved_start, reserved_end in reserved_spans
        )
        for _full_span, (value_start, value_end), _full_text in _labeled_value_matches(
            text, expected, role_pattern
        )
    )


def _clause_spans(text: str) -> tuple[ClauseSpan, ...]:
    boundaries = tuple(re.finditer(r"[!?;\n]|(?<!\d)\.(?=\s|$)", text))
    spans: list[ClauseSpan] = []
    start = 0
    for boundary in (*boundaries, None):
        end = len(text) if boundary is None else boundary.start()
        raw = text[start:end]
        left_trimmed = len(raw) - len(raw.lstrip())
        right = len(raw.rstrip())
        if left_trimmed < right:
            spans.append(
                ClauseSpan(
                    text=raw[left_trimmed:right],
                    start=start + left_trimmed,
                    end=start + right,
                    terminator=None if boundary is None else boundary.group(0),
                )
            )
        if boundary is not None:
            start = boundary.end()
    return tuple(spans)


def split_grounded_clauses(text: str) -> tuple[str, ...]:
    """Split source text with the exact boundaries used by grounding validation."""

    return tuple(span.text for span in _clause_spans(text))


def contains_uncertain_source_language(text: str) -> bool:
    """Return whether source wording describes a plan, estimate, or other uncertainty."""

    scan_text = _scan_text(text)
    scan_text = re.sub(
        r"(?:예상(?:치)?보다|예상대로|예상과\s*달리|\b(?:than|as)\s+expected\b)",
        "",
        scan_text,
        flags=re.IGNORECASE,
    )
    return bool(_UNCERTAIN_SOURCE_CLAUSE.search(scan_text)) or not bool(
        _PERFORMED_WORK.search(scan_text)
    )


def contains_completed_result_language(text: str) -> bool:
    """Return whether wording presents a qualitative outcome as already observed."""

    return bool(_COMPLETED_RESULT_CLAUSE.search(_scan_text(text)))


def grounded_assertion_kinds(
    text: str,
    *,
    default: AssertionKind = AssertionKind.MECHANISM,
) -> tuple[AssertionKind, ...]:
    """Classify an exact user clause without granting support beyond that clause."""

    scan_text = _scan_text(text)
    kinds: list[AssertionKind] = []
    if _PERFORMED_WORK.search(scan_text):
        kinds.append(AssertionKind.EXPERIMENTAL_FACT)
    kinds.extend(
        kind
        for kind, pattern in _SUBSTANTIVE_PATTERNS.items()
        if kind is not AssertionKind.LEGAL and pattern.search(scan_text)
    )
    if not kinds:
        kinds.append(default)
    return tuple(dict.fromkeys(kinds))


def patent_identifier_occurrences(text: str) -> tuple[str, ...]:
    """Return exact user-entered patent identifier occurrences in source order."""

    matches = (*_COUNTRY_IDENTIFIER.finditer(text), *_KOREAN_LABELED_IDENTIFIER.finditer(text))
    return tuple(match.group(0) for match in sorted(matches, key=lambda item: item.start()))


def grounded_source_assertion_count(text: str) -> int:
    """Return the exact number of source assertions emitted by the mock provider."""

    return sum(
        len(grounded_assertion_kinds(clause)) for clause in split_grounded_clauses(text)
    ) + len(patent_identifier_occurrences(text))


def _decimal(value: str) -> Decimal | None:
    try:
        return Decimal(value.replace(",", ""))
    except InvalidOperation:
        return None


def _append_candidate(
    candidates: list[QuantitativeCandidate],
    *,
    metric: PerformanceMetric,
    value: str,
    unit: str | None,
    clause: str,
    local_context: str,
    local_start: int,
    value_span: tuple[int, int],
    coverage_spans: tuple[tuple[int, int], ...],
) -> None:
    parsed = _decimal(value)
    if parsed is None:
        return
    candidates.append(
        QuantitativeCandidate(
            metric=metric,
            value=parsed,
            unit=_normalize_unit(unit) if unit is not None else None,
            clause=clause,
            local_context=local_context,
            local_start=local_start,
            value_span=value_span,
            coverage_spans=coverage_spans,
        )
    )


def _quantity_context_separators(text: str) -> tuple[tuple[int, int], ...]:
    role_spans = tuple(match.span() for match in _ROLE_ANNOTATION.finditer(text))
    return tuple(
        separator.span()
        for separator in re.finditer(r",(?=\s|$)|\s+(?:및|그리고|and)\s+", text, re.IGNORECASE)
        if all(
            separator.end() <= role_start or separator.start() >= role_end
            for role_start, role_end in role_spans
        )
    )


def _local_quantity_context(
    text: str,
    start: int,
    end: int,
    separators: tuple[tuple[int, int], ...],
) -> tuple[str, int]:
    """Return the bounded list item that owns one quantitative occurrence."""

    left = max(
        (separator_end for _separator_start, separator_end in separators if separator_end <= start),
        default=0,
    )
    right = min(
        (
            separator_start
            for separator_start, _separator_end in separators
            if separator_start >= end
        ),
        default=len(text),
    )
    raw = text[left:right]
    leading = len(raw) - len(raw.lstrip())
    return raw.strip(), left + leading


def _metric_rule_owns_quantity(
    metric_occurrences: tuple[tuple[int, int, PerformanceMetric], ...],
    rule: MetricRule,
    start: int,
    end: int,
) -> bool:
    metric_distances: list[tuple[tuple[int, int], PerformanceMetric]] = []
    for metric_start, metric_end, metric in metric_occurrences:
        if metric_end <= start:
            rank = (start - metric_end, 0)
        elif metric_start >= end:
            rank = (metric_start - end, 1)
        else:
            rank = (0, 0)
        metric_distances.append((rank, metric))
    if not metric_distances:
        return False
    nearest_distance = min(distance for distance, _metric in metric_distances)
    nearest_metrics = {
        metric for distance, metric in metric_distances if distance == nearest_distance
    }
    return nearest_metrics == {rule.metric}


def _unit_candidates_for_rule(
    clause: ClauseSpan,
    rule: MetricRule,
    metric_occurrences: tuple[tuple[int, int, PerformanceMetric], ...],
    context_separators: tuple[tuple[int, int], ...],
) -> tuple[QuantitativeCandidate, ...]:
    candidates: list[QuantitativeCandidate] = []
    consumed: list[tuple[int, int]] = []
    scan_clause = _mask_role_annotations(clause.text)
    for pattern in (_RANGE_WITH_UNIT, _PLUS_MINUS_WITH_UNIT):
        for match in pattern.finditer(scan_clause):
            unit = _normalize_unit(match.group("unit"))
            if unit not in rule.units or not _metric_rule_owns_quantity(
                metric_occurrences, rule, match.start(), match.end()
            ):
                continue
            consumed.append(match.span())
            local_context, local_start = _local_quantity_context(
                clause.text, match.start(), match.end(), context_separators
            )
            coverage_spans = ((clause.start + match.start(), clause.start + match.end()),)
            _append_candidate(
                candidates,
                metric=rule.metric,
                value=match.group("first"),
                unit=unit,
                clause=clause.text,
                local_context=local_context,
                local_start=clause.start + local_start,
                value_span=(
                    clause.start + match.start("first"),
                    clause.start + match.end("first"),
                ),
                coverage_spans=coverage_spans,
            )
            _append_candidate(
                candidates,
                metric=rule.metric,
                value=match.group("second"),
                unit=unit,
                clause=clause.text,
                local_context=local_context,
                local_start=clause.start + local_start,
                value_span=(
                    clause.start + match.start("second"),
                    clause.start + match.end("second"),
                ),
                coverage_spans=coverage_spans,
            )
    for match in _NUMBER_WITH_UNIT.finditer(scan_clause):
        if any(match.start() < end and match.end() > start for start, end in consumed):
            continue
        unit = _normalize_unit(match.group("unit"))
        if unit not in rule.units or not _metric_rule_owns_quantity(
            metric_occurrences, rule, match.start(), match.end()
        ):
            continue
        local_context, local_start = _local_quantity_context(
            clause.text, match.start(), match.end(), context_separators
        )
        _append_candidate(
            candidates,
            metric=rule.metric,
            value=match.group("value"),
            unit=unit,
            clause=clause.text,
            local_context=local_context,
            local_start=clause.start + local_start,
            value_span=(
                clause.start + match.start("value"),
                clause.start + match.end("value"),
            ),
            coverage_spans=((clause.start + match.start(), clause.start + match.end()),),
        )
    return tuple(candidates)


def _color_candidates(clause: ClauseSpan) -> tuple[QuantitativeCandidate, ...]:
    scan_clause = _mask_role_annotations(clause.text)
    if not _COLOR_METRIC.search(scan_clause):
        return ()
    candidates: list[QuantitativeCandidate] = []
    for pattern in (_CIE_LABELED_PAIR, _CIE_POSITIONAL_PAIR):
        for match in pattern.finditer(scan_clause):
            _append_candidate(
                candidates,
                metric=PerformanceMetric.COLOR_COORDINATE_X,
                value=match.group("x"),
                unit=None,
                clause=clause.text,
                local_context=clause.text,
                local_start=clause.start,
                value_span=(
                    clause.start + match.start("x"),
                    clause.start + match.end("x"),
                ),
                coverage_spans=((clause.start + match.start(), clause.start + match.end()),),
            )
            _append_candidate(
                candidates,
                metric=PerformanceMetric.COLOR_COORDINATE_Y,
                value=match.group("y"),
                unit=None,
                clause=clause.text,
                local_context=clause.text,
                local_start=clause.start,
                value_span=(
                    clause.start + match.start("y"),
                    clause.start + match.end("y"),
                ),
                coverage_spans=((clause.start + match.start(), clause.start + match.end()),),
            )
    return tuple(candidates)


def _quantitative_candidates(text: str) -> tuple[QuantitativeCandidate, ...]:
    scan_text = _scan_text(text)
    candidates: list[QuantitativeCandidate] = []
    for clause in _clause_spans(scan_text):
        scan_clause = _mask_role_annotations(clause.text)
        context_separators = _quantity_context_separators(clause.text)
        metric_occurrences = tuple(
            (match.start(), match.end(), rule.metric)
            for rule in _METRIC_RULES
            for match in rule.pattern.finditer(scan_clause)
        )
        candidates.extend(_color_candidates(clause))
        for rule in _METRIC_RULES:
            if not any(metric is rule.metric for _start, _end, metric in metric_occurrences):
                continue
            candidates.extend(
                _unit_candidates_for_rule(
                    clause,
                    rule,
                    metric_occurrences,
                    context_separators,
                )
            )
            if rule.metric is PerformanceMetric.MASS_SPECTROMETRY:
                for match in _MS_VALUE.finditer(scan_clause):
                    local_context, local_start = _local_quantity_context(
                        clause.text,
                        match.start(),
                        match.end(),
                        context_separators,
                    )
                    _append_candidate(
                        candidates,
                        metric=rule.metric,
                        value=match.group("value"),
                        unit="m/z",
                        clause=clause.text,
                        local_context=local_context,
                        local_start=clause.start + local_start,
                        value_span=(
                            clause.start + match.start("value"),
                            clause.start + match.end("value"),
                        ),
                        coverage_spans=(
                            (clause.start + match.start(), clause.start + match.end()),
                        ),
                    )
            if rule.metric is PerformanceMetric.NMR:
                for match in _NMR_DELTA_VALUE.finditer(scan_clause):
                    local_context, local_start = _local_quantity_context(
                        clause.text,
                        match.start(),
                        match.end(),
                        context_separators,
                    )
                    _append_candidate(
                        candidates,
                        metric=rule.metric,
                        value=match.group("value"),
                        unit="ppm",
                        clause=clause.text,
                        local_context=local_context,
                        local_start=clause.start + local_start,
                        value_span=(
                            clause.start + match.start("value"),
                            clause.start + match.end("value"),
                        ),
                        coverage_spans=(
                            (clause.start + match.start(), clause.start + match.end()),
                        ),
                    )
    return tuple(candidates)


def _text_contains_decimal(text: str, expected: Decimal) -> bool:
    for token in re.findall(r"-?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+)?", text):
        try:
            if Decimal(token.replace(",", "")) == expected:
                return True
        except InvalidOperation:
            continue
    return False


def _performance_entry_supports(
    entry: ReferenceEntry,
    candidate: QuantitativeCandidate,
) -> bool:
    if not isinstance(entry.value, PerformanceDatum):
        return False
    datum = entry.value
    if datum.metric is not candidate.metric or datum.value != candidate.value:
        return False
    if candidate.unit is not None and _normalize_unit(datum.unit) != candidate.unit:
        return False
    candidate_spans: tuple[tuple[int, int], ...] | None = None
    observed_samples = tuple(_SAMPLE_CONTEXT.finditer(candidate.local_context))
    sample_roles = tuple(
        re.finditer(r"\[\s*(?:시료|sample)\s*:", candidate.local_context, re.IGNORECASE)
    )
    if len(sample_roles) > 1:
        return False
    sample_role_present = bool(sample_roles)
    if datum.sample_label is None:
        if observed_samples or sample_role_present:
            return False
    else:
        if not sample_role_present:
            return False
        candidate_spans = _candidate_core_spans(candidate)
        if not _has_disjoint_labeled_value(
            candidate.local_context,
            datum.sample_label,
            r"시료|sample",
            candidate_spans,
        ):
            return False

    observed_conditions = tuple(_CONDITION_CONTEXT.finditer(candidate.local_context))
    condition_roles = tuple(
        re.finditer(
            r"\[\s*(?:측정\s*조건|condition)\s*:",
            candidate.local_context,
            re.IGNORECASE,
        )
    )
    if len(condition_roles) > 1:
        return False
    condition_role_present = bool(condition_roles)
    if datum.measurement_conditions is None:
        return not observed_conditions and not condition_role_present
    if not condition_role_present:
        return False
    if candidate_spans is None:
        candidate_spans = _candidate_core_spans(candidate)
    return _has_disjoint_labeled_value(
        candidate.local_context,
        datum.measurement_conditions,
        r"측정\s*조건|condition",
        candidate_spans,
    )


def _quantitative_supported(
    assertions: tuple[TechnicalAssertion, ...],
    candidate: QuantitativeCandidate,
    index: ReferenceIndex,
) -> bool:
    if any(
        pattern.search(_mask_role_annotations(assertion.text))
        for assertion in assertions
        for pattern in (_RANGE_WITH_UNIT, _PLUS_MINUS_WITH_UNIT)
    ):
        return False
    return bool(_supporting_performance_entries(assertions, candidate, index))


def _supporting_performance_entries(
    assertions: tuple[TechnicalAssertion, ...],
    candidate: QuantitativeCandidate,
    index: ReferenceIndex,
) -> tuple[ReferenceEntry, ...]:
    for assertion in assertions:
        if assertion.kind is not AssertionKind.QUANTITATIVE_RESULT:
            continue
        if assertion.provenance.status is not ProvenanceStatus.USER_CONFIRMED:
            continue
        if _normalized_phrase(assertion.text) != _normalized_phrase(candidate.clause):
            continue
        if not _text_contains_decimal(assertion.text, candidate.value):
            continue
        candidate_entries = tuple(
            entry
            for entry in _reference_entries(assertion.provenance, index)
            if isinstance(entry.value, PerformanceDatum)
            and entry.value.metric is candidate.metric
            and entry.value.value == candidate.value
            and (candidate.unit is None or _normalize_unit(entry.value.unit) == candidate.unit)
        )
        entries = tuple(
            entry
            for entry in _unique_performance_entries(candidate_entries)
            if _performance_entry_supports(entry, candidate)
        )
        if entries:
            return entries
    return ()


def _performance_context_key(entry: ReferenceEntry) -> tuple[str | None, str | None]:
    datum = entry.value
    if not isinstance(datum, PerformanceDatum):
        return (None, None)
    return (
        _normalized_phrase(datum.sample_label) if datum.sample_label else None,
        (
            _normalized_phrase(datum.measurement_conditions)
            if datum.measurement_conditions
            else None
        ),
    )


def _performance_semantic_key(
    entry: ReferenceEntry,
) -> tuple[PerformanceMetric, Decimal, str, str | None, str | None] | None:
    datum = entry.value
    if not isinstance(datum, PerformanceDatum):
        return None
    sample, condition = _performance_context_key(entry)
    return (
        datum.metric,
        datum.value,
        _normalize_unit(datum.unit),
        sample,
        condition,
    )


def _unique_performance_entries(
    entries: tuple[ReferenceEntry, ...],
) -> tuple[ReferenceEntry, ...]:
    unique: dict[
        tuple[PerformanceMetric, Decimal, str, str | None, str | None], ReferenceEntry
    ] = {}
    for entry in entries:
        key = _performance_semantic_key(entry)
        if key is not None:
            unique.setdefault(key, entry)
    return tuple(unique.values())


def _quantitative_support_work_exceeded(
    quantities: tuple[QuantitativeCandidate, ...],
    assertions: tuple[TechnicalAssertion, ...],
    index: ReferenceIndex,
) -> bool:
    quantitative_assertions = tuple(
        assertion for assertion in assertions if assertion.kind is AssertionKind.QUANTITATIVE_RESULT
    )
    if not quantities or not quantitative_assertions:
        return False

    candidate_signatures = {
        (candidate.metric, candidate.value, candidate.unit) for candidate in quantities
    }
    exact_signatures = {
        (metric, value, unit) for metric, value, unit in candidate_signatures if unit is not None
    }
    unitless_signatures = {
        (metric, value) for metric, value, unit in candidate_signatures if unit is None
    }
    support_width = 1
    for assertion in quantitative_assertions:
        relevant_semantic_entries = {
            key
            for entry in _reference_entries(assertion.provenance, index)
            if (key := _performance_semantic_key(entry)) is not None
            and (
                (key[0], key[1], key[2]) in exact_signatures
                or (key[0], key[1]) in unitless_signatures
            )
        }
        support_width = max(support_width, len(relevant_semantic_entries))
    estimated_operations = len(quantities) * len(quantitative_assertions) * support_width
    return estimated_operations > MAX_QUANTITATIVE_SUPPORT_OPERATIONS_PER_BLOCK


def _bundle_reference_scan_budget_exceeded(
    bundle: DraftBundle,
    index: ReferenceIndex,
) -> bool:
    estimated_scans = 0
    for block in bundle.blocks:
        quantity_count = len(_quantitative_candidates(block.content))
        if not quantity_count:
            continue
        referenced_entry_count = sum(
            1
            for assertion in block.assertions
            if assertion.kind is AssertionKind.QUANTITATIVE_RESULT
            for _entry in _reference_entries(assertion.provenance, index)
        )
        estimated_scans += quantity_count * referenced_entry_count
        if estimated_scans > MAX_RAW_PERFORMANCE_REFERENCE_SCANS_PER_BUNDLE:
            return True
    return False


def _cie_pair_is_unambiguous(
    assertion: TechnicalAssertion,
    index: ReferenceIndex,
) -> bool:
    candidates = _quantitative_candidates(assertion.text)
    x_candidates = tuple(
        candidate
        for candidate in candidates
        if candidate.metric is PerformanceMetric.COLOR_COORDINATE_X
    )
    y_candidates = tuple(
        candidate
        for candidate in candidates
        if candidate.metric is PerformanceMetric.COLOR_COORDINATE_Y
    )
    if not x_candidates and not y_candidates:
        return True
    if len(x_candidates) != 1 or len(y_candidates) != 1:
        return False
    x_entries = _supporting_performance_entries((assertion,), x_candidates[0], index)
    y_entries = _supporting_performance_entries((assertion,), y_candidates[0], index)

    shared_contexts = {_performance_context_key(entry) for entry in x_entries} & {
        _performance_context_key(entry) for entry in y_entries
    }
    referenced_performance_entries = _unique_performance_entries(
        tuple(entry for entry in index.values() if isinstance(entry.value, PerformanceDatum))
    )
    valid_contexts = 0
    for shared_context in shared_contexts:
        matching = tuple(
            entry
            for entry in referenced_performance_entries
            if _performance_context_key(entry) == shared_context
        )
        if (
            sum(
                entry.value.metric is PerformanceMetric.COLOR_COORDINATE_X
                for entry in matching
                if isinstance(entry.value, PerformanceDatum)
            )
            == 1
            and sum(
                entry.value.metric is PerformanceMetric.COLOR_COORDINATE_Y
                for entry in matching
                if isinstance(entry.value, PerformanceDatum)
            )
            == 1
        ):
            valid_contexts += 1
    return valid_contexts == 1


def _analysis_group_is_unambiguous(
    assertion: TechnicalAssertion,
    index: ReferenceIndex,
) -> bool:
    """Require deterministic sample binding for multi-scalar NMR/MS assertions."""

    analysis_candidates_by_occurrence = {
        (candidate.metric, candidate.value, candidate.unit, candidate.value_span): candidate
        for candidate in _quantitative_candidates(assertion.text)
        if candidate.metric in {PerformanceMetric.NMR, PerformanceMetric.MASS_SPECTROMETRY}
    }
    analysis_candidates = tuple(analysis_candidates_by_occurrence.values())
    if len(analysis_candidates) <= 1:
        return True

    context_sets: list[set[tuple[str | None, str | None]]] = []
    for candidate in analysis_candidates:
        contexts = {
            _performance_context_key(entry)
            for entry in _supporting_performance_entries((assertion,), candidate, index)
        }
        labeled_contexts = {context for context in contexts if context[0] is not None}
        if not labeled_contexts:
            return False
        context_sets.append(labeled_contexts)

    return len(set.intersection(*context_sets)) == 1


def _normalized_phrase(value: str) -> str:
    return re.sub(r"\s+", " ", _scan_text(value)).strip()


def _source_has_exact_clause(
    provenance: Provenance,
    clause: str,
    index: ReferenceIndex,
) -> bool:
    if provenance.status is not ProvenanceStatus.USER_CONFIRMED:
        return False
    return any(clause in entry.exact_clauses for entry in _reference_entries(provenance, index))


def _candidate_clauses(
    scan_text: str,
    clauses: tuple[ClauseSpan, ...],
    pattern: re.Pattern[str],
) -> tuple[ClauseSpan, ...]:
    candidates: list[ClauseSpan] = []
    clause_index = 0
    for match in pattern.finditer(scan_text):
        while clause_index < len(clauses) and clauses[clause_index].end < match.end():
            clause_index += 1
        if clause_index >= len(clauses):
            break
        clause = clauses[clause_index]
        if clause.start <= match.start() and match.end() <= clause.end:
            candidates.append(clause)
            if len(candidates) > MAX_CANDIDATES_PER_BLOCK:
                break
    return tuple(candidates)


def _performed_work_supported(
    assertions: tuple[TechnicalAssertion, ...],
    candidate: ClauseSpan,
    index: ReferenceIndex,
) -> bool:
    if contains_uncertain_source_language(candidate.text):
        return False
    normalized = _normalized_phrase(candidate.text)
    for assertion in assertions:
        if assertion.kind is not AssertionKind.EXPERIMENTAL_FACT:
            continue
        if normalized != _normalized_phrase(assertion.text):
            continue
        if _source_has_exact_clause(assertion.provenance, candidate.text, index):
            return True
    return False


def _substantive_supported(
    assertions: tuple[TechnicalAssertion, ...],
    kind: AssertionKind,
    candidate: ClauseSpan,
    index: ReferenceIndex,
) -> bool:
    if kind is AssertionKind.LEGAL:
        return False
    normalized = _normalized_phrase(candidate.text)
    if any(
        assertion.kind is AssertionKind.FORMATTING
        and normalized == _normalized_phrase(assertion.text)
        for assertion in assertions
    ):
        return True
    for assertion in assertions:
        if assertion.kind is not kind or normalized != _normalized_phrase(assertion.text):
            continue
        if _source_has_exact_clause(assertion.provenance, candidate.text, index):
            return True
    return False


def _structured_assertion_supported(
    assertion: TechnicalAssertion,
    index: ReferenceIndex,
) -> bool:
    if assertion.kind is AssertionKind.LEGAL:
        return False
    return _source_has_exact_clause(assertion.provenance, assertion.text, index)


def _block_is_exact_user_input(
    block: DraftBlock,
    index: ReferenceIndex,
) -> bool:
    if block.provenance.status is not ProvenanceStatus.USER_CONFIRMED:
        return False
    return any(block.content == entry.text for entry in _reference_entries(block.provenance, index))


def _assertion_supported_for_coverage(
    assertion: TechnicalAssertion,
    index: ReferenceIndex,
) -> bool:
    if assertion.kind is AssertionKind.FORMATTING:
        return True
    if assertion.provenance.status is not ProvenanceStatus.USER_CONFIRMED:
        return False
    if assertion.kind is AssertionKind.LEGAL:
        return False
    if assertion.kind is AssertionKind.PATENT_IDENTIFIER:
        identifiers = _identifier_tokens(assertion.text)
        scan_assertion = _scan_text(assertion.text)
        identifier_occurrence_count = len(tuple(_COUNTRY_IDENTIFIER.finditer(scan_assertion)))
        identifier_occurrence_count += len(
            tuple(_KOREAN_LABELED_IDENTIFIER.finditer(scan_assertion))
        )
        identifier_only_text = _COUNTRY_IDENTIFIER.sub("", scan_assertion)
        identifier_only_text = _KOREAN_LABELED_IDENTIFIER.sub("", identifier_only_text)
        has_non_identifier_text = any(character.isalnum() for character in identifier_only_text)
        has_non_benign_wrapper = any(
            not (character.isspace() or character in "()[]{}.,;:")
            for character in identifier_only_text
        )
        return (
            bool(identifiers)
            and all(
                _patent_supported((assertion,), identifier, index) for identifier in identifiers
            )
            and (
                (
                    identifier_occurrence_count == 1
                    and not has_non_identifier_text
                    and not has_non_benign_wrapper
                )
                or _source_has_exact_clause(assertion.provenance, assertion.text, index)
            )
        )
    if assertion.kind is AssertionKind.QUANTITATIVE_RESULT:
        candidates = _quantitative_candidates(assertion.text)
        return bool(candidates) and all(
            _quantitative_supported((assertion,), candidate, index) for candidate in candidates
        )
    return _source_has_exact_clause(assertion.provenance, assertion.text, index)


def _supported_coverage_spans(
    assertion: TechnicalAssertion,
    index: ReferenceIndex,
) -> tuple[tuple[int, int], ...]:
    scan_assertion = _scan_text(assertion.text)
    if assertion.kind is not AssertionKind.QUANTITATIVE_RESULT:
        return (
            ((0, len(scan_assertion)),)
            if _assertion_supported_for_coverage(assertion, index)
            else ()
        )
    candidates = _quantitative_candidates(assertion.text)
    if (
        not candidates
        or not _cie_pair_is_unambiguous(assertion, index)
        or not _analysis_group_is_unambiguous(assertion, index)
        or any(
            pattern.search(_mask_role_annotations(assertion.text))
            for pattern in (_RANGE_WITH_UNIT, _PLUS_MINUS_WITH_UNIT)
        )
    ):
        return ()
    spans: list[tuple[int, int]] = []
    for candidate in candidates:
        entries = _supporting_performance_entries((assertion,), candidate, index)
        if not entries:
            return ()
        spans.extend(candidate.coverage_spans)
        for _coverage_start, coverage_end in candidate.coverage_spans:
            suffix_match = _QUANTITATIVE_GRAMMAR_SUFFIX.match(scan_assertion, coverage_end)
            if suffix_match is not None:
                spans.append(suffix_match.span("suffix"))
        patterns = (
            (_COLOR_METRIC,)
            if candidate.metric
            in {
                PerformanceMetric.COLOR_COORDINATE_X,
                PerformanceMetric.COLOR_COORDINATE_Y,
            }
            else tuple(rule.pattern for rule in _METRIC_RULES if rule.metric is candidate.metric)
        )
        masked_local_context = _mask_role_annotations(candidate.local_context)
        spans.extend(
            (
                candidate.local_start + match.start(),
                candidate.local_start + match.end(),
            )
            for pattern in patterns
            for match in pattern.finditer(masked_local_context)
        )
        for entry in entries:
            datum = entry.value
            if not isinstance(datum, PerformanceDatum):
                continue
            if datum.sample_label:
                spans.extend(
                    (
                        candidate.local_start + full_span[0],
                        candidate.local_start + full_span[1],
                    )
                    for full_span, _value_span, _full_text in _labeled_value_matches(
                        candidate.local_context, datum.sample_label, r"시료|sample"
                    )
                )
            if datum.measurement_conditions:
                spans.extend(
                    (
                        candidate.local_start + full_span[0],
                        candidate.local_start + full_span[1],
                    )
                    for full_span, _value_span, _full_text in _labeled_value_matches(
                        candidate.local_context,
                        datum.measurement_conditions,
                        r"측정\s*조건|condition",
                    )
                )
    spans.extend(
        match.span() for match in re.finditer(r"\band\b|및|그리고", scan_assertion, re.IGNORECASE)
    )
    return tuple(
        dict.fromkeys(
            (start, end) for start, end in spans if 0 <= start < end <= len(scan_assertion)
        )
    )


def _block_content_is_fully_covered(
    block: DraftBlock,
    index: ReferenceIndex,
) -> bool:
    if block.provenance.status is ProvenanceStatus.MISSING_INPUT:
        return True
    if _block_is_exact_user_input(block, index):
        return True
    clauses = _clause_spans(_scan_text(block.content))
    if not clauses:
        return False
    assertions_by_phrase: dict[str, list[TechnicalAssertion]] = {}
    non_quantitative_support: dict[object, bool] = {}
    quantitative_spans: dict[object, tuple[tuple[int, int], ...]] = {}
    for assertion in block.assertions:
        assertions_by_phrase.setdefault(_normalized_phrase(assertion.text), []).append(assertion)
        if assertion.kind is AssertionKind.QUANTITATIVE_RESULT:
            quantitative_spans[assertion.assertion_id] = _supported_coverage_spans(assertion, index)
        else:
            non_quantitative_support[assertion.assertion_id] = _assertion_supported_for_coverage(
                assertion, index
            )

    clause_support_cache: dict[str, bool] = {}
    for clause in clauses:
        normalized_clause = _normalized_phrase(clause.text)
        if normalized_clause in clause_support_cache:
            if not clause_support_cache[normalized_clause]:
                return False
            continue
        matching_assertions = tuple(assertions_by_phrase.get(normalized_clause, ()))
        if not matching_assertions:
            return False
        clause_is_supported = False
        for assertion in matching_assertions:
            if assertion.kind is not AssertionKind.QUANTITATIVE_RESULT:
                if non_quantitative_support[assertion.assertion_id]:
                    clause_is_supported = True
                    break
                continue
            coverage_spans = quantitative_spans[assertion.assertion_id]
            if not coverage_spans:
                continue
            scan_assertion = _scan_text(assertion.text)
            covered = [False] * len(scan_assertion)
            for start, end in coverage_spans:
                for index_position in range(start, end):
                    covered[index_position] = True
            if any(
                is_covered and character.isalnum()
                for character, is_covered in zip(scan_assertion, covered, strict=True)
            ) and all(
                is_covered or character in " \t\r\n.,;"
                for character, is_covered in zip(scan_assertion, covered, strict=True)
            ):
                clause_is_supported = True
                break
        clause_support_cache[normalized_clause] = clause_is_supported
        if not clause_is_supported:
            return False
    return True


def _required_section_reference_keys(
    snapshot: InputSnapshot,
    section: DraftSection,
) -> frozenset[ReferenceKey]:
    field_name = _REQUIRED_SECTION_INPUTS.get(section)
    if section is DraftSection.INVENTION_TITLE and field_name is None:
        field_name = (
            "invention_title"
            if snapshot.inputs.invention_title.value is not None
            else "invention_idea"
        )
    if field_name is None:
        return frozenset()
    return frozenset(
        _reference_key(reference)
        for reference in getattr(snapshot.inputs, field_name).provenance.source_references
        if isinstance(reference, InputFieldReference)
    )


def _block_uses_expected_input(
    block: DraftBlock,
    expected_keys: frozenset[ReferenceKey],
    index: ReferenceIndex,
) -> bool:
    if not expected_keys:
        return False
    expected_index = {key: entry for key, entry in index.items() if key in expected_keys}
    if _block_is_exact_user_input(block, expected_index):
        return True
    return any(
        bool(_supported_coverage_spans(assertion, expected_index)) for assertion in block.assertions
    )


def _finding(
    snapshot: InputSnapshot,
    block: DraftBlock,
    *,
    rule_id: str,
    code: str,
    message_key: str,
) -> ValidationFinding:
    return blocking_finding(
        case_id=snapshot.case_id,
        snapshot_id=snapshot.snapshot_id,
        rule_id=rule_id,
        field_path=f"/blocks/{block.sequence - 1}/content",
        code=code,
        message_key=message_key,
    )


def _required_generation_reference_keys(snapshot: InputSnapshot) -> frozenset[ReferenceKey]:
    references = (
        reference
        for field_name in (
            "invention_type",
            "technical_field",
            "invention_idea",
            "problem",
            "solution",
            "inventive_features",
        )
        for reference in getattr(snapshot.inputs, field_name).provenance.source_references
        if isinstance(reference, InputFieldReference)
    )
    return frozenset(_reference_key(reference) for reference in references)


def _bundle_has_stale_input_reference(bundle: DraftBundle, index: ReferenceIndex) -> bool:
    references: list[InputFieldReference] = list(bundle.generation_input_references)
    for block in bundle.blocks:
        if block.provenance.status is ProvenanceStatus.SOURCE_GROUNDED:
            return True
        references.extend(
            reference
            for reference in block.provenance.source_references
            if isinstance(reference, InputFieldReference)
        )
        for assertion in block.assertions:
            if assertion.provenance.status is ProvenanceStatus.SOURCE_GROUNDED:
                return True
            references.extend(
                reference
                for reference in assertion.provenance.source_references
                if isinstance(reference, InputFieldReference)
            )
    for claim in bundle.claims:
        if claim.provenance.status is ProvenanceStatus.SOURCE_GROUNDED:
            return True
        references.extend(
            reference
            for reference in claim.provenance.source_references
            if isinstance(reference, InputFieldReference)
        )
        for limitation in claim.limitations:
            if limitation.provenance.status is ProvenanceStatus.SOURCE_GROUNDED:
                return True
            references.extend(
                reference
                for reference in limitation.provenance.source_references
                if isinstance(reference, InputFieldReference)
            )
            if any(
                not isinstance(reference, InputFieldReference)
                for reference in limitation.support_references
            ):
                return True
            references.extend(
                reference
                for reference in limitation.support_references
                if isinstance(reference, InputFieldReference)
            )
    return any(_reference_key(reference) not in index for reference in references)


def validate_anti_fabrication(
    snapshot: InputSnapshot,
    bundle: DraftBundle,
) -> tuple[ValidationFinding, ...]:
    """Detect high-confidence unsupported facts without rewriting draft content."""

    findings: dict[tuple[str, str, str], ValidationFinding] = {}
    index, source_capacity_exceeded = _build_reference_index(snapshot)
    if source_capacity_exceeded:
        return (
            blocking_finding(
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                rule_id="VAL-AF-001",
                field_path="/inputs",
                code="VALIDATION_CAPACITY_EXCEEDED",
                message_key="validation_capacity_exceeded",
            ),
        )

    if _bundle_reference_scan_budget_exceeded(bundle, index):
        return (
            blocking_finding(
                case_id=snapshot.case_id,
                snapshot_id=snapshot.snapshot_id,
                rule_id="VAL-AF-001",
                field_path="/blocks",
                code="VALIDATION_CAPACITY_EXCEEDED",
                message_key="validation_capacity_exceeded",
            ),
        )

    expected_keys = _required_generation_reference_keys(snapshot)
    actual_keys = frozenset(_reference_key(item) for item in bundle.generation_input_references)
    metadata_mismatch = (
        bundle.case_id != snapshot.case_id
        or bundle.snapshot_id != snapshot.snapshot_id
        or bundle.invention_type != snapshot.inputs.invention_type.value
        or actual_keys != expected_keys
        or _bundle_has_stale_input_reference(bundle, index)
    )
    if metadata_mismatch:
        finding = blocking_finding(
            case_id=snapshot.case_id,
            snapshot_id=snapshot.snapshot_id,
            rule_id="AF-008",
            field_path="/generation_input_references",
            code="METADATA_MISMATCH",
            message_key="metadata_mismatch",
        )
        findings[(finding.rule_id, finding.field_path, finding.code)] = finding

    for block in bundle.blocks:
        is_required_section = block.section in _REQUIRED_SECTION_INPUTS
        required_input_field = _REQUIRED_SECTION_INPUTS.get(block.section)
        if (
            is_required_section
            and (
                required_input_field is None
                or getattr(snapshot.inputs, required_input_field).value is not None
            )
            and block.provenance.status is ProvenanceStatus.MISSING_INPUT
        ):
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-008",
                code="REQUIRED_DRAFT_CONTENT_MISSING",
                message_key="metadata_mismatch",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding
        if is_required_section and block.provenance.status is not ProvenanceStatus.MISSING_INPUT:
            expected_section_keys = _required_section_reference_keys(snapshot, block.section)
            if expected_section_keys and not _block_uses_expected_input(
                block, expected_section_keys, index
            ):
                finding = _finding(
                    snapshot,
                    block,
                    rule_id="AF-008",
                    code="REQUIRED_SECTION_GROUNDING_MISMATCH",
                    message_key="metadata_mismatch",
                )
                findings[(finding.rule_id, finding.field_path, finding.code)] = finding
        scan_content = _scan_text(block.content)
        clause_spans = _clause_spans(scan_content)
        identifiers = _identifier_tokens(scan_content)
        quantities = _quantitative_candidates(block.content)
        has_unsupported_quantitative_relation = any(
            pattern.search(_mask_role_annotations(block.content))
            for pattern in (_RANGE_WITH_UNIT, _PLUS_MINUS_WITH_UNIT)
        )
        performed = _candidate_clauses(scan_content, clause_spans, _PERFORMED_WORK)
        substantive = tuple(
            (kind, clause)
            for kind, pattern in _SUBSTANTIVE_PATTERNS.items()
            for clause in _candidate_clauses(scan_content, clause_spans, pattern)
            if kind is not AssertionKind.LEGAL or not _LEGAL_REVIEW_CONTEXT.search(clause.text)
        )
        candidate_count = len(identifiers) + len(quantities) + len(performed) + len(substantive)
        if candidate_count > MAX_CANDIDATES_PER_BLOCK or _quantitative_support_work_exceeded(
            quantities, block.assertions, index
        ):
            finding = _finding(
                snapshot,
                block,
                rule_id="VAL-AF-001",
                code="VALIDATION_CAPACITY_EXCEEDED",
                message_key="validation_capacity_exceeded",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding
            continue

        if any(
            not _patent_supported(block.assertions, identifier, index) for identifier in identifiers
        ):
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-001",
                code="UNSUPPORTED_PATENT_IDENTIFIER",
                message_key="unsupported_patent_identifier",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding

        has_ambiguous_cie_pair = any(
            assertion.kind is AssertionKind.QUANTITATIVE_RESULT
            and not _cie_pair_is_unambiguous(assertion, index)
            for assertion in block.assertions
        )
        has_ambiguous_analysis_group = any(
            assertion.kind is AssertionKind.QUANTITATIVE_RESULT
            and not _analysis_group_is_unambiguous(assertion, index)
            for assertion in block.assertions
        )
        if (
            has_unsupported_quantitative_relation
            or has_ambiguous_cie_pair
            or has_ambiguous_analysis_group
            or any(
                not _quantitative_supported(block.assertions, candidate, index)
                for candidate in quantities
            )
        ):
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-002",
                code="UNSUPPORTED_QUANTITATIVE_RESULT",
                message_key="unsupported_quantitative_result",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding

        if any(
            not _performed_work_supported(block.assertions, candidate, index)
            for candidate in performed
        ):
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-003",
                code="UNSUPPORTED_PERFORMED_WORK",
                message_key="unsupported_performed_work",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding

        has_uncertain_synthesis_procedure = block.section is DraftSection.EXAMPLES and any(
            contains_uncertain_source_language(assertion.text)
            and any(
                isinstance(reference, InputFieldReference)
                and reference.field_path == "/synthesis_route"
                for reference in assertion.provenance.source_references
            )
            for assertion in block.assertions
        )
        if has_uncertain_synthesis_procedure:
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-003",
                code="UNCERTAIN_PROCEDURE_NOT_ALLOWED",
                message_key="unsupported_performed_work",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding

        has_completed_expected_effect = block.section is DraftSection.EFFECTS and any(
            contains_completed_result_language(assertion.text)
            and any(
                isinstance(reference, InputFieldReference)
                and reference.field_path == "/expected_effects"
                for reference in assertion.provenance.source_references
            )
            for assertion in block.assertions
        )
        if has_completed_expected_effect:
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-003",
                code="COMPLETED_RESULT_IN_EXPECTED_EFFECT",
                message_key="unsupported_performed_work",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding

        if _PRIOR_ART_CLAIM.search(block.content):
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-004",
                code="PRIOR_ART_CLAIM_NOT_ALLOWED",
                message_key="prior_art_claim_not_allowed",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding

        if any(
            not _substantive_supported(block.assertions, kind, candidate, index)
            for kind, candidate in substantive
        ):
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-009",
                code="UNSUPPORTED_SUBSTANTIVE_ASSERTION",
                message_key="unsupported_substantive_assertion",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding

        substantive_kinds = set(_SUBSTANTIVE_PATTERNS)
        if any(
            assertion.kind in substantive_kinds
            and not _structured_assertion_supported(assertion, index)
            for assertion in block.assertions
        ):
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-009",
                code="UNSUPPORTED_SUBSTANTIVE_ASSERTION",
                message_key="unsupported_substantive_assertion",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding

        if not _block_content_is_fully_covered(block, index):
            finding = _finding(
                snapshot,
                block,
                rule_id="AF-009",
                code="UNGROUNDED_BLOCK_CONTENT",
                message_key="unsupported_substantive_assertion",
            )
            findings[(finding.rule_id, finding.field_path, finding.code)] = finding

    return tuple(findings[key] for key in sorted(findings))
