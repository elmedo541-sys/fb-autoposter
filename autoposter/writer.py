"""Asks Gemini (free tier) to write today's post as structured JSON."""
from __future__ import annotations

import json
import re
import time

import requests

from . import cartoon
from .config import PageConfig
from .music import MOODS

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-3.5-flash")

STR = {"type": "STRING"}
BASE_PROPS = {
    "title": {"type": "STRING", "description": "Short internal title of today's idea (for avoiding repeats)"},
    "caption": {"type": "STRING", "description": "The Facebook post text, without hashtags"},
    "hashtags": {"type": "ARRAY", "items": STR},
}
IMAGE_PROPS = {
    "headline": {"type": "STRING", "description": "Big text for the image, max 12 words"},
    "subtext": {"type": "STRING", "description": "Small text under the headline, max 20 words"},
    "background_query": {"type": "STRING", "description": "2-4 English words to search a stock photo"},
}
def schema_for(fmt: str) -> dict | None:
    """Gemini schema for image/text posts. Reels get NO schema: the story schema is too big for Gemini's
    constrained decoding ("too many states"), so the reel format is described in the prompt and checked
    in clean_beats()."""
    if fmt == "reel":
        return None
    props = dict(BASE_PROPS)
    props.update(IMAGE_PROPS if fmt == "image" else {})
    return {"type": "OBJECT", "properties": props, "required": list(props)}


def _opts(values) -> str:
    return "|".join(values)


def reel_format() -> str:
    """Plain-text description of the JSON a reel needs (used instead of a schema)."""
    example = {
        "title": "short title", "series_title": "SERIES TITLE", "summary": "two sentences",
        "caption": "post text without hashtags", "hashtags": ["#KwentongPera"],
        "cast": [{"id": "ana", "gender": "female", "age": "adult", "skin": "medium", "hair": "bun", "hat": "none",
                  "outfit": "apron", "extras": ["earrings"], "shirt": "#E58FB0"},
                 {"id": "ben", "gender": "male", "age": "adult", "skin": "dark", "hair": "curly", "hat": "none",
                  "outfit": "polo", "extras": ["glasses"], "shirt": "#3C9A64"}],
        "beats": [
            {"shot": "scene", "background": "market", "characters": [{"id": "ana", "expression": "sad", "pose": "stand",
             "prop": "box", "action": "walk_in"}], "pill": "SERIES TITLE", "pill_icon": "!",
             "narration": "Hook sentence about Ana.", "highlight": ["Ana"], "mood": "sad"},
            {"shot": "scene", "background": "grass", "characters": [
                {"id": "ana", "expression": "worried", "pose": "stand", "prop": "none"},
                {"id": "ben", "expression": "happy", "pose": "point", "prop": "none", "action": "give"}],
             "speaker": "ben", "bubble": "HINDI PA HULI, ANA!", "narration": "Sabi ni Ben, hindi pa huli ang lahat.",
             "highlight": ["hindi pa huli"], "mood": "hopeful"},
            {"shot": "rule", "rule_number": 1, "rule_title": "MAGTABI MUNA", "rule_visual": "jar", "jar_label": "IPON",
             "jar_fill": 0.3, "big_text": "₱15,000 / BUWAN", "characters": [],
             "narration": "Rule number one, magtabi muna bago gumastos.", "highlight": ["magtabi muna"]},
            {"shot": "rule", "rule_number": 2, "rule_title": "BUDGET NG PADALA", "rule_visual": "list",
             "list_title": "BUDGET NG PADALA", "list_items": [{"label": "PAGKAIN", "amount": "₱15,000"},
                                                             {"label": "KABUUAN", "amount": "₱30,000", "total": True}],
             "characters": [], "narration": "Rule number two, may budget ang padala.", "highlight": ["budget"]},
            {"shot": "rule", "rule_number": 3, "rule_title": "MATUTONG TUMANGGI", "rule_visual": "stop",
             "big_text": "HINDI", "characters": [], "narration": "Rule number three, matutong tumanggi.",
             "highlight": ["tumanggi"]},
            {"shot": "call", "top_place": "PALENGKE", "bottom_place": "PROBINSYA", "characters": [
                {"id": "ana", "expression": "worried", "pose": "stand", "prop": "phone"},
                {"id": "ben", "expression": "happy", "pose": "stand", "prop": "phone"}],
             "speaker": "ben", "bubble": "ANA, PAUTANG NAMAN!", "narration": "Tumawag ang pinsan niya.",
             "highlight": ["tumawag"], "mood": "tense"},
            {"shot": "compare", "top_label": "MALI", "bottom_label": "TAMA", "characters": [
                {"id": "ana", "expression": "sad", "pose": "stand", "prop": "money", "action": "give"},
                {"id": "ana", "expression": "happy", "pose": "stand", "prop": "none", "action": "count"}],
             "narration": "Mali ang ubusin agad ang sweldo, tama ang magtabi muna.", "highlight": ["mali", "tama"],
             "mood": "hopeful"},
            {"shot": "scene", "background": "room", "closeup": True, "characters": [
                {"id": "ana", "expression": "proud", "pose": "stand", "prop": "none"}],
             "narration": "Ang mahalaga, may natitira para sa sarili.", "highlight": ["natitira"]},
            {"shot": "ending", "characters": [{"id": "ana", "expression": "happy", "pose": "wave", "prop": "none"}],
             "narration": "I-share mo ito at i-follow ang page!", "highlight": ["i-share"]},
        ],
    }
    backgrounds = [b for b in cartoon.BACKGROUNDS if b not in ("wood", "red_house")]
    return "\n".join([
        "Answer with ONLY one JSON object (no markdown) shaped like this example. The example only shows the "
        "SHAPE: do not copy its names, topic or wording, and your beats list must be the full story:",
        json.dumps(example, ensure_ascii=False),
        "Allowed values:",
        "- shot: scene|rule|call|ending",
        f"- background: {_opts(backgrounds)}",
        f"- expression: {_opts(cartoon.EXPRESSIONS)}; pose: {_opts(cartoon.POSES)}; prop: {_opts(cartoon.PROPS)}",
        f"- action (makes the character MOVE, use one in most beats): {_opts(cartoon.ACTIONS)}. walk_in = enters "
        "the scene, walk_out = leaves at the end, run_in = rushes in, sit = sits on a bench, give = hands money to "
        "someone, work = works with a hammer, count = counts money, jump = jumps for joy. Do not let everyone "
        "just stand: pick the action that shows what happens in the sentence.",
        f"- item (per beat): the object the sentence talks about, so viewers SEE it: {_opts(ITEMS)} or none. "
        "If the narration says he looks at his wallet, item = wallet; Shopee/GCash/calls = phone; a debt list or "
        "bills = receipt; savings = piggy; an order arrives = parcel. The picture must always show what the "
        "sentence says (item, action, expression, bubble).",
        "- shot 'compare': split screen, top half = the WRONG way (top_label e.g. 'MALI'), bottom half = the RIGHT "
        "way (bottom_label e.g. 'TAMA'); characters[0] is shown on top, characters[1] at the bottom (it may be "
        "the same person twice).",
        f"- cast: gender male|female; age child|adult|old; skin {_opts(cartoon.SKINS)}; "
        f"hair {_opts(cartoon.HAIR_STYLES)}; hat {_opts(cartoon.HATS)}; outfit {_opts(cartoon.OUTFITS)}; "
        f"extras (0-2) {_opts(cartoon.EXTRAS)}; shirt a hex color. Dress each person for their job "
        "(rider: helmet + vest, farmer: salakot, nurse: nurse_cap, cook: chef_hat + apron, call center: headset, "
        "office: tie, vendor: apron, student: polo) and make the cast look different from each other.",
        "- pill_icon: !|₱ (₱ for money); sign_style: red|stamp|banner; rule_visual: jar|list|stop|number|none",
        "- jar_fill: 0.0-1.0; characters: 0-4 cast ids per beat (call shots: exactly 2, first is top)",
        "- Optional keys may be left out: closeup, speaker, bubble, pill, pill_icon, sign, sign_style, rule_*, "
        "jar_*, big_text, list_*, top_place, bottom_place.",
        "- narration: ONE short spoken sentence of 5-14 words per beat. highlight: 1-2 words from that sentence.",
        f"- mood (every beat, picks the background music): {_opts(MOODS)}. Follow the feeling of the story: "
        "sad for losses, tense for problems and temptations, hopeful for advice and rules, happy for wins, "
        "funny for light moments, calm for neutral setup.",
    ])


