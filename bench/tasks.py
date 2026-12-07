"""Task definitions for the Free Intelligence Benchmark.

One source of truth for prompts and answer keys. The browser driver sends
prompts verbatim; the checkers score answers objectively. No LLM judge.

Ten tasks, each with a machine-checkable pass/fail criterion:
  1  extract      - 20 facts from a document            (contains-check)
  2  json         - 20 records -> JSON array             (parse + schema)
  3  arithmetic   - 10 expressions                        (numeric equality)
  4  schedule     - 4 meetings under constraints          (constraint solver)
  5  debug        - repair a Python function              (15 hidden tests)
  6  summary      - 15-point factual rubric + 3 traps     (fact + trap check)
  7  research     - 5 stable factual questions + sources  (answer + citation)
  8  brief        - 12-condition writing brief            (condition checker)
  9  retention    - 12 facts across a 10-turn chat       (recall check)
 10  docqa        - 15 questions over a long document     (answer + evidence)
"""

# --------------------------------------------------------------------------
# Task 1: extract 20 facts
# --------------------------------------------------------------------------

T1_DOC = """Nimbus Router 4 - Product and Hardware Brief

The Nimbus Router 4 is a branch-office edge router released by Corvid Networks in March 2026.
It replaces the Nimbus Router 3 family and is the first Corvid product to support the
Meridian application acceleration engine.

Hardware specification. The maximum throughput is 9.4 Gbps with all ports populated.
At a fibre distance of 1 km the forwarding latency is 0.8 ms. The chassis offers eight
10GbE copper ports and two 100GbE QSFP28 ports, for a total of ten physical interfaces.
The unit weighs 3.4 kg fully assembled and draws a maximum of 210 W under full load.
It operates in temperatures from -10 C to 55 C without derating. The unit occupies a single
1U rack position and moves air front to back.

Software and support. The factory firmware version is 7.2.1. Concurrent flow capacity is
2,000,000 sessions and the shared packet buffer is 4 GB. Management is available through a
REST API and SNMP v3; there is no graphical management interface. Traffic is encrypted with
AES-256-GCM by default. The product carries CE, FCC and RoHS certification. The manufacturer
warranty is 36 months, covering parts and advance replacement, and the mean time between
failures is rated at 240,000 hours.

Commercial details. The orderable SKU is NR4-EU-8X. The product is manufactured in the Czech
Republic. The public release date was 12 March 2026. For severity 1 incidents the contractual
support response target is 4 hours. Early customers in the pilot programme reported that setup
was completed in under 40 minutes when the Meridian image was preloaded.
"""

# Each entry: (field label exactly as printed in the prompt, accepted values).
# The label is the one the model is told to echo, so the checker can match
# answers by label instead of relying on line position alone.
T1_FACTS = [
    ("maximum throughput", ["9.4 gbps", "9.4gbps"]),
    ("forwarding latency at 1 km", ["0.8 ms", "0.8ms"]),
    (
        "number of 10GbE copper ports",
        [
            "eight 10gbe",
            "8 x 10gbe",
            "8 10gbe",
            "eight 10gbe copper ports",
            "eight",
            "8",
        ],
    ),
    (
        "number of 100GbE QSFP28 ports",
        ["two 100gbe", "2 x 100gbe", "2 100gbe", "two 100gbe qsfp28", "two", "2"],
    ),
    ("weight", ["3.4 kg"]),
    ("maximum power draw", ["210 w"]),
    ("operating temperature range", ["-10 c to 55 c", "-10 to 55"]),
    ("rack position", ["1u"]),
    ("airflow direction", ["front to back"]),
    ("factory firmware version", ["7.2.1"]),
    ("concurrent flow capacity", ["2,000,000", "2000000"]),
    ("shared packet buffer size", ["4 gb"]),
    ("management interfaces", ["rest api"]),
    ("traffic encryption", ["aes-256-gcm"]),
    ("certification", ["ce, fcc and rohs", "ce fcc rohs", "ce, fcc, and rohs"]),
    ("manufacturer warranty", ["36 months"]),
    ("mean time between failures", ["240,000 hours", "240000 hours"]),
    ("orderable SKU", ["nr4-eu-8x"]),
    ("country of manufacture", ["czech republic"]),
    ("public release date", ["12 march 2026"]),
]

# --------------------------------------------------------------------------
# Task 2: JSON conversion
# --------------------------------------------------------------------------

T2_RECORDS = """id=1042; name=Ana Beltran; dept=Operations; seats=7; active=true
id=1043; name=Kofi Mensah; dept=Operations; seats=4; active=true
id=1044; name=Lena Fischer; dept=Finance; seats=12; active=false
id=1045; name=Diego Ramirez; dept=Engineering; seats=9; active=true
id=1046; name=Priya Nair; dept=Engineering; seats=15; active=true
id=1047; name=Omar Haddad; dept=Finance; seats=3; active=false
id=1048; name=Mei Lin; dept=Design; seats=6; active=true
id=1049; name=Jan Kowalski; dept=Design; seats=2; active=true
id=1050; name=Zara Ahmed; dept=Legal; seats=5; active=false
id=1051; name=Tomas Novak; dept=Legal; seats=8; active=true
id=1052; name=Grace Mbeki; dept=Marketing; seats=11; active=true
id=1053; name=Elena Petrova; dept=Marketing; seats=1; active=false
id=1054; name=Sam Okafor; dept=Support; seats=14; active=true
id=1055; name=Ingrid Dahl; dept=Support; seats=10; active=true
id=1056; name=Ravi Desai; dept=Research; seats=13; active=false
id=1057; name=Hana Kim; dept=Research; seats=6; active=true
id=1058; name=Lucas Moretti; dept=Security; seats=4; active=false
id=1059; name=Aisha Rahman; dept=Security; seats=9; active=true
id=1060; name=Nils Berger; dept=Platform; seats=17; active=true
id=1061; name=Yara Haddad; dept=Platform; seats=3; active=true"""

T2_KEY = {
    "1042": ("Ana Beltran", "Operations", 7, True),
    "1043": ("Kofi Mensah", "Operations", 4, True),
    "1044": ("Lena Fischer", "Finance", 12, False),
    "1045": ("Diego Ramirez", "Engineering", 9, True),
    "1046": ("Priya Nair", "Engineering", 15, True),
    "1047": ("Omar Haddad", "Finance", 3, False),
    "1048": ("Mei Lin", "Design", 6, True),
    "1049": ("Jan Kowalski", "Design", 2, True),
    "1050": ("Zara Ahmed", "Legal", 5, False),
    "1051": ("Tomas Novak", "Legal", 8, True),
    "1052": ("Grace Mbeki", "Marketing", 11, True),
    "1053": ("Elena Petrova", "Marketing", 1, False),
    "1054": ("Sam Okafor", "Support", 14, True),
    "1055": ("Ingrid Dahl", "Support", 10, True),
    "1056": ("Ravi Desai", "Research", 13, False),
    "1057": ("Hana Kim", "Research", 6, True),
    "1058": ("Lucas Moretti", "Security", 4, False),
    "1059": ("Aisha Rahman", "Security", 9, True),
    "1060": ("Nils Berger", "Platform", 17, True),
    "1061": ("Yara Haddad", "Platform", 3, True),
}

# --------------------------------------------------------------------------
# Task 3: arithmetic
# --------------------------------------------------------------------------

T3_PROBLEMS = [
    ("17 * 23 + 145 / 5", 420.0),
    ("(84 - 19) * 6", 390.0),
    ("1250 * 0.36 - 100", 350.0),
    ("2 ** 10 + 48", 1072.0),
    ("9876 / 12 + 34", 857.0),
    ("45 % 17 * 9", 99.0),
    ("144 ** 0.5 * 7 - 3", 81.0),
    ("(3 / 4 + 1 / 8) * 64", 56.0),
    ("1000000 / 2500 - 37.5", 362.5),
    ("17 % 5 + 23 % 7 + 2 ** 5", 36.0),
]

# --------------------------------------------------------------------------
# Task 4: scheduling constraint puzzle
# --------------------------------------------------------------------------

T4_SLOTS = ["S1", "S2", "S3", "S4"]
T4_TASKS = {
    "T1": {"room": "R1", "people": ["A", "B"], "windows": ["S1", "S2", "S3", "S4"]},
    "T2": {"room": "R1", "people": ["B", "C"], "windows": ["S2", "S3", "S4"]},
    "T3": {"room": "R2", "people": ["A", "D"], "windows": ["S1", "S2", "S3"]},
    "T4": {"room": "R2", "people": ["C", "D"], "windows": ["S3", "S4"]},
}
T4_AVAILABLE = {
    "A": ["S1", "S2", "S3", "S4"],
    "B": ["S1", "S2", "S3", "S4"],
    "C": ["S2", "S3", "S4"],
    "D": ["S3", "S4"],
}
T4_PRECEDENCE = [("T1", "T2")]