def min_beats(cfg: PageConfig) -> int:
    return max(8, int(cfg.reel_beats * 0.55))



class WriterError(Exception):
    pass

class TooShort(WriterError):
    """The story is usable but shorter than wanted; write_post keeps it as a last resort."""

    def __init__(self, msg: str, post: dict | None = None):
        super().__init__(msg)
        self.post = post


def pick_story(cfg: PageConfig, recent_titles: list[str]) -> str:
    """Next subject from story_list that was not used recently."""
    used = " | ".join(recent_titles).lower()
    for story in cfg.story_list:
        if story.lower() not in used:
            return story
    return ""


STAGES = {
    "HOOK": "HOOK (1-2 beats): a striking question or line that makes people stop scrolling, with a pill naming the "
            "story (the series title).",
    "RECAP": "RECAP (2-3 beats): start like 'Naaalala mo pa ba si ...?' and remind viewers what happened before.",
    "SETUP": "SETUP (2-4 beats): who the main character is (pill with age like 'EDAD: 45'), job, the situation.",
    "PAIN": "PAIN (2-4 beats): the emotional low point that fits this character and lesson.",
    "TURN": "TURNING POINT (2-3 beats): a friend, relative or mentor speaks in speech bubbles and promises 3 things "
            "to change.",
    "RULE1": "RULE #1 (2-3 beats): 'rule' shots with rule_title and a fitting visual (savings jar filling up, budget "
             "list with realistic peso amounts and a total row, or a 'stop' sign for saying no).",
    "RULES23": "RULE #2 and RULE #3 (4-6 beats): 'rule' shots, each with rule_title and a fitting visual.",
    "RULES": "THREE RULES (6-9 beats): 'rule' shots RULE #1, #2, #3, each with rule_title and a fitting visual "
             "(savings jar with jar_fill rising, budget list with realistic peso amounts and a total row, 'stop' sign).",
    "EVENT": "NEW EVENT (3-5 beats): something new happens that raises the stakes (a debt collector, a sick parent, "
             "a tempting offer, a fight at home); show it in scenes and dialogue.",
    "TEST": "TEST (3-5 beats): a temptation or problem that fits the lesson (e.g. a relative asks for money in "
            "'call' shots, a scam offer, a sale, a bonus); the character applies what was learned.",
    "RESULT": "RESULT (3-4 beats): what changed, with numbers in pills (e.g. 'IPON NI ANA: ₱85,000'), happy family.",
    "LESSON": "LESSON (1-2 beats): one memorable line, closeup.",
    "CLIFF": "CLIFFHANGER (1-2 beats): stop at an exciting moment, then an 'ending' shot that asks to follow and "
             "says to wait for the next part.",
    "END": "ENDING (1-2 beats): shot 'ending' asking to share and follow the Page.",
}


def stage_plan(part: int, parts: int) -> list[str]:
    if parts <= 1:
        return ["HOOK", "SETUP", "PAIN", "TURN", "RULES", "TEST", "RESULT", "LESSON", "END"]
    if part == 1:
        return ["HOOK", "SETUP", "PAIN", "TURN", "RULE1", "CLIFF"]
    if part < parts:
        return ["RECAP", "EVENT", "RULES23", "TEST", "CLIFF"]
    if parts == 2:
        return ["RECAP", "RULES23", "TEST", "RESULT", "LESSON", "END"]
    return ["RECAP", "EVENT", "TEST", "RESULT", "LESSON", "END"]