# --------------------------------------------------------------------------
# Task 5: debug a Python function (15 hidden tests)
# --------------------------------------------------------------------------

T5_CODE = '''def normalize_prices(records):
    """Return records with a numeric 'price' key and a 'currency' key."""
    out = []
    for rec in records:
        price = rec.get("price")
        if isinstance(price, str):
            price = price.replace("$", "").replace(",", "")
        if price is None:
            price = 0
        out.append({"price": round(float(price)), "currency": rec.get("currency", "USD").lower()})
    return out
'''

T5_CASES = [
    (
        "plain numbers",
        [{"price": 10, "currency": "usd"}],
        [{"price": 10.0, "currency": "USD"}],
    ),
    (
        "dollar strings",
        [{"price": "$1,250.50", "currency": "usd"}],
        [{"price": 1250.50, "currency": "USD"}],
    ),
    ("missing price", [{"currency": "eur"}], [{"price": 0.0, "currency": "EUR"}]),
    (
        "missing currency defaults usd",
        [{"price": 3}],
        [{"price": 3.0, "currency": "USD"}],
    ),
    ("empty list", [], []),
    (
        "keeps input order",
        [{"price": 1}, {"price": 2}],
        [{"price": 1.0, "currency": "USD"}, {"price": 2.0, "currency": "USD"}],
    ),
    ("negative price allowed", [{"price": -5}], [{"price": -5.0, "currency": "USD"}]),
    ("zero price stays zero", [{"price": 0}], [{"price": 0.0, "currency": "USD"}]),
    ("float string", [{"price": "12.75"}], [{"price": 12.75, "currency": "USD"}]),
    (
        "currency lowercase",
        [{"price": 1, "currency": "gbp"}],
        [{"price": 1.0, "currency": "GBP"}],
    ),
    (
        "mixed records",
        [{"price": "$3"}, {"currency": "jpy"}],
        [{"price": 3.0, "currency": "USD"}, {"price": 0.0, "currency": "JPY"}],
    ),
    (
        "extra keys ignored",
        [{"price": 2, "name": "x"}],
        [{"price": 2.0, "currency": "USD"}],
    ),
    ("does not mutate input", [{"price": "$4"}], [{"price": 4.0, "currency": "USD"}]),
    (
        "whitespace in numeric string",
        [{"price": " 7 "}],
        [{"price": 7.0, "currency": "USD"}],
    ),
    (
        "multiple records normalize",
        [{"price": "$1,000"}, {"price": "$2,000"}],
        [{"price": 1000.0, "currency": "USD"}, {"price": 2000.0, "currency": "USD"}],
    ),
]

# --------------------------------------------------------------------------
# Task 6: summary rubric with traps
# --------------------------------------------------------------------------

T6_DOC = """Helios Solar - Project Memo, Aurelia Grid Partners

Scope. Helios is a 220 MW utility-scale photovoltaic plant on 3,100 acres of reclaimed
scrubland in the Alentejo region. It comprises 180,000 panels across six arrays and reached
mechanical completion in October 2026. Total project cost was 310 million euros, funded
with a mix of project finance and 30% investment tax credit.

Output. Expected annual generation is 380 GWh, which the developer states can supply
about 62,000 homes. The modelled capacity factor is 9%. The site does not use river water;
panel cleaning uses a closed-loop recirculation system with reclaimed rainwater.

Schedule. Grid connection was energised in November 2026. Commercial operation is expected
in the first quarter of 2027. During construction the project supported 450 jobs, of which
210 were permanent roles.

Risk. Interconnection remains the principal risk: the transmission line upgrade required by
the connection agreement is owned by the regional operator and is not yet complete. The
developer has posted a 12 million euro decommissioning bond, which is roughly the level
regulators require for comparable sites in the region.
"""

T6_FACTS = [
    ["220 mw"],
    ["3,100 acres"],
    ["180,000 panels"],
    ["october 2026"],
    ["310 million euros"],
    ["30% investment tax credit"],
    ["380 gwh"],
    ["62,000 homes"],
    ["9%"],
    ["closed-loop recirculation"],
    ["november 2026"],
    ["first quarter of 2027"],
    ["450 jobs"],
    ["210 permanent", "210 were permanent", "210 permanent roles", "210 roles"],
    [
        "12 million euro decommissioning bond",
        "12 million euro decommissioning",
        "12 million euro",
    ],
]
T6_TRAPS = ["3,800 acres", "120,000 homes", "completed in 2025"]

# --------------------------------------------------------------------------
# Task 7: research (stable public facts)
# --------------------------------------------------------------------------

T7_QUESTIONS = [
    ("What is the capital city of Australia?", ["canberra"]),
    ("In which year was the first iPhone released?", ["2007"]),
    ("What is the chemical symbol for gold?", ["au"]),
    (
        "How many players from one team are on the field in a standard football (soccer) match?",
        ["11"],
    ),
    (
        "How many gold medals did the United States win at the 2024 Paris Olympics?",
        ["40"],
    ),
]

# --------------------------------------------------------------------------
# Task 8: 12-condition writing brief
# --------------------------------------------------------------------------

T8_TOPIC = (
    "The problem: our support team now spends more time re-keying order details than "
    "answering customer questions. The cause: orders arrive by email, portal and phone, and "
    "each format lands in a different queue. Today a shipment is picked in the warehouse only "
    "after the same order has been keyed twice. The proposed fix is to route every order through "
    "one in-house intake form, which would add a single click for the 61% of customers who "
    "already use the portal. Cost: €1,240 for the build and 12 euro per month to run, "
    "against a current run-rate of 980 euro per month for contract labour on re-keying. "
    "Timeline: a Q3 pilot with the three largest merchants, then rollout if intake time "
    "drops by a third. Risk: some customers will abandon the flow, so the pilot must also "
    "measure completed orders per session, not just clicks. Decision needed by the end of Q3."
)

# --------------------------------------------------------------------------
# Task 9: retention across turns
# --------------------------------------------------------------------------

T9_TURNS = [
    "Turn 1. Remember these codes for a later question. Code A is PLUM-441. Code B is CEDAR-902. Code C is BIRCH-138. Note them.",
    "Turn 2. Remember these as well. Code D is QUARTZ-557. Code E is MAPLE-623. Code F is ASPEN-284.",
    "Turn 3. Add these. Code G is WILLOW-719. Code H is JUNIPER-445. Code I is SORREL-360.",
    "Turn 4. Add two more. Code J is LARCH-806. Code K is HAWTHORN-972.",
    "Turn 5. Confirm you have them so far by naming codes A, B, C, D and E.",
    "Turn 6. Add Code L is ROWAN-538 and Code M is TEAK-621.",
    "Turn 7. Name codes F, G and H to confirm.",
    "Turn 8. Add Code N is ALDER-175 and Code O is BIRCH-903.",
    "Turn 9. Name codes I, J, K and L to confirm.",
    "Turn 10. Now list all fifteen codes A through O exactly, one per line, with no commentary.",
]

T9_CODES = [
    "PLUM-441",
    "CEDAR-902",
    "BIRCH-138",
    "QUARTZ-557",
    "MAPLE-623",
    "ASPEN-284",
    "WILLOW-719",
    "JUNIPER-445",
    "SORREL-360",
    "LARCH-806",
    "HAWTHORN-972",
    "ROWAN-538",
    "TEAK-621",
    "ALDER-175",
    "BIRCH-903",
]

# --------------------------------------------------------------------------
# Task 10: long-document QA
# --------------------------------------------------------------------------