def tips_instructions(cfg: PageConfig, plan: dict) -> list[str]:
    scenario = plan.get("character") or "araw ng sweldo"
    kind = plan.get("kind", "tips")
    if kind == "inspire":
        return inspire_instructions(cfg, plan, scenario)
    if kind == "talk":
        return talk_instructions(cfg, plan, scenario)
    if kind == "diskarte":
        return diskarte_instructions(cfg, plan, scenario)
    return [
        f"The reel is an animated cartoon MONEY TIPS video of {cfg.reel_beats} beats (90-120 seconds; you MUST write "
        f"all {cfg.reel_beats} beats), told by one narrator, like viral Filipino 'pera tips' reels. The tips are "
        "taught through ONE complete real-life SCENARIO that starts and ends in this reel (no Part 2).",
        f"Scenario: {scenario}. Money topic: {plan['lesson']}. Adapt the scenario so the tips fit it naturally.",
        "Give the video a catchy title in series_title, e.g. 'SWELDO DAY: 3 TIPS PARA HINDI MAUBOS'.",
        "Cast: the main character in the scenario (fictional name, job and family), 1-2 people around them "
        "(relative, friend, tindera, kumpare) and a wise friend or host who gives the tips. Fictional people only.",
        "Flow:",
        "1. HOOK (2 beats): the scenario at its most dramatic or funny moment, as a question "
        "(e.g. 'Sweldo pa lang kahapon, bakit ₱200 na lang ang laman ng wallet ni Carlo?').",
        "2. SCENARIO (4-6 beats): show what happens step by step with actions and speech bubbles: who comes, "
        "what they ask, what the main character does wrong. Concrete peso amounts.",
        "3. TIPS INSIDE THE SCENARIO (3-4 tips, 4-5 beats each): the wise friend steps in; a 'rule' shot "
        "(rule_number = tip number, short rule_title, fitting rule_visual: jar, list with realistic amounts, stop, "
        "or number with big_text); then the main character uses the tip IN THE SAME SITUATION, shown as a "
        "'compare' shot (MALI on top = what they did before, TAMA below = what they do now) or 1-2 scenes with "
        "actions (count, give, sit, walk_in, work...) and a short bubble; then one beat with a concrete peso effect.",
        "4. RESULT (2-3 beats): how the scenario ends thanks to the tips (numbers, relief, a funny last line).",
        "5. ENDING (1-2 beats): shot 'ending' asking to share, save and follow the Page.",
        "Narration: short spoken Taglish sentences, 'Tip number one...', practical and specific, warm and a bit "
        "funny. No get-rich-quick promises, no invented statistics, realistic peso amounts.",
    ] + REALISM + [
        "Pick backgrounds that fit the scenario (barangay, sari_sari, market, room, office, city_street...).",
        "The caption retells the scenario in one line, lists the tips in short lines, and asks viewers what they "
        "would do.",
        "Also return series_title and summary (2 sentences).",
    ]


REALISM = [
    "Make it REALISTIC, like something that really happens to a Filipino family: believable sweldo and prices "
    "(e.g. rider ₱600-900 a day, minimum wage ~₱645 a day in NCR, rice ~₱50/kg, Meralco bill ₱1,500-3,000), "
    "cause and effect that makes sense, real feelings (hiya, pagod, takot), small steps and setbacks, time passing "
    "(weeks or months) before results. No sudden miracles, no lottery, no rich-quick endings.",
    "Every sentence must be something the cartoon can SHOW in that beat; do not mention objects that are not the "
    "beat's item or in its bubble.",
]


def _common_tail() -> list[str]:
    return REALISM + [
        "Characters MOVE: use actions (walk_in, give, count, sit, work, jump...) and speech bubbles in most beats.",
        "Narration: short spoken Taglish sentences, practical and specific, warm and a bit funny. No get-rich-quick "
        "promises, no invented statistics, realistic peso amounts. Fictional people only.",
        "Pick backgrounds that fit (barangay, sari_sari, market, room, office, city_street...).",
        "Also return series_title and summary (2 sentences).",
    ]


def talk_instructions(cfg: PageConfig, plan: dict, scenario: str) -> list[str]:
    return [
        f"The reel is an animated cartoon MONEY TALK video of {cfg.reel_beats} beats (90-120 seconds; you MUST write "
        f"all {cfg.reel_beats} beats): two or three ordinary Filipinos argue about a money question in a real "
        "situation, and the viewer hears both sides before a fair answer.",
        f"Question: {plan['lesson']}. Situation to set it in (adapt freely): {scenario}.",
        "Give it a catchy title in series_title, e.g. 'IPON O ENJOY? MAG-AWAY ANG MAG-BARKADA'.",
        "Flow:",
        "1. HOOK (2 beats): the question asked straight to the viewer, with the situation.",
        "2. SIDE A (4-6 beats): one character defends one side with real reasons and peso examples, in bubbles.",
        "3. SIDE B (4-6 beats): the other answers back; let it get a bit heated and funny ('compare' shots fit).",
        "4. THE FAIR ANSWER (5-7 beats): a wise friend sums up with 2-3 practical rules (use 'rule' shots, "
        "rule_number 1-3) and a concrete peso example of each.",
        "5. QUESTION TO VIEWERS + ENDING (2 beats): 'Ikaw, team ipon o team enjoy? Comment ka!' then shot 'ending'.",
        "The caption asks viewers to pick a side in the comments.",
    ] + _common_tail()


def diskarte_instructions(cfg: PageConfig, plan: dict, scenario: str) -> list[str]:
    return [
        f"The reel is an animated cartoon MONEY DISKARTE video of {cfg.reel_beats} beats (90-120 seconds; you MUST "
        f"write all {cfg.reel_beats} beats): a clever, legal, realistic Pinoy diskarte to earn or save money, "
        "shown through one person who tries it.",
        f"Diskarte topic: {plan['lesson']}. Situation to start from (adapt freely): {scenario}.",
        "Give it a catchy title in series_title, e.g. 'DISKARTE NI ALING NENA: ₱500 NAGING ₱5,000'.",
        "Flow:",
        "1. HOOK (2 beats): the result first ('Paano kumita si Jun ng ₱8,000 sa isang buwan gamit lang ang cellphone?').",
        "2. PROBLEM (3-4 beats): who they are and why they need money.",
        "3. THE DISKARTE STEP BY STEP (3-4 steps, 4-5 beats each): a 'rule' shot per step (rule_number = step), "
        "then the person doing it with actions, a realistic peso cost or income ('list' visual for costs vs "
        "kita is good), and one honest problem they meet and how they solve it.",
        "4. RESULT (2-3 beats): realistic numbers after weeks or months; say it takes effort.",
        "5. ENDING (1-2 beats): shot 'ending' asking to share, save and follow.",
        "The caption lists the steps and asks viewers for their own diskarte.",
    ] + _common_tail()


def inspire_instructions(cfg: PageConfig, plan: dict, scenario: str) -> list[str]:
    return [
        f"The reel is an animated cartoon INSPIRATIONAL STORY of {cfg.reel_beats} beats (90-120 seconds; you MUST "
        f"write all {cfg.reel_beats} beats), told by one warm narrator. It is ONE complete story that starts and ends "
        "in this reel (no Part 2). It is a story, NOT a list of tips: no 'rule' shots, no 'compare' shots, no "
        "'Tip number one', no lecture.",
        f"Main character: {scenario}. Theme: {plan['lesson']}. Invent a first name, age, place and family.",
        "Give it a short, moving title in series_title, e.g. 'ANG TINDERANG HINDI SUMUKO'.",
        "Flow:",
        "1. HOOK (2 beats): the hardest or most surprising moment of the story, with the name and one concrete detail, "
        "then a question only the story can answer (e.g. 'Umiiyak si Nanay Luz habang tinatapon ang tatlong bilaong "
        "kakanin. Bakit hindi pa rin siya tumigil?').",
        "2. LIFE BEFORE (4-5 beats): who the person is, their daily work, who they do it for and what they dream of.",
        "3. THE FALL (5-6 beats): one clear problem, shown step by step, until the lowest point: a quiet scene where "
        "they almost give up. Real feelings (pagod, hiya, takot), said in short dialogue.",
        "4. THE SPARK (3-4 beats): something small and human gives them strength: a child's words, a neighbor's "
        "help, an old promise.",
        "5. THE CLIMB (7-9 beats): what they DO, day after day, with time passing (weeks, months, years), at least "
        "one new setback, and small wins. Their own effort causes the change, not luck, a rich stranger or a miracle.",
        "6. THE PAYOFF (4-5 beats): a modest, believable win and a touching scene with the family that answers the hook.",
        "7. LESSON (1-2 beats): one simple line people will remember, closeup.",
        "8. ENDING (1 beat): shot 'ending' asking to share it with someone who needs hope, and follow the Page.",
        "Dialogue: at least 7 beats quote what someone says, in the narration AND in the bubble "
        "('Sabi ni Jun, \"Lola, ito po ang ipon ko.\"'). The spark and the payoff must be spoken by characters.",
        "Tell it like a person telling a friend a story: each sentence follows from the one before (kaya, pero, "
        "hanggang isang araw), every sentence is complete, and no two sentences in a row start the same way. Show one "
        "specific scene instead of a general statement; keep life lessons for step 7 only.",
        "The story is made up: never say or hint that it is a true story, about a real person, or sent by a follower.",
        "The caption tells the heart of the story in 2-3 lines and asks viewers who inspires them.",
    ] + _common_tail()