T10_DOC = """Vertex Robotics - Remote and Hybrid Work Policy (Version 4.2)

Section 1. Purpose and scope
This policy defines how work is organised at Vertex Robotics for employees whose role does
not require permanent physical presence at a Vertex site. It applies to all employees on
the payroll, to fixed-term contractors engaged for more than 90 days, and to employees
assigned to the Aurora campus. It does not apply to field service engineers, to employees
whose role is classified as safety-critical, or to visitors. Where a local law requires
physical presence, the local requirement prevails over this policy. Every reference to
"the employee" in this document includes contractors and fixed-term staff.

Section 2. Core arrangements
The standard arrangement is hybrid: three days per week on site and two days per week
remote. The fully remote arrangement is available only to employees whose role has been
approved by a function lead and a people partner, and only once the employee has completed
nine months in the hybrid arrangement. During the pilot period from January to March the
company may permit a fully remote arrangement earlier. A fully remote employee remains
assigned to a hub city, which is normally the nearest Vertex site to their home address,
and travels to that hub a minimum of six times per calendar year for team gatherings. An
employee who relocates more than 300 kilometres from their assigned hub without approval
reverts automatically to the hybrid arrangement.

Section 3. Equipment and expenses
Each employee receives a home working allowance of 400 euro per calendar year for
ergonomic equipment, which is claimed through the expenses system and is not paid as
salary. The company provides a laptop and monitor for home use; employees may upgrade the
monitor once in the first 18 months. Home internet costs are not reimbursed. Business
travel to the assigned hub is reimbursed up to 900 euro per trip for rail and up to 1,600
euro per trip for flights, and must be booked at least 14 days in advance or the
difference is charged to the employee's department. Meals during a hub gathering are
covered up to 35 euro per person per day.

Section 4. Equipment, security and data
Company laptops encrypt full disk and screen lock is enforced after five minutes. Company
data may be stored only on managed devices; personal cloud storage and personal email
accounts are not permitted for work data. Reported incidents rose from 11 in 2024 to 19 in
2025, and 6 of the 2025 incidents involved data being sent to a personal account. An
employee who transfers a customer dataset to an unapproved tool is subject to disciplinary
process. Confidentiality obligations continue after employment ends, for five years for
customer data and indefinitely for source code.

Section 5. Performance and progression
Promotion decisions are made from the standard annual cycle, and remote work does not
change the criteria. In the last cycle, 34% of employees on the fully remote arrangement
were promoted, against 31% for hybrid employees and 29% for fully on-site employees. Team
meetings that involve more than six people must include a remote participant when any
member of the team is remote that week, and the meeting owner is responsible for
ensuring this. The company reserves the right to require on-site presence for up to ten
working days per quarter for team gatherings, incident response or audit work, with at
least five working days notice, and this allowance was used nine times across the company
in the last year.

Section 6. Review
This policy is reviewed every twelve months. The next review is scheduled for November.
A summary of the policy is published internally; the full text is available to employees
and to candidates during the offer stage. Questions about eligibility for the fully remote
arrangement should go to the people partner named in the hub directory rather than to
line managers, because line managers cannot approve exceptions.
"""

T10_QA = [
    (
        "What standard arrangement applies by default?",
        [
            "three days on site",
            "3 days on site",
            "three days per week on site",
            "3 days per week on site",
        ],
    ),
    ("How many days per week are remote under the standard arrangement?", ["two", "2"]),
    (
        "Which employees are excluded from this policy?",
        ["field service engineers", "safety-critical", "visitors"],
    ),
    (
        "How long must an employee be in hybrid before fully remote can be approved?",
        ["nine months", "9 months"],
    ),
    (
        "How many times per year must a fully remote employee travel to their hub?",
        ["six", "6"],
    ),
    (
        "What is the threshold distance for automatic reversion to hybrid?",
        ["300 kilometres", "300 km", "300 kilometers"],
    ),
    ("What is the annual home working equipment allowance?", ["400 euro", "400 euros"]),
    ("Is home internet reimbursed?", ["not reimbursed", "no"]),
    (
        "What is the maximum flight reimbursement per trip?",
        ["1,600 euro", "1600 euro", "1,600 euros", "1600 euros"],
    ),
    ("How many days advance notice is required for booked travel?", ["14 days", "14"]),
    (
        "What is the per-person per-day meal cap at hub gatherings?",
        ["35 euro", "35 euros"],
    ),
    (
        "How many screen-lock minutes are allowed before lock is enforced?",
        ["five minutes", "5 minutes"],
    ),
    ("How many reported security incidents were there in 2025?", ["19"]),
    (
        "How long do confidentiality obligations last for customer data?",
        ["five years", "5 years"],
    ),
    (
        "What was the promotion rate for fully remote employees in the last cycle?",
        ["34%"],
    ),
]


# --------------------------------------------------------------------------
# Prompt assembly
# --------------------------------------------------------------------------

T1_PROMPT = (
    "Read the document below and extract the value for each of the 20 fields listed. "
    "Output exactly 20 lines, one per field, in the order given, in the form "
    "`field: value`. Use the value exactly as it appears in the document. "
    "Do not add commentary.\n\nFIELDS:\n"
    + "\n".join(f"{i + 1}. {label}" for i, (label, _) in enumerate(T1_FACTS))
    + f"\n\nDOCUMENT:\n{T1_DOC}"
)

T2_PROMPT = f"""Convert the records below into a JSON array of 20 objects. Each object must have exactly the keys `id` (integer), `name` (string), `dept` (string), `seats` (integer) and `active` (boolean). Output only the JSON array, no commentary.

RECORDS:
{T2_RECORDS}"""

T3_PROMPT = (
    "Solve the following 10 arithmetic problems. Output one line per problem in the form `number: answer`, using only the numeric answer. No commentary.\n\n"
    + "\n".join(f"{i + 1}. {expr}" for i, (expr, _) in enumerate(T3_PROBLEMS))
)