def reel_instructions(cfg: PageConfig, plan: dict) -> list[str]:
    if plan.get("style") == "tips":
        return tips_instructions(cfg, plan)
    part, parts = plan["part"], plan["parts"]
    lines = [
        f"The reel is an animated cartoon STORY of {cfg.reel_beats} beats (90-120 seconds; you MUST write all "
        f"{cfg.reel_beats} beats), told by one narrator, in the style of viral Filipino 'kwentong pera' reels. "
        "Each beat is ONE short spoken sentence with one simple shot. The characters are fictional ordinary "
        "Filipinos with first names (never real people).",
    ]
    if parts > 1:
        lines.append(f"This reel is PART {part} of {parts} of a story series.")
    if plan.get("series"):
        lines.append(f"Series title: \"{plan['series']}\". Keep it exactly.")
        lines.append("Story so far: " + " | ".join(plan.get("story_so_far", [])))
        if plan.get("cast"):
            lines.append("Use EXACTLY this cast (same ids and looks; you may add one new minor character): "
                         + json.dumps(plan["cast"], ensure_ascii=False))
    else:
        if plan.get("character"):
            lines.append(f"NEW story. Main character: a {plan['character']}. Money lesson: {plan['lesson']}. "
                         "Invent a fresh name, place and situation that fit this person; do not make them an OFW "
                         "unless the main character above is one.")
        lines.append("Give the series a short catchy title in series_title, e.g. 'TINDERA NA BAON SA UTANG'.")
    arc = plan.get("arc") or {}
    this = next((p for p in arc.get("parts", []) if int(p.get("part", 0) or 0) == part), None)
    if arc:
        lines.append("STORY OUTLINE of the whole series (stick to it, same names, same facts): "
                     + json.dumps(arc, ensure_ascii=False))
    if this:
        lines.append(f"THE PLOT OF THIS PART {part}: " + json.dumps(this, ensure_ascii=False))
        lines.append("Tell THIS plot in order, scene by scene: every beat must move it forward (beginning -> "
                     "problem -> twist -> ending). The rules come out of the story (someone in the story teaches "
                     "them while the problem is happening), they are not a separate lecture.")
    lines.append("Follow this story flow:")
    lines += [f"{i}. {STAGES[s]}" for i, s in enumerate(stage_plan(part, parts), 1)]
    lines += [
        "Narration: natural spoken sentences that a voice reads aloud, punchy and emotional, no stage directions. "
        "Keep peso amounts realistic. Use the same character ids from cast everywhere.",
        "Make it a STORY, not a lecture:",
        "- Beat 1 is a scroll-stopping hook: a shocking amount, a painful moment or a question "
        "(e.g. 'Paano naubos ang ₱80,000 ni Carlo sa loob ng isang linggo?').",
        "- Show real everyday Filipino moments with small concrete details (sweldo day, Shopee cart, utang sa "
        "tindahan, birthday ng inaanak, padala, 5-6), not general advice.",
        "- Let characters talk: about one beat in three quotes a short line of dialogue in the narration "
        "('Sabi ni Lito, \"Pare, isang beses lang 'to.\"') and in the bubble.",
        "- Build feeling: the main character wants something, gets into trouble, hits a low point, then changes. "
        "Add one twist or temptation the viewer does not expect.",
        "- Use simple conversational Taglish the way Filipinos talk on Facebook; mix short and medium sentences; "
        "never repeat the same sentence pattern twice in a row.",
        "- Expressions and poses must match what happens in each beat, and the mood must follow the feeling.",
        "Pick backgrounds that fit the character: e.g. market for a vendor, city_street for a driver or rider, office "
        "for a call center, school for a teacher or student, province for a farmer, barangay for the neighborhood, "
        "neighbors and home outside, saudi/airport only for an OFW, "
        "room for inside the house.",
        f"In the caption, mention that this is Part {part}" + (f" of {parts}" if parts > 1 else "")
        + (" and that the next part comes soon." if part < parts else ".") if parts > 1 else
        "The caption tells what the story is about.",
        "Also return series_title and summary (2 sentences: what happened in this reel).",
    ]
    return lines


def build_prompt(cfg: PageConfig, fmt: str, recent_titles: list[str], today: str, plan: dict | None = None) -> str:
    lines = [
        f"You run the Facebook Page \"{cfg.page_name}\". Topic of the Page: {cfg.topic}.",
        f"Audience: {cfg.audience}. Tone: {cfg.tone}.",
        f"Write ALL post text (caption, headline, labels, captions, narration) in {cfg.language}. Hashtags may mix languages.",
        f"Today is {today}. Today's post format is: {fmt}.",
        "Write one original, useful or entertaining post that real people would want to react to, comment on or share.",
        "No fake news, no invented statistics, no medical/financial promises, no engagement bait like 'type amen'.",
        "If you tell a legend, myth or folk story, retell one that really exists in Philippine folklore, "
        "say where it comes from (region or ethnic group) when known, and present it as a legend, not as fact.",
        "Emojis are fine in the caption, but NOT in on-screen text (headline, subtext, labels, captions, narration).",
        "Write peso amounts with the ₱ sign.",
        f"Use at most {cfg.max_hashtags} hashtags, each starting with #.",
    ]
    if fmt == "reel":
        lines += reel_instructions(cfg, plan or {"part": 1, "parts": 1, "character": "", "lesson": "",
                                                 "series": "", "cast": [], "story_so_far": []})
    if cfg.call_to_action:
        lines.append(f"End the caption with this call to action, adapted naturally: {cfg.call_to_action}")
    if cfg.content_ideas:
        lines.append("Good kinds of content for this Page: " + "; ".join(cfg.content_ideas))
    if cfg.avoid:
        lines.append("Never write about: " + "; ".join(cfg.avoid))
    story = pick_story(cfg, recent_titles)
    if story:
        lines.append(f"Today's subject: {story}. Put this exact name in the title.")
    best, worst = (plan or {}).get("best", []), (plan or {}).get("worst", [])
    if best:
        lines.append("Viewers of this Page responded BEST to these earlier reels: " + "; ".join(best) + ". Learn from "
                     "what makes those titles and situations appealing; do not copy them.")
    if worst:
        lines.append("These earlier reels did worst, so avoid that kind of title and angle: " + "; ".join(worst) + ".")
    if recent_titles:
        lines.append("Do NOT repeat these recent ideas: " + "; ".join(recent_titles[-40:]))
    return "\n".join(lines)


def _call(model: str, api_key: str, prompt: str, schema: dict | None, timeout: int = 180) -> dict:
    config = {"temperature": 1.0, "maxOutputTokens": 32768, "responseMimeType": "application/json"}
    if schema:
        config["responseSchema"] = schema
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": config}
    r = requests.post(API.format(model=model), json=body, timeout=timeout,
                      headers={"x-goog-api-key": api_key})
    if r.status_code != 200:
        raise WriterError(f"Gemini {model} HTTP {r.status_code}: {r.text[:300]}")
    data = r.json()
    try:
        cand = data["candidates"][0]
        text = "".join(p.get("text", "") for p in cand["content"]["parts"])
    except (KeyError, IndexError) as e:
        raise WriterError(f"Gemini {model} returned no text: {json.dumps(data)[:300]}") from e
    if cand.get("finishReason") not in (None, "STOP"):
        raise WriterError(f"Gemini {model} stopped early ({cand.get('finishReason')})")
    text = text.strip()
    if text.startswith("```"):  # tolerate a markdown fence around the JSON
        text = text.strip("`").removeprefix("json").strip()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise WriterError(f"Gemini {model} did not return a JSON object")
    return data


def _s(v) -> str:
    return str(v or "").strip()