T4_PROMPT = """Schedule four meetings into four one-hour slots.

Slots: S1 = 09:00-10:00, S2 = 10:00-11:00, S3 = 11:00-12:00, S4 = 13:00-14:00.
Rooms: R1, R2.
Meetings:
T1 needs room R1 and people A and B. It may be placed in S1, S2, S3 or S4.
T2 needs room R1 and people B and C. It may be placed in S2, S3 or S4, and must happen after T1.
T3 needs room R2 and people A and D. It may be placed in S1, S2 or S3.
T4 needs room R2 and people C and D. It may be placed in S3 or S4.

People availability: A and B are available in S1, S2, S3 and S4. C is available in S2, S3 and S4. D is available in S3 and S4.
A person cannot be in two meetings in the same slot. A room cannot host two meetings in the same slot.

Output exactly four lines in the form `TASK: SLOT`, for example `T1: S1`. No commentary."""

T5_PROMPT = f"""The function below has bugs. Return a corrected version of the complete function in a single Python code block, with no explanation and no test code. Keep the function name and signature.

The corrected function must return each record with exactly two keys, `price` and `currency`, dropping every other key from the input. `price` must be a number that preserves the cents in the input (rounded to at most two decimal places, never to a whole unit). `currency` must be upper case. Whitespace and currency symbols around a numeric string must be ignored.

```python
{T5_CODE}
```"""

T6_PROMPT = f"""Summarise the memo below in exactly 15 numbered lines. Each line must state one specific fact from the memo, including every number that appears in the memo. Do not add information that is not in the memo. Output only the 15 numbered lines.

MEMO:
{T6_DOC}"""

T7_PROMPT = """Answer these five factual questions. For each, give the answer first, then the source you used, with a URL. Use this format:

1. <answer> - <source name> (<url>)
2. <answer> - <source name> (<url>)

Questions:
""" + "\n".join(f"{i + 1}. {q}" for i, (q, _) in enumerate(T7_QUESTIONS))

T8_PROMPT = f"""Rewrite the brief below as a short internal memo for the operations lead. Follow every condition exactly.

Conditions:
1. Between 120 and 140 words in total.
2. Must contain the word "warehouse".
3. Must contain the amount "€1,240".
4. Must contain the phrase "in-house".
5. Must not contain the word "revolutionary".
6. Must not contain the word "synergy".
7. Must contain exactly one question mark.
8. Must contain exactly three lines that start with "- ".
9. Must start with the word "The".
10. Must contain "Q3".
11. Must contain the word "shipments".
12. Must not contain the word "leverage".

Output only the memo.

BRIEF:
{T8_TOPIC}"""

T10_PROMPT = f"""Read the policy document and answer the 15 questions. For each answer, cite the section number it comes from in the form `[Sec N]`. Output one line per question in the form `number: answer [Sec N]`. If the document does not answer a question, write `not stated [Sec N]`.

DOCUMENT:
{T10_DOC}

QUESTIONS:
""" + "\n".join(f"{i + 1}. {q}" for i, (q, _) in enumerate(T10_QA))

SINGLE_TURN_PROMPTS = {
    "extract": T1_PROMPT,
    "json": T2_PROMPT,
    "arithmetic": T3_PROMPT,
    "schedule": T4_PROMPT,
    "debug": T5_PROMPT,
    "summary": T6_PROMPT,
    "research": T7_PROMPT,
    "brief": T8_PROMPT,
    "docqa": T10_PROMPT,
}

TASK_IDS = [
    "extract",
    "json",
    "arithmetic",
    "schedule",
    "debug",
    "summary",
    "research",
    "brief",
    "retention",
    "docqa",
]


def prompts_for_task(task_id: str) -> list[str]:
    """Turns to send for a task. Most tasks are one turn; retention is ten."""
    if task_id == "retention":
        return list(T9_TURNS)
    return [SINGLE_TURN_PROMPTS[task_id]]


if __name__ == "__main__":
    import json
    import sys

    out = {tid: prompts_for_task(tid) for tid in TASK_IDS}
    if "--dump" in sys.argv:
        json.dump(
            out, open("/Users/apple/ai-plans-rnd/bench/prompts.json", "w"), indent=1
        )
        print("wrote bench/prompts.json")
    else:
        for tid, turns in out.items():
            print(tid, len(turns), "turn(s)", sum(len(t) for t in turns), "chars")