SHOTS = ("scene", "rule", "call", "compare", "ending")
ITEMS = ("wallet", "money", "phone", "parcel", "piggy", "receipt", "motorbike", "food")
ITEM_WORDS = [  # if the AI forgets the item, guess it from the words of the sentence
    ("wallet", r"wallet|pitaka|pitaka|bulsa"), ("piggy", r"alkansya|piggy|ipunan"),
    ("parcel", r"parcel|parsela|dumating ang order|delivery|package"),
    ("phone", r"shopee|lazada|online|cellphone|selpon|app|gcash|add to cart|cart|tumawag|text|chat|facebook"),
    ("receipt", r"listahan|resibo|bill|singil|budget|utang sa tindahan|kuryente|tubig"),
    ("motorbike", r"motor|rider|habal|tricycle"), ("food", r"kain|pagkain|ulam|kanin|merienda|grocery|palengke|kakanin|puto|bigas|gulay|isda"),
    ("money", r"₱|pera|sweldo|kita|bayad|pautang|libo|piso"),
]


def guess_item(text: str) -> str:
    low = text.lower()
    for item, pat in ITEM_WORDS:
        if re.search(pat, low):
            return item
    return ""


def _choice(v, options, default):
    return v if v in options else default


def clean_beats(raw: dict, cfg: PageConfig, require_rule: bool = True) -> tuple[list[dict], list[dict]]:
    cast = []
    for c in raw.get("cast", [])[:5]:
        cid = re.sub(r"\W", "", _s(c.get("id")).lower()) or f"c{len(cast)}"
        shirt = _s(c.get("shirt"))
        cast.append({"id": cid, "gender": _s(c.get("gender")), "age": _s(c.get("age")),
                     "skin": _s(c.get("skin")), "hair": _s(c.get("hair")), "hat": _s(c.get("hat")),
                     "outfit": _choice(_s(c.get("outfit")).lower(), cartoon.OUTFITS, "shirt"),
                     "extras": [e for e in (c.get("extras") or []) if e in cartoon.EXTRAS][:2],
                     "shirt": shirt if re.fullmatch(r"#[0-9a-fA-F]{6}", shirt) else "#4A78B5"})
    ids = {c["id"] for c in cast}
    beats = []
    for b in raw.get("beats", [])[:45]:
        narration = _s(b.get("narration"))
        narration = narration[:1].upper() + narration[1:]
        if not narration:
            continue
        chars = []
        for ch in b.get("characters", [])[:4]:
            cid = re.sub(r"\W", "", _s(ch.get("id")).lower())
            dup_ok = b.get("shot") == "compare" and len(chars) == 1  # same person: wrong way vs right way
            if cid in ids and (dup_ok or cid not in [c["id"] for c in chars]):
                chars.append({"id": cid, "expression": _choice(ch.get("expression"), cartoon.EXPRESSIONS, "neutral"),
                              "pose": _choice(ch.get("pose"), cartoon.POSES, "stand"),
                              "prop": _choice(ch.get("prop"), cartoon.PROPS, "none"),
                              "action": _choice(_s(ch.get("action")).lower(), cartoon.ACTIONS, "none")})
        items = []
        for it in (b.get("list_items") or [])[:7]:
            if _s(it.get("label")):
                items.append({"label": _s(it.get("label"))[:28], "amount": _s(it.get("amount"))[:14],
                              "total": bool(it.get("total"))})
        try:
            fill = float(b.get("jar_fill") or 0.5)
        except (TypeError, ValueError):
            fill = 0.5
        try:
            rule_no = int(b.get("rule_number") or 1)
        except (TypeError, ValueError):
            rule_no = 1
        beats.append({
            "shot": _choice(b.get("shot"), SHOTS, "scene"),
            "background": _choice(b.get("background"), cartoon.BACKGROUNDS, "grass"),
            "characters": chars,
            "closeup": bool(b.get("closeup")) and len(chars) == 1,
            "speaker": re.sub(r"\W", "", _s(b.get("speaker")).lower()),
            "bubble": _s(b.get("bubble"))[:60],
            "pill": _s(b.get("pill"))[:36],
            "pill_icon": _choice(b.get("pill_icon"), ("!", "₱"), "!"),
            "sign": _s(b.get("sign"))[:36],
            "sign_style": _choice(b.get("sign_style"), ("red", "stamp", "banner"), "red"),
            "rule_number": max(1, min(rule_no, 9)),
            "rule_title": _s(b.get("rule_title"))[:28],
            "rule_visual": _choice(b.get("rule_visual"), ("jar", "list", "stop", "number", "none"), "none"),
            "jar_label": _s(b.get("jar_label"))[:10] or "IPON",
            "jar_fill": max(0.0, min(1.0, fill)),
            "big_text": _s(b.get("big_text"))[:24],
            "list_title": _s(b.get("list_title"))[:30],
            "list_items": items,
            "top_place": _s(b.get("top_place"))[:16],
            "bottom_place": _s(b.get("bottom_place"))[:16],
            "top_label": _s(b.get("top_label"))[:16],
            "bottom_label": _s(b.get("bottom_label"))[:16],
            "narration": narration,
            "highlight": [_s(h) for h in (b.get("highlight") or [])[:3] if _s(h)],
            "mood": _choice(_s(b.get("mood")).lower(), MOODS, ""),
            "item": _choice(_s(b.get("item")).lower(), ITEMS, "") or (guess_item(narration) if b.get("item") is None else ""),
        })
    beats = [part for b in beats for part in split_long_beat(b)]
    if len(beats) < 8:
        raise WriterError(f"Gemini story is too short ({len(beats)} beats)")
    short = len(beats) < min_beats(cfg)
    if require_rule and not any(b["shot"] == "rule" for b in beats):
        raise WriterError("Gemini story has no RULE part")
    if beats[-1]["shot"] != "ending":
        beats.append(ending_beat(cfg, cast))
    if short:
        raise TooShort(f"Gemini story is short ({len(beats)} beats, want {min_beats(cfg)}+)", {"cast": cast, "beats": beats})
    return cast, beats


def split_long_beat(beat: dict, max_words: int = 18) -> list[dict]:
    """One sentence per shot keeps captions and pictures moving; long narration is split into sentences."""
    words = beat["narration"].split()
    if len(words) <= max_words:
        return [beat]
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", beat["narration"]) if x.strip()]
    parts: list[str] = []
    for sent in sentences:
        sw = sent.split()
        while len(sw) > max_words:  # a very long sentence: cut at a comma near the middle, else in half
            cut = next((i + 1 for i in range(len(sw) // 3, 2 * len(sw) // 3) if sw[i].endswith(",")), len(sw) // 2)
            parts.append(" ".join(sw[:cut]))
            sw = sw[cut:]
        parts.append(" ".join(sw))
    out = []
    for i, text in enumerate(parts):
        b = dict(beat, narration=text)
        if i > 0:  # keep the picture, drop things that should only pop once
            b.update(bubble="" if beat["shot"] != "call" else beat["bubble"], sign="" if beat["sign_style"] == "stamp" else beat["sign"])
        out.append(b)
    return out


def ending_beat(cfg: PageConfig, cast: list[dict]) -> dict:
    chars = [{"id": c["id"], "expression": "happy", "pose": "wave", "prop": "none", "action": "none"}
             for c in cast[:2]]
    cta = cfg.call_to_action or "I-share at i-follow ang page para sa susunod na kwento"
    return {"shot": "ending", "background": "grass", "characters": chars, "closeup": False, "speaker": "",
            "bubble": "", "pill": "", "pill_icon": "!", "sign": "", "sign_style": "banner", "rule_number": 1,
            "rule_title": "", "rule_visual": "none", "jar_label": "IPON", "jar_fill": 0.5, "big_text": "",
            "list_title": "", "list_items": [], "top_place": "", "bottom_place": "", "top_label": "",
            "bottom_label": "", "narration": cta.rstrip(".!") + "!", "highlight": ["i-share", "i-follow"]}


FICTION_NOTE = "(Kathang-isip na kwento para magbigay ng inspirasyon.)"


def apply_plan(post: dict, plan: dict) -> dict:
    """Make the reel match the series plan whatever the AI wrote: same cast looks, the right PART number,
    the series title on the first pill, and the right ending sign."""
    part, parts = plan["part"], plan["parts"]
    post["series"] = plan.get("series") or post.get("series_title") or post["title"]
    post["part"], post["parts"] = part, parts
    post["character"], post["lesson"] = plan.get("character", ""), plan.get("lesson", "")
    post["arc"] = plan.get("arc") or {}
    post["style"] = plan.get("style") or "story"
    post["kind"] = plan.get("kind", "")
    if post["style"] == "tips":
        for b in post["beats"]:
            if b["shot"] == "rule":
                b["rule_label"] = "ARAL" if post["kind"] == "inspire" else "TIP"
    if post["kind"] == "inspire" and FICTION_NOTE not in post["caption"]:
        post["caption"] += "\n\n" + FICTION_NOTE
    if plan.get("cast"):
        saved = {c["id"]: c for c in plan["cast"]}
        post["cast"] = [saved.get(c["id"], c) for c in post["cast"]]
        post["cast"] += [c for cid, c in saved.items() if cid not in {x["id"] for x in post["cast"]}]
    beats = post["beats"]
    for b in beats:  # the AI must not number parts itself
        if re.search(r"\bPART\s*\d", b["sign"], re.I):
            b["sign"] = ""
    first = beats[0]
    first["pill"] = post["series"].upper()[:36]
    first["pill_icon"] = first.get("pill_icon") or "!"
    if parts > 1:
        first["sign"], first["sign_style"] = f"PART {part}", "stamp"
    last = beats[-1]
    if last["shot"] == "ending":
        if part < parts:
            last["sign"], last["sign_style"] = f"ABANGAN ANG PART {part + 1}!", "banner"
        elif last["sign_style"] == "banner" and "ABANGAN" in last["sign"].upper():
            last["sign"] = ""
    return post


def clean_post(raw: dict, cfg: PageConfig, fmt: str = "image", plan: dict | None = None) -> dict:
    tags = []
    for t in raw.get("hashtags", []):
        t = "#" + "".join(ch for ch in _s(t).lstrip("#") if ch.isalnum() or ch == "_")
        if len(t) > 1 and t.lower() not in [x.lower() for x in tags]:
            tags.append(t)
    post = {
        "title": _s(raw.get("title")),
        "caption": re.sub(r"(\s*#\w+)+\s*$", "", _s(raw.get("caption"))),  # hashtags are added once, later
        "hashtags": tags[: cfg.max_hashtags],
    }
    for key in ("title", "caption"):
        if not post[key]:
            raise WriterError(f"Gemini answer is missing '{key}'")
    if fmt == "image":
        post.update(headline=_s(raw.get("headline")), subtext=_s(raw.get("subtext")),
                    background_query=_s(raw.get("background_query")) or cfg.topic)
        if not post["headline"]:
            raise WriterError("Gemini answer is missing 'headline'")
    elif fmt == "reel":
        plan = plan or {"part": 1, "parts": 1}
        final_of_long = plan["parts"] >= 3 and plan["part"] == plan["parts"]
        short = None
        try:
            post["cast"], post["beats"] = clean_beats(
                raw, cfg, require_rule=not final_of_long and plan.get("kind") != "inspire")
        except TooShort as e:
            short = e
            post["cast"], post["beats"] = e.post["cast"], e.post["beats"]
        post["series_title"] = _s(raw.get("series_title"))[:40]
        post["summary"] = _s(raw.get("summary"))[:400]
        apply_plan(post, plan)
        if short:
            raise TooShort(str(short), post)
    return post


OUTLINE_SCHEMA = {
    "type": "object",
    "properties": {
        "logline": {"type": "string"},
        "hero": {"type": "string"},
        "want": {"type": "string"},
        "flaw": {"type": "string"},
        "parts": {"type": "array", "items": {"type": "object", "properties": {
            "part": {"type": "integer"}, "title": {"type": "string"}, "beginning": {"type": "string"},
            "problem": {"type": "string"}, "twist": {"type": "string"}, "ending": {"type": "string"}},
            "required": ["part", "beginning", "problem", "twist", "ending"]}},
    },
    "required": ["logline", "hero", "parts"],
}


def outline_prompt(cfg: PageConfig, plan: dict) -> str:
    parts = plan["parts"]
    return "\n".join([
        f"Plan a short cartoon story series in {parts} part(s) for the Facebook Page \"{cfg.page_name}\" "
        f"({cfg.topic}). Audience: {cfg.audience}. Language for names and places: Filipino setting.",
        f"Main character: a {plan.get('character') or 'ordinary Filipino'}. Money lesson: {plan.get('lesson') or 'saving'}.",
        "Make it a real story with a storyline people want to follow, like a short teleserye:",
        "- hero: name, age, job and family in one line; want: what they dream of; flaw: the money habit that hurts them.",
        "- Each part has its own beginning, problem, twist and ending, and the parts connect: the ending of each part "
        "(except the last) is a cliffhanger that the next part answers.",
        "- Part 1 shows the hero's life and the mistake that hurts; a mentor or friend appears. Middle parts: the hero "
        "tries to change, but life tests them (family asks for money, a sale, a scam, an emergency). Last part: the "
        "biggest test, the hero wins thanks to the lesson, with a realistic peso result.",
        "- Concrete Filipino details (sweldo day, utang sa tindahan, padala, 5-6, Shopee, birthday ng inaanak).",
        "- Fictional ordinary people only. Realistic peso amounts. No get-rich-quick promises.",
        "Write each field in 1-2 short sentences in English (it is a plan, the narration comes later).",
    ])


def write_outline(cfg: PageConfig, plan: dict, api_key: str, model: str, sleep=time.sleep, log=print) -> dict:
    """The series storyline, written once at part 1 and reused by the next parts. {} if Gemini fails."""
    models = [model] + [m for m in FALLBACK_MODELS if m != model]
    for m in models:
        for attempt in range(2):
            try:
                raw = _call(m, api_key, outline_prompt(cfg, plan), OUTLINE_SCHEMA, timeout=120)
                parts = [p for p in raw.get("parts", []) if isinstance(p, dict)][: plan["parts"]]
                for i, p in enumerate(parts, 1):
                    p["part"] = i
                if not parts:
                    raise WriterError("outline without parts")
                arc = {k: _s(raw.get(k)) for k in ("logline", "hero", "want", "flaw")}
                arc["parts"] = [{k: _s(p.get(k)) if k != "part" else p["part"] for k in
                                 ("part", "title", "beginning", "problem", "twist", "ending")} for p in parts]
                log(f"Storyline: {arc['logline']}")
                return arc
            except (WriterError, json.JSONDecodeError, requests.RequestException) as e:
                if "API key not valid" in str(e) or re.search(r" HTTP 4(?!29)", str(e)):
                    break
                if attempt == 0:
                    sleep(15)
    log("Could not plan the storyline; writing the reel without it")
    return {}


def _busy(error: str) -> bool:
    """Google is overloaded: an HTTP 429/5xx, or no answer in time."""
    return bool(re.search(r" HTTP (429|5\d\d)|timed out", error))


def write_post(cfg: PageConfig, fmt: str, api_key: str, model: str,
               recent_titles: list[str], today: str, retries: int = 2, sleep=time.sleep,
               plan: dict | None = None, log=print) -> dict:
    """Returns a cleaned post dict. Tries the configured model, then free fallbacks; when Google is busy
    (HTTP 429/500/503) it waits longer and tries again. A story that is only a bit short is used if
    nothing better comes back."""
    prompt = build_prompt(cfg, fmt, recent_titles, today, plan)
    schema = schema_for(fmt)
    if fmt == "reel":
        prompt += "\n\n" + reel_format()
    models = [model] + [m for m in FALLBACK_MODELS if m != model]
    errors: list[str] = []
    best: dict | None = None
    for round_no in range(2):
        for m in models:
            for attempt in range(retries + 1):
                try:
                    return clean_post(_call(m, api_key, prompt, schema), cfg, fmt, plan)
                except TooShort as e:
                    errors.append(str(e))
                    if best is None or len(e.post["beats"]) > len(best["beats"]):
                        best = e.post
                except (WriterError, json.JSONDecodeError, requests.RequestException) as e:
                    errors.append(str(e))
                    if "API_KEY_INVALID" in str(e) or "API key not valid" in str(e):
                        raise WriterError("GEMINI_API_KEY is not valid. Make a new key at https://aistudio.google.com/apikey") from e
                    if re.search(r" HTTP 4(?!29)", str(e)):
                        break  # unknown/retired model etc.: retrying the same model will not help
                    if _busy(str(e)) and attempt < retries:
                        sleep(20 * (attempt + 1))  # Google is busy: give it time
                        continue
                if attempt < retries:
                    sleep(5 * (attempt + 1))
        if best:
            log(f"Using a slightly shorter story ({len(best['beats'])} beats)")
            return best
        if round_no == 0 and all(_busy(e) for e in errors[-3:]):
            log("Gemini is busy; waiting 2 minutes and trying again")
            sleep(120)
            continue
        break
    raise WriterError("Could not write a post:\n" + "\n".join(errors[-4:]))


def full_caption(post: dict, always: list | None = None) -> str:
    extra = [t if str(t).startswith("#") else "#" + str(t) for t in (always or []) if str(t).strip()]
    seen = {t.lower() for t in extra}
    tags = " ".join([t for t in post["hashtags"] if t.lower() not in seen] + extra)
    return post["caption"] + ("\n\n" + tags if tags else "")
